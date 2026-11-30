import sys
from pathlib import Path
import chess
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from .stockfish_engine import StockfishMoveWorker
from .chess_style import CHESS_DIALOG_STYLE
from .path_utils import get_assets_dir

PIECE_SYMBOLS = {
    "P": "♙", "N": "♘", "B": "♗", "R": "♖", "Q": "♕", "K": "♔",
    "p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚",
}

PIECE_FILE_MAP = {
    "P": "wp.png",
    "N": "wn.png",
    "B": "wb.png",
    "R": "wr.png",
    "Q": "wq.png",
    "K": "wk.png",
    "p": "bp.png",
    "n": "bn.png",
    "b": "bb.png",
    "r": "br.png",
    "q": "bq.png",
    "k": "bk.png",
}


def get_chess_assets_dir() -> Path:
    return Path(get_assets_dir()) / "chess"


class BoardCanvas(QWidget):
    """精準置中繪製棋盤、最後一步提示、可走提示與棋子的 8x8 畫布"""

    def __init__(self, dialog, board_size: int = 440):
        super().__init__(dialog)
        self.dialog = dialog
        self.board_size = board_size
        self.sq_size = board_size // 8
        self.setFixedSize(board_size, board_size)
        self.setCursor(Qt.PointingHandCursor)

        self.board_pixmap = QPixmap()
        self.piece_pixmaps = {}
        self._load_assets()

    def _load_assets(self):
        assets_dir = get_chess_assets_dir()
        board_path = assets_dir / "board.png"
        if board_path.exists():
            pm = QPixmap(str(board_path))
            if not pm.isNull():
                self.board_pixmap = pm.scaled(
                    self.board_size,
                    self.board_size,
                    Qt.IgnoreAspectRatio,
                    Qt.SmoothTransformation,
                )

        for sym, fname in PIECE_FILE_MAP.items():
            img_path = assets_dir / fname
            if img_path.exists():
                pm = QPixmap(str(img_path))
                if not pm.isNull():
                    self.piece_pixmaps[sym] = pm

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        col = int(event.x() // self.sq_size)
        row = int(event.y() // self.sq_size)
        if 0 <= col < 8 and 0 <= row < 8:
            rank = 7 - row
            sq = chess.square(col, rank)
            self.dialog.on_square_clicked(sq)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        board = self.dialog.board
        selected = self.dialog.selected_square
        last_move = board.peek() if board.move_stack else None
        last_squares = {last_move.from_square, last_move.to_square} if last_move else set()

        legal_targets = set()
        if selected is not None:
            for mv in board.legal_moves:
                if mv.from_square == selected:
                    legal_targets.add(mv.to_square)

        has_board_img = not self.board_pixmap.isNull()
        if has_board_img:
            painter.drawPixmap(0, 0, self.board_pixmap)

        piece_box_size = int(self.sq_size * 0.82)

        for row in range(8):
            for col in range(8):
                rank = 7 - row
                sq = chess.square(col, rank)
                x = col * self.sq_size
                y = row * self.sq_size
                is_light = (col + rank) % 2 == 1

                if not has_board_img:
                    base_color = QColor("#efe7d6") if is_light else QColor("#6b8e6e")
                    painter.fillRect(x, y, self.sq_size, self.sq_size, base_color)

                if sq in last_squares:
                    painter.fillRect(x, y, self.sq_size, self.sq_size, QColor(99, 179, 237, 85))
                if sq == selected:
                    painter.fillRect(x, y, self.sq_size, self.sq_size, QColor(250, 204, 21, 135))

                piece = board.piece_at(sq)
                if piece:
                    sym = piece.symbol()
                    pm = self.piece_pixmaps.get(sym)
                    if pm and not pm.isNull():
                        scaled_pm = pm.scaled(
                            piece_box_size,
                            piece_box_size,
                            Qt.KeepAspectRatio,
                            Qt.SmoothTransformation,
                        )
                        px = x + (self.sq_size - scaled_pm.width()) // 2
                        py = y + (self.sq_size - scaled_pm.height()) // 2
                        painter.drawPixmap(px, py, scaled_pm)
                    else:
                        painter.setPen(QColor("#111827"))
                        font = painter.font()
                        font.setPixelSize(int(self.sq_size * 0.6))
                        painter.setFont(font)
                        painter.drawText(
                            x, y, self.sq_size, self.sq_size, Qt.AlignCenter, PIECE_SYMBOLS.get(sym, "")
                        )

                if sq in legal_targets:
                    cx = x + self.sq_size // 2
                    cy = y + self.sq_size // 2
                    if piece:
                        painter.setPen(QColor(239, 68, 68, 200))
                        painter.setBrush(Qt.NoBrush)
                        r = int(self.sq_size * 0.42)
                        painter.drawEllipse(cx - r, cy - r, r * 2, r * 2)
                    else:
                        painter.setPen(Qt.NoPen)
                        painter.setBrush(QColor(34, 197, 94, 165))
                        dot_r = max(5, int(self.sq_size * 0.13))
                        painter.drawEllipse(cx - dot_r, cy - dot_r, dot_r * 2, dot_r * 2)
        painter.end()


class ChessGameDialog(QDialog):
    BOARD_SIZE = 440

    def __init__(self, pet, parent=None):
        super().__init__(parent or pet)
        self.pet = pet
        self.board = chess.Board()
        self.selected_square = None
        self.worker = None

        self.setWindowTitle("與桌寵下西洋棋 ♟️")
        self.setStyleSheet(CHESS_DIALOG_STYLE)
        self.setFixedSize(self.BOARD_SIZE + 44, self.BOARD_SIZE + 106)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 14, 14, 14)
        root_layout.setSpacing(10)

        top_card = QFrame()
        top_card.setObjectName("ChessTopCard")
        top_bar = QHBoxLayout(top_card)
        top_bar.setContentsMargins(12, 8, 12, 8)
        top_bar.setSpacing(8)

        self.status_label = QLabel("輪到你走（白方）")
        self.status_label.setObjectName("ChessStatusLabel")

        self.skill_combo = QComboBox()
        self.skill_combo.setObjectName("ChessSkillCombo")
        self.skill_combo.addItem("入門 (Lv.1)", 1)
        self.skill_combo.addItem("普通 (Lv.5)", 5)
        self.skill_combo.addItem("進階 (Lv.10)", 10)
        self.skill_combo.addItem("大師 (Lv.18)", 18)
        self.skill_combo.setCurrentIndex(1)

        reset_btn = QPushButton("新局")
        reset_btn.setObjectName("ChessResetBtn")
        reset_btn.setCursor(Qt.PointingHandCursor)
        reset_btn.clicked.connect(self.reset_game)

        top_bar.addWidget(self.status_label, 1)
        top_bar.addWidget(self.skill_combo)
        top_bar.addWidget(reset_btn)
        root_layout.addWidget(top_card)

        board_frame = QFrame()
        board_frame.setObjectName("ChessBoardFrame")
        frame_layout = QVBoxLayout(board_frame)
        frame_layout.setContentsMargins(6, 6, 6, 6)

        self.board_canvas = BoardCanvas(self, board_size=self.BOARD_SIZE)
        frame_layout.addWidget(self.board_canvas, alignment=Qt.AlignCenter)
        root_layout.addWidget(board_frame, alignment=Qt.AlignCenter)

        self.refresh_board()

    def _is_worker_running(self) -> bool:
        if self.worker is None:
            return False
        try:
            return self.worker.isRunning()
        except RuntimeError:
            self.worker = None
            return False

    def reset_game(self):
        if self._is_worker_running():
            return
        self.board.reset()
        self.selected_square = None
        self.status_label.setText("輪到你走（白方）")
        self.refresh_board()

    def refresh_board(self):
        self.board_canvas.update()

    def on_square_clicked(self, sq: int):
        if self.board.is_game_over() or self.board.turn != chess.WHITE:
            return
        if self._is_worker_running():
            return

        if self.selected_square is None:
            piece = self.board.piece_at(sq)
            if piece and piece.color == chess.WHITE:
                self.selected_square = sq
                self.refresh_board()
            return

        if sq == self.selected_square:
            self.selected_square = None
            self.refresh_board()
            return

        # 在 on_square_clicked 中替換原本的 promo_move 判斷：
        promo_moves = [
            mv for mv in self.board.legal_moves
            if mv.from_square == self.selected_square and mv.to_square == sq and mv.promotion
        ]
        if promo_moves:
            promo_map = {
                "皇后 (Queen)": chess.QUEEN,
                "城堡 (Rook)": chess.ROOK,
                "主教 (Bishop)": chess.BISHOP,
                "騎士 (Knight)": chess.KNIGHT,
            }
            choice, ok = QInputDialog.getItem(
                self, "兵的升變", "請選擇要升變的棋子：", list(promo_map.keys()), 0, False
            )
            if not ok:
                return
            chosen_move = chess.Move(self.selected_square, sq, promotion=promo_map[choice])
        else:
            chosen_move = chess.Move(self.selected_square, sq)

        if chosen_move in self.board.legal_moves:
            self.board.push(chosen_move)
            self.selected_square = None
            self.refresh_board()
            if not self._check_game_over():
                self._trigger_pet_turn()
        else:
            piece = self.board.piece_at(sq)
            self.selected_square = sq if (piece and piece.color == chess.WHITE) else None
            self.refresh_board()

    def _trigger_pet_turn(self):
        skill = self.skill_combo.currentData()
        self.status_label.setText("桌寵思考中... ♟️")
        self.pet.show_speech_bubble("讓我想想這步怎麼應對... ♟️")

        worker = StockfishMoveWorker(
            fen=self.board.fen(), skill_level=skill, think_time=0.4, parent=self
        )
        self.worker = worker

        def _on_finished():
            if self.worker is worker:
                self.worker = None
            worker.deleteLater()

        worker.move_ready.connect(self._on_pet_move)
        worker.error_occurred.connect(self._on_engine_error)
        worker.finished.connect(_on_finished)
        worker.start()

    def _on_pet_move(self, move_uci: str, eval_text: str):
        if move_uci:
            mv = chess.Move.from_uci(move_uci)
            if mv in self.board.legal_moves:
                self.board.push(mv)
        self.refresh_board()
        if not self._check_game_over():
            hint = f"（{eval_text}）" if eval_text else ""
            self.status_label.setText(f"輪到你走 {hint}")
            self.pet.show_speech_bubble(f"我走 {move_uci}！輪到你囉～")

    def _on_engine_error(self, err_msg: str):
        self.status_label.setText("引擎發生錯誤")
        self.pet.show_speech_bubble(err_msg)

    def _check_game_over(self) -> bool:
        if not self.board.is_game_over():
            return False
        outcome = self.board.outcome()
        if outcome is None or outcome.winner is None:
            text = "和局！這盤棋勢均力敵呢 🤝"
        elif outcome.winner == chess.WHITE:
            text = "你贏了！太強了吧 🎉"
            self.pet.favorability = min(getattr(self.pet, "favorability", 0) + 5, 100)
            self.pet.save_data()
        else:
            text = "我贏啦！再來挑戰一局嗎？😎"
        self.status_label.setText(text)
        self.pet.show_speech_bubble(text)
        return True
    def closeEvent(self, event):
        """關閉西洋棋視窗時安全斷開並等待 Stockfish 執行緒收尾"""
        if self._is_worker_running():
            try:
                self.worker.move_ready.disconnect()
                self.worker.error_occurred.disconnect()
            except Exception:
                pass
            self.worker.quit()
            self.worker.wait(1500)
        event.accept()
