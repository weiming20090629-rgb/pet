# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [
    ("assets", "assets"),
]
binaries = []

hiddenimports = [
    "src",
    "src.path_utils",
    "src.pet_actions",
    "src.pet_animation",
    "src.pet_menu",
    "src.pet_monitors",
    "src.pet_mouse_handler",
    "src.pet_shop",
    "src.pet_stock",
    "src.pet_voice",
    "src.pet_window",
    "src.punishment",
    "src.styles",
    "src.workers",
    "src.stockfish_engine",
    "src.chess_dialog",
    "src.chess_style",
    "chess",
    "chess.engine",
    "win32gui",
    "win32con",
    "google.genai",
    "miniaudio",
    "gtts",
]

for pkg in ("yfinance", "gtts", "miniaudio"):
    pkg_datas, pkg_bins, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_bins
    hiddenimports += pkg_hidden

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pydoc", "doctest"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DesktopPet",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # 不顯示 console 視窗（需要看錯誤訊息時再暫時改回 True）
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="DesktopPet",
)