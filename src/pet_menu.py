import time
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QSlider,
    QWidget,
    QWidgetAction,
)
from .pet_actions import PetActionHandler
from .styles import CONTEXT_MENU_STYLE, VOLUME_SLIDER_STYLE
from .pet_stock import StockDialog
from .pet_shop import PetShopDialog

try:
    import winsound
except ImportError:
    winsound = None


class PetMenuManager:
    """管理桌寵右鍵選單、音量/透明度滑桿與選單動作執行"""

    @staticmethod
    def _style_submenu(submenu):
        """讓子選單繼承圓角與半透明深色主題"""
        submenu.setStyleSheet(CONTEXT_MENU_STYLE)
        submenu.setWindowFlags(
            submenu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        )
        submenu.setAttribute(Qt.WA_TranslucentBackground, True)

    @staticmethod
    def _build_slider_action(
        menu, label_prefix, initial_pct, min_val, max_val, on_change_callback, on_release_callback=None
    ):
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(16, 4, 15, 4)
        layout.setSpacing(8)

        val_label = QLabel(f"{label_prefix}: {initial_pct}%")
        slider = QSlider(Qt.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(initial_pct)
        slider.setFixedWidth(110)
        slider.setStyleSheet(VOLUME_SLIDER_STYLE)

        def handle_val(val):
            val_label.setText(f"{label_prefix}: {val}%")
            on_change_callback(val)

        slider.valueChanged.connect(handle_val)
        if on_release_callback is not None:
            slider.sliderReleased.connect(on_release_callback)

        layout.addWidget(val_label)
        layout.addWidget(slider)

        action = QWidgetAction(menu)
        action.setDefaultWidget(container)
        menu.addAction(action)
        return action

    @staticmethod
    def show_context_menu(pet, pos):
        menu = QMenu(pet)
        PetMenuManager._style_submenu(menu)

        # 狀態標題列
        if pet.favorability >= 80:
            status_text = f"❤️ 好感度: 很高 | 💰 金幣: {pet.coins}"
        elif pet.favorability >= 50:
            status_text = f"💛 好感度: 普通 | 💰 金幣: {pet.coins}"
        elif pet.favorability > 0:
            status_text = f"💢 好感度: 偏低 (快歸零囉) | 💰 金幣: {pet.coins}"
        else:
            status_text = f"🔥 好感度: 歸零 (黑化制裁中) | 💰 金幣: {pet.coins}"

        favor_action = menu.addAction(status_text)
        favor_action.setEnabled(False)

        menu.addSeparator()

        # 日常互動
        pet_action = menu.addAction("❤️摸摸頭 (增加好感)")
        punch_action = menu.addAction("💥 打她一拳 (減少好感)")
        weather_action = menu.addAction("🌤️ 查詢目前天氣")

        menu.addSeparator()

        # 1. 經濟與理財子選單 (錢包、打工、商店、股票)
        finance_menu = menu.addMenu("💰 經濟與理財")
        PetMenuManager._style_submenu(finance_menu)
        wallet_action = finance_menu.addAction("👛 查看錢包與狀態")
        job_action = finance_menu.addAction("💼 打工賺錢")
        shop_action = finance_menu.addAction("🛍️ 金幣商店 / 送禮")
        stock_action = finance_menu.addAction("📈 股票交易室")

        # 2. 小遊戲子選單 (猜拳、西洋棋)
        game_menu = menu.addMenu("🎮 小遊戲")
        PetMenuManager._style_submenu(game_menu)
        rps_action = game_menu.addAction("✌️ 猜拳小遊戲")
        chess_action = game_menu.addAction("♟️ 下西洋棋")

        # 3. 待辦事項子選單
        todo_menu = menu.addMenu("📝 待辦事項與提醒")
        PetMenuManager._style_submenu(todo_menu)
        add_todo_action = todo_menu.addAction("➕ 新增待辦提醒")
        view_todo_action = todo_menu.addAction("📋 查看待辦清單")

        # 4. 設定子選單 (語音開關、音量、透明度、造型切換)
        setting_menu = menu.addMenu("⚙️ 設定 (Setting)")
        PetMenuManager._style_submenu(setting_menu)

        voice_status_text = (
            "🔊 語音朗讀：開啟" if pet.voice_enabled else "🔇 語音朗讀：關閉"
        )
        voice_action = setting_menu.addAction(voice_status_text)

        current_vol = getattr(pet, "voice_volume", 0.8)
        volume_action = PetMenuManager._build_slider_action(
            setting_menu,
            "🔉 音量",
            int(round(current_vol * 100)),
            0,
            100,
            lambda val: setattr(pet, "voice_volume", val / 100.0),
            on_release_callback=pet.save_data,
        )

        current_opacity = int(round(pet.windowOpacity() * 100))
        opacity_action = PetMenuManager._build_slider_action(
            setting_menu,
            "🪟 透明度",
            current_opacity,
            20,
            100,
            lambda val: pet.setWindowOpacity(val / 100.0),
            on_release_callback=pet.save_data,
        )

        setting_menu.addSeparator()

        skin_menu = setting_menu.addMenu("🎨 造型切換")
        PetMenuManager._style_submenu(skin_menu)
        current_skin = getattr(pet, "skin", "default")
        skin_actions = {}
        for s_name in pet.get_available_skins():
            label = f"✓ {s_name}" if s_name == current_skin else f"  {s_name}"
            act = skin_menu.addAction(label)
            skin_actions[act] = s_name

        menu.addSeparator()
        exit_action = menu.addAction("退出桌寵")

        action = menu.exec_(pos)
        pet.save_data()
        pet.last_interaction_time = time.time()

        if action == pet_action:
            pet.favorability = min(pet.favorability + 5, 100)
            pet.save_data()
            if getattr(pet, "cheer_frames", []):
                pet._prev_walking_before_cheer = getattr(pet, "is_walking", True)
                pet.is_walking = False
                pet.is_cheering = True
                pet.current_cheer_frame = 0
                pet.update_image()

                if not hasattr(pet, "_cheer_timer") or pet._cheer_timer is None:
                    pet._cheer_timer = QTimer(pet)
                    pet._cheer_timer.setSingleShot(True)

                    def _finish_cheer():
                        pet.is_cheering = False
                        pet.current_cheer_frame = 0
                        if getattr(pet, "_prev_walking_before_cheer", None) is not None:
                            pet.is_walking = pet._prev_walking_before_cheer
                            pet._prev_walking_before_cheer = None
                        pet.update_image()

                    pet._cheer_timer.timeout.connect(_finish_cheer)

                pet._cheer_timer.start(2500)
            msg = f"哼哼~被摸頭了，好感度上升！(目前: {pet.favorability})"
            pet.show_speech_bubble(msg)
            pet.speak_text("哼哼，感覺還不錯嘛！")
            pet.update_discord_status(f"好感度 {pet.favorability} 🐾")
        elif action == punch_action:
            pet.favorability = max(pet.favorability - 5, 0)
            pet.save_data()
            msg = f"好痛！你幹嘛打我... (目前好感度: {pet.favorability})"
            pet.show_speech_bubble(msg)
            pet.speak_text("好痛！你為什麼要打我，太過分了！")
            if winsound:
                try:
                    winsound.Beep(300, 200)
                except Exception:
                    pass
            pet.update_discord_status(f"被打了一拳，好感度 {pet.favorability} 💢")
        elif action == weather_action:
            pet.manual_check_weather()
        elif action == wallet_action:
            PetActionHandler.show_wallet(pet)
        elif action == job_action:
            PetActionHandler.start_part_time_job(pet)
        elif action == shop_action:
            dialog = PetShopDialog(pet)
            dialog.exec_()
        elif action == stock_action:
            dialog = StockDialog(pet)
            dialog.exec_()
        elif action == rps_action:
            PetActionHandler.play_rps_game(pet)
        elif action == chess_action:
            PetActionHandler.play_chess_game(pet)
        elif action == add_todo_action:
            PetActionHandler.add_todo_item(pet)
        elif action == view_todo_action:
            PetActionHandler.show_todo_list(pet)
        elif action == voice_action:
            pet.voice_enabled = not pet.voice_enabled
            pet.save_data()
            state_str = "開啟" if pet.voice_enabled else "關閉"
            pet.show_speech_bubble(f"語音功能已{state_str}囉！")
        elif action in skin_actions:
            pet.change_skin(skin_actions[action])
        elif action == exit_action:
            pet.close()

        _ = (volume_action, opacity_action)