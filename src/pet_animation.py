import json
import os
import re
from PyQt5.QtGui import QPainter, QPixmap, QTransform
from PyQt5.QtCore import Qt


class PetAnimationManager:
    VALID_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")
    JOB_KEYS = ("work1", "work2", "work3")
    WORK3_BG_ROTATE_STEP = 25
    INTERP_STEPS = 3  # 每張原圖之間插 2 張，timer 50ms 時感知幀率約 20 fps

    @staticmethod
    def _resolve_assets_dir(root_dir):
        if os.path.basename(os.path.normpath(root_dir)).lower() == "assets":
            return root_dir
        nested = os.path.join(root_dir, "assets")
        return nested if os.path.isdir(nested) else root_dir

    @staticmethod
    def _resolve_skins_dir(base_dir):
        assets_dir = PetAnimationManager._resolve_assets_dir(base_dir)
        skins_dir = os.path.join(assets_dir, "skins")
        return skins_dir if os.path.isdir(skins_dir) else assets_dir

    @staticmethod
    def list_skins(base_dir):
        skins_dir = PetAnimationManager._resolve_skins_dir(base_dir)
        if not os.path.isdir(skins_dir):
            return ["default"]

        excluded = {"engine", "chess", "__pycache__"}
        skins = sorted(
            name
            for name in os.listdir(skins_dir)
            if os.path.isdir(os.path.join(skins_dir, name))
            and not name.startswith(".")
            and name.lower() not in excluded
        )
        return skins if skins else ["default"]

    @staticmethod
    def _load_numbered_sequence(folder, pattern_regex):
        if not folder or not os.path.isdir(folder):
            return []

        matched_files = []
        for fname in os.listdir(folder):
            lower_name = fname.lower()
            if not lower_name.endswith(PetAnimationManager.VALID_EXTS):
                continue
            m = pattern_regex.match(fname)
            if m:
                num = int(m.group(1))
                matched_files.append((num, fname))

        matched_files.sort(key=lambda x: x[0])

        pixmaps = []
        for _, fname in matched_files:
            pm = QPixmap(os.path.join(folder, fname))
            if not pm.isNull():
                pixmaps.append(pm)
        return pixmaps

    @staticmethod
    def _compose_rotating_scene(person_pm, bg_pm, angle, bg_cache=None):
        if person_pm.isNull() and bg_pm.isNull():
            return QPixmap()
        if bg_pm.isNull():
            return person_pm
        if person_pm.isNull():
            # 只有背景時也快取：角度步進 25 度、只有約 15 種
            alone_key = ("alone", angle % 360)
            if bg_cache is not None and alone_key in bg_cache:
                return bg_cache[alone_key]
            bg_transform = QTransform().rotate(angle)
            rotated = bg_pm.transformed(bg_transform, Qt.SmoothTransformation)
            if bg_cache is not None:
                bg_cache[alone_key] = rotated
            return rotated

        canvas_w = max(person_pm.width(), bg_pm.width())
        canvas_h = max(person_pm.height(), bg_pm.height())
        canvas = QPixmap(canvas_w, canvas_h)
        canvas.fill(Qt.transparent)

        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        scene_key = ("scene", angle % 360)
        if bg_cache is not None and scene_key in bg_cache:
            rotated_bg = bg_cache[scene_key]
        else:
            bg_transform = QTransform()
            bg_transform.translate(bg_pm.width() / 2.0, bg_pm.height() / 2.0)
            bg_transform.rotate(angle)
            bg_transform.translate(-bg_pm.width() / 2.0, -bg_pm.height() / 2.0)
            rotated_bg = bg_pm.transformed(bg_transform, Qt.SmoothTransformation)
            if bg_cache is not None:
                bg_cache[scene_key] = rotated_bg

        bg_x = (canvas_w - rotated_bg.width()) // 2
        bg_y = (canvas_h - rotated_bg.height()) // 2
        painter.drawPixmap(bg_x, bg_y, rotated_bg)

        person_x = (canvas_w - person_pm.width()) // 2
        person_y = (canvas_h - person_pm.height()) // 2
        painter.drawPixmap(person_x, person_y, person_pm)

        painter.end()
        return canvas

    @staticmethod
    def _blend_pixmaps(a, b, alpha):
        # 相鄰兩張圖淡入淡出：先畫 a，再以 opacity=alpha 畫 b。
        if a is None or a.isNull():
            return b if b is not None else QPixmap()
        if b is None or b.isNull():
            return a
        if alpha <= 0.0:
            return a
        if alpha >= 1.0:
            return b
        w = max(a.width(), b.width())
        h = max(a.height(), b.height())
        canvas = QPixmap(w, h)
        canvas.fill(Qt.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.setOpacity(1.0)
        painter.drawPixmap((w - a.width()) // 2, (h - a.height()) // 2, a)
        painter.setOpacity(float(alpha))
        painter.drawPixmap((w - b.width()) // 2, (h - b.height()) // 2, b)
        painter.end()
        return canvas

    @staticmethod
    def _interpolated_frame(pet, seq_name, frames, idx):
        # 取序列第 idx 張圖；內插開啟且序列至少 2 張時，回傳目前張往下一張混合的圖。
        if not frames:
            return QPixmap()
        idx = idx % len(frames)
        if len(frames) < 2:
            return frames[idx]
        if not bool(getattr(pet, "smooth_animation", True)):
            return frames[idx]
        substep = int(getattr(pet, "_anim_substep", 0)) % PetAnimationManager.INTERP_STEPS
        if substep == 0:
            return frames[idx]
        alpha = substep / float(PetAnimationManager.INTERP_STEPS)
        cache = getattr(pet, "_blend_cache", None)
        if not isinstance(cache, dict):
            cache = {}
            pet._blend_cache = cache
        key = (
            seq_name,
            idx,
            substep,
            round(float(getattr(pet, "scale_factor", 1.0)), 3),
        )
        if key in cache:
            return cache[key]
        blended = PetAnimationManager._blend_pixmaps(
            frames[idx], frames[(idx + 1) % len(frames)], alpha
        )
        if len(cache) >= 128:
            cache.clear()
        cache[key] = blended
        return blended

    @staticmethod
    def _crop_and_scale_frame(sheet_pm, x, y, fw, fh, target_size):
        if x + fw > sheet_pm.width() or y + fh > sheet_pm.height():
            return None
        cropped = sheet_pm.copy(x, y, fw, fh)
        if target_size:
            base_scale = float(target_size) / float(max(fw, fh))
            new_w = max(1, int(round(fw * base_scale * 1.4)))
            new_h = max(1, int(round(fh * base_scale * 1.4)))
            cropped = cropped.scaled(
                new_w, new_h, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        return cropped

    @staticmethod
    def _init_from_sprite_sheet(pet, root_dir, skin_dir, json_path):
        """解析 sprite.json 並切割精靈圖集"""
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception as e:
            print(f"[Skin] 解析 {json_path} 失敗: {e}")
            return False

        sheet_rel = cfg.get("sheet", "")
        sheet_basename = os.path.basename(sheet_rel)

        assets_dir = PetAnimationManager._resolve_assets_dir(root_dir)
        project_root = os.path.dirname(assets_dir)
        candidates = [
            os.path.join(skin_dir, sheet_basename),
            os.path.join(skin_dir, sheet_rel),
            os.path.join(project_root, sheet_rel),
            os.path.join(assets_dir, sheet_rel),
        ]
        sheet_path = next((p for p in candidates if p and os.path.isfile(p)), None)
        if not sheet_path:
            print(f"[Skin] 找不到 {json_path} 對應的圖檔，已嘗試路徑: {candidates}")
            return False

        sheet_pm = QPixmap(sheet_path)
        if sheet_pm.isNull():
            print(f"[Skin] 無法從 {sheet_path} 載入 QPixmap")
            return False

        fw = int(cfg.get("frameWidth", 192))
        fh = int(cfg.get("frameHeight", 208))
        target_size = cfg.get("size")

        anim_map = {}
        for anim in cfg.get("animations", []):
            anim_id = anim.get("id")
            row = int(anim.get("row", 0))
            durations = anim.get("durations", [])
            count = len(durations) if durations else int(cfg.get("columns", 1))

            frames = []
            for col in range(count):
                frame = PetAnimationManager._crop_and_scale_frame(
                    sheet_pm, col * fw, row * fh, fw, fh, target_size
                )
                if frame is not None:
                    frames.append(frame)
            if anim_id and frames:
                anim_map[anim_id] = frames

        walk_right = anim_map.get("walk-right") or anim_map.get("walk") or anim_map.get("idle", [])
        if not walk_right:
            print(f"[Skin] {json_path} 中找不到 walk 或 idle 影格")
            return False

        pet.is_sprite_sheet = True
        pet.frames = walk_right
        pet.walk_left_frames = anim_map.get("walk-left", [])

        pet.idle_frames = anim_map.get("idle", walk_right[:1])
        pet.idle_pixmap = pet.idle_frames[0] if pet.idle_frames else QPixmap()

        pet.drag_frames = anim_map.get("fear") or anim_map.get("grab") or anim_map.get("cheer") or []
        pet.drag_pixmap = pet.drag_frames[0] if pet.drag_frames else QPixmap()

        pet.cheer_frames = anim_map.get("cheer") or []
        pet.is_cheering = False

        default_work = anim_map.get("work") or anim_map.get("wait") or anim_map.get("talk") or []
        pet.work_loop_frames = default_work
        pet.work_start_pixmap = (anim_map.get("cheer") or anim_map.get("work") or [QPixmap()])[0]

        pet.job_loop_frames = {
            "work1": anim_map.get("work1") or anim_map.get("wait") or anim_map.get("talk") or default_work,
            "work2": anim_map.get("work2") or anim_map.get("run") or default_work,
            "work3": anim_map.get("work3") or anim_map.get("fear") or anim_map.get("review") or default_work,
        }
        pet.job_start_pixmaps = {
            "work1": (anim_map.get("talk") or [pet.work_start_pixmap])[0],
            "work2": (anim_map.get("cheer") or [pet.work_start_pixmap])[0],
            "work3": (anim_map.get("review") or [pet.work_start_pixmap])[0],
        }

        pet.work3_person_pixmap = QPixmap()
        pet.work3_bg_pixmap = QPixmap()
        pet.work3_bg_angle = 0

        if getattr(pet, "skin", "") in ("naifrog", "naiwa"):
            skins_dir = PetAnimationManager._resolve_skins_dir(root_dir)
            naifrog_skin_dir = os.path.join(skins_dir, "naifrog")
            tools_json_candidates = [
                os.path.join(skin_dir, "naiwa-tools.json"),
                os.path.join(naifrog_skin_dir, "naiwa-tools.json"),
                os.path.join(project_root, "assets", "pet", "naiwa-tools.json"),
                os.path.join(assets_dir, "pet", "naiwa-tools.json"),
            ]
            tools_json_path = next((p for p in tools_json_candidates if p and os.path.isfile(p)), None)

            tools_cfg = {}
            if tools_json_path:
                try:
                    with open(tools_json_path, "r", encoding="utf-8") as tf:
                        tools_cfg = json.load(tf)
                except Exception as e:
                    print(f"[Skin] 解析 {tools_json_path} 失敗: {e}")

            tools_cols = int(tools_cfg.get("columns", 8))
            tools_size = tools_cfg.get("size", target_size)

            tools_rel = tools_cfg.get("sheet", "naiwa-tools.webp")
            tools_base = os.path.basename(tools_rel)
            tools_candidates = [
                os.path.join(skin_dir, tools_base),
                os.path.join(skin_dir, tools_rel),
                os.path.join(naifrog_skin_dir, "naiwa-tools.webp"),
                os.path.join(project_root, tools_rel),
                os.path.join(assets_dir, tools_rel),
                os.path.join(project_root, "assets", "pet", "naiwa-tools.webp"),
                os.path.join(assets_dir, "pet", "naiwa-tools.webp"),
            ]
            tools_path = next((p for p in tools_candidates if p and os.path.isfile(p)), None)
            if tools_path:
                tools_pm = QPixmap(tools_path)
                if not tools_pm.isNull():
                    tools_fw = int(tools_cfg.get("frameWidth") or (tools_pm.width() // max(1, tools_cols)))
                    tools_fh = int(tools_cfg.get("frameHeight") or tools_pm.height())
                    if tools_fw * tools_cols > tools_pm.width() or tools_fh > tools_pm.height():
                        tools_fw = tools_pm.width() // max(1, tools_cols)
                        tools_fh = tools_pm.height()

                    tools_frames = []
                    for col in range(tools_cols):
                        frame = PetAnimationManager._crop_and_scale_frame(
                            tools_pm, col * tools_fw, 0, tools_fw, tools_fh, tools_size
                        )
                        if frame is not None:
                            tools_frames.append(frame)
                    if tools_frames:
                        pet.work_loop_frames = tools_frames
                        pet.work_start_pixmap = tools_frames[0]
                        pet.job_loop_frames = {
                            "work1": tools_frames,
                            "work2": tools_frames,
                            "work3": tools_frames,
                        }
                        pet.job_start_pixmaps = {
                            "work1": tools_frames[0],
                            "work2": tools_frames[0],
                            "work3": tools_frames[0],
                        }
        pet.current_idle_frame = 0
        pet.current_drag_frame = 0
        pet.current_cheer_frame = 0
        pet.current_work_loop_frame = 0
        return True

    @staticmethod
    def init_animations(pet, root_dir, skin_name=None):
        assets_dir = PetAnimationManager._resolve_assets_dir(root_dir)
        skins_dir = PetAnimationManager._resolve_skins_dir(root_dir)
        available_skins = PetAnimationManager.list_skins(root_dir)
        chosen_skin = skin_name or getattr(pet, "skin", "default")
        if chosen_skin not in available_skins:
            chosen_skin = available_skins[0]
        pet.skin = chosen_skin
        pet._work3_bg_cache = {}  # 換皮膚就清空旋轉背景快取，避免舊皮膚的圖被重用
        pet._blend_cache = {}  # 換皮膚就清空內插快取，避免舊皮膚的圖被重用
        pet._anim_substep = 0

        skin_dir = os.path.join(skins_dir, chosen_skin)
        default_dir = os.path.join(skins_dir, "default")

        # 優先檢查是否為精靈圖集造型（資料夾內有 sprite.json）
        pet.is_sprite_sheet = False
        pet.walk_left_frames = []
        pet.drag_frames = []
        pet.cheer_frames = []
        pet.is_cheering = False
        pet.idle_frames = []

        sprite_json = os.path.join(skin_dir, "sprite.json")
        if os.path.isfile(sprite_json):
            if PetAnimationManager._init_from_sprite_sheet(pet, root_dir, skin_dir, sprite_json):
                pet.current_frame = (
                    pet.current_frame % len(pet.frames) if hasattr(pet, "current_frame") else 0
                )
                pet.current_work_loop_frame = 0
                return True

        # 回退順序：目前皮膚資料夾 -> skins/default -> assets 根目錄本身
        fallback_dirs = []
        for folder in (skin_dir, default_dir, assets_dir):
            if folder and os.path.isdir(folder) and folder not in fallback_dirs:
                fallback_dirs.append(folder)

        def _load_seq_with_fallback(pattern_regex):
            for folder in fallback_dirs:
                seq = PetAnimationManager._load_numbered_sequence(folder, pattern_regex)
                if seq:
                    return seq
            return []

        def _load_pm_with_fallback(filename):
            for folder in fallback_dirs:
                path = os.path.join(folder, filename)
                if os.path.exists(path):
                    pm = QPixmap(path)
                    if not pm.isNull():
                        return pm
            return QPixmap()

        walk_pattern = re.compile(r"^(\d+)\.[^.]+$", re.IGNORECASE)
        pet.frames = _load_seq_with_fallback(walk_pattern)

        pet.drag_pixmap = _load_pm_with_fallback("pet_drag.png")
        pet.idle_pixmap = _load_pm_with_fallback("pet_idle.png")
        idle_pattern = re.compile(r"^idle_(\d+)\.[^.]+$", re.IGNORECASE)
        pet.idle_frames = _load_seq_with_fallback(idle_pattern)
        pet.current_idle_frame = 0

        pet.work_start_pixmap = _load_pm_with_fallback("work_start.png")

        default_work_pattern = re.compile(r"^work_(\d+)\.[^.]+$", re.IGNORECASE)
        pet.work_loop_frames = _load_seq_with_fallback(default_work_pattern)

        pet.job_loop_frames = {}
        pet.job_start_pixmaps = {}
        for job_key in PetAnimationManager.JOB_KEYS:
            job_pattern = re.compile(rf"^{job_key}_(\d+)\.[^.]+$", re.IGNORECASE)
            pet.job_loop_frames[job_key] = _load_seq_with_fallback(job_pattern)
            pet.job_start_pixmaps[job_key] = _load_pm_with_fallback(f"{job_key}_start.png")

        pet.work3_person_pixmap = _load_pm_with_fallback("work3_person.png")
        pet.work3_bg_pixmap = _load_pm_with_fallback("work3_bg.png")
        pet.work3_bg_angle = 0

        if not pet.frames:
            pet.label.setText("🐾 找不到圖片")
            pet.label.setStyleSheet(
                "color: white; background-color: rgba(0, 0, 0, 160); "
                "font-size: 14px; border-radius: 8px; padding: 10px;"
            )
            pet.resize(200, 60)
            return False

        pet.current_frame = (
            pet.current_frame % len(pet.frames) if hasattr(pet, "current_frame") else 0
        )
        pet.current_work_loop_frame = 0
        return True

    @staticmethod
    def _has_work3_rotating_assets(pet):
        return not getattr(pet, "work3_person_pixmap", QPixmap()).isNull() or not getattr(
            pet, "work3_bg_pixmap", QPixmap()
        ).isNull()

    @staticmethod
    def _get_active_work_assets(pet):
        job_key = getattr(pet, "current_job_type", "default")
        job_loops = getattr(pet, "job_loop_frames", {}).get(job_key, [])
        active_loops = job_loops if job_loops else getattr(pet, "work_loop_frames", [])

        job_start = getattr(pet, "job_start_pixmaps", {}).get(job_key, QPixmap())
        active_start = job_start if not job_start.isNull() else getattr(pet, "work_start_pixmap", QPixmap())
        return active_loops, active_start

    @staticmethod
    def switch_skin(pet, root_dir, skin_name):
        ok = PetAnimationManager.init_animations(pet, root_dir, skin_name)
        if ok:
            pet.update_image()
            if hasattr(pet, "bubble_widget") and pet.bubble_widget.isVisible():
                pet.update_bubble_position()
        return ok

    @staticmethod
    def update_image(pet):
        if not pet.frames:
            return

        idle_frames = getattr(pet, "idle_frames", [])
        walk_left_frames = getattr(pet, "walk_left_frames", [])
        drag_frames = getattr(pet, "drag_frames", [])
        cheer_frames = getattr(pet, "cheer_frames", [])
        use_dedicated_left = False

        if pet.is_reporting_work:
            _, active_start = PetAnimationManager._get_active_work_assets(pet)
            pixmap = active_start if not active_start.isNull() else pet.frames[0]
        elif pet.is_working:
            if (
                getattr(pet, "current_job_type", "") == "work3"
                and PetAnimationManager._has_work3_rotating_assets(pet)
            ):
                angle = getattr(pet, "work3_bg_angle", 0)
                if not isinstance(getattr(pet, "_work3_bg_cache", None), dict):
                    pet._work3_bg_cache = {}
                composed = PetAnimationManager._compose_rotating_scene(
                    getattr(pet, "work3_person_pixmap", QPixmap()),
                    getattr(pet, "work3_bg_pixmap", QPixmap()),
                    angle,
                    pet._work3_bg_cache,
                )
                pixmap = composed if not composed.isNull() else pet.frames[0]
            else:
                active_loops, active_start = PetAnimationManager._get_active_work_assets(pet)
                if active_loops:
                    idx = pet.current_work_loop_frame % len(active_loops)
                    pixmap = PetAnimationManager._interpolated_frame(
                        pet, "work-" + str(getattr(pet, "current_job_type", "default")),
                        active_loops, idx,
                    )
                else:
                    pixmap = active_start if not active_start.isNull() else pet.frames[0]
        elif pet.dragging:
            if drag_frames:
                idx = getattr(pet, "current_drag_frame", 0) % len(drag_frames)
                pixmap = PetAnimationManager._interpolated_frame(pet, "drag", drag_frames, idx)
            else:
                pixmap = pet.drag_pixmap if not pet.drag_pixmap.isNull() else pet.frames[0]
        elif getattr(pet, "is_cheering", False) and cheer_frames:
            idx = getattr(pet, "current_cheer_frame", 0) % len(cheer_frames)
            pixmap = PetAnimationManager._interpolated_frame(pet, "cheer", cheer_frames, idx)
        elif not pet.is_walking:
            if idle_frames:
                idx = getattr(pet, "current_idle_frame", 0) % len(idle_frames)
                pixmap = PetAnimationManager._interpolated_frame(pet, "idle", idle_frames, idx)
            elif not pet.idle_pixmap.isNull():
                pixmap = pet.idle_pixmap
            else:
                pixmap = pet.frames[0]
        else:
            if pet.direction == -1 and walk_left_frames:
                idx = pet.current_frame % len(walk_left_frames)
                pixmap = PetAnimationManager._interpolated_frame(pet, "walk-left", walk_left_frames, idx)
                use_dedicated_left = True
            else:
                idx = pet.current_frame % len(pet.frames)
                pixmap = PetAnimationManager._interpolated_frame(pet, "walk", pet.frames, idx)

        transform = QTransform()
        if (
            pet.direction == -1
            and not use_dedicated_left
            and not pet.dragging
            and not getattr(pet, "is_cheering", False)
            and not pet.is_working
            and not pet.is_reporting_work
        ):
            transform.scale(-1 * pet.scale_factor, pet.scale_factor)
        else:
            transform.scale(pet.scale_factor, pet.scale_factor)

        scaled_pixmap = pixmap.transformed(transform, Qt.SmoothTransformation)

        padding = 10
        w = scaled_pixmap.width() + padding
        h = scaled_pixmap.height() + padding

        # 尺寸沒變就跳過 resize（resize 會觸發重排／重繪），只換圖就好
        if pet.width() != w or pet.height() != h:
            pet.resize(w, h)
            pet.label.resize(w, h)
        pet.label.setPixmap(scaled_pixmap)

    @staticmethod
    def next_frame(pet):
        if not pet.frames:
            return

        # 子步：timer 現在是 50ms，每 3 個子步才進一張整數影格，
        # 這樣不論內插開關，原本 150ms 的整數影格節奏都不變。
        def _tick():
            pet._anim_substep = (int(getattr(pet, "_anim_substep", 0)) + 1) % PetAnimationManager.INTERP_STEPS
            return pet._anim_substep == 0

        if pet.is_working:
            if (
                getattr(pet, "current_job_type", "") == "work3"
                and PetAnimationManager._has_work3_rotating_assets(pet)
            ):
                if _tick():
                    pet.work3_bg_angle = (
                        getattr(pet, "work3_bg_angle", 0) + PetAnimationManager.WORK3_BG_ROTATE_STEP
                    ) % 360
                    PetAnimationManager.update_image(pet)
                return

            active_loops, _ = PetAnimationManager._get_active_work_assets(pet)
            if active_loops:
                if _tick():
                    pet.current_work_loop_frame = (pet.current_work_loop_frame + 1) % len(active_loops)
                PetAnimationManager.update_image(pet)
            return

        if pet.is_reporting_work:
            pet._anim_substep = 0
            return

        if pet.dragging:
            drag_frames = getattr(pet, "drag_frames", [])
            if len(drag_frames) > 1:
                if _tick():
                    pet.current_drag_frame = (getattr(pet, "current_drag_frame", 0) + 1) % len(drag_frames)
                PetAnimationManager.update_image(pet)
            return

        if getattr(pet, "is_cheering", False):
            cheer_frames = getattr(pet, "cheer_frames", [])
            if cheer_frames:
                if _tick():
                    pet.current_cheer_frame = (getattr(pet, "current_cheer_frame", 0) + 1) % len(cheer_frames)
                PetAnimationManager.update_image(pet)
            return

        if not pet.is_walking:
            idle_frames = getattr(pet, "idle_frames", [])
            if len(idle_frames) > 1:
                if _tick():
                    pet.current_idle_frame = (getattr(pet, "current_idle_frame", 0) + 1) % len(idle_frames)
                PetAnimationManager.update_image(pet)
            return

        if _tick():
            pet.current_frame = (pet.current_frame + 1) % len(pet.frames)
        PetAnimationManager.update_image(pet)
