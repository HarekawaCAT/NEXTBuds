# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = (
    collect_submodules("openfreebuds")
    + collect_submodules("openfreebuds_backend")
)

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[("../design/mockup.html", "design"), ("../assets/app-icon.svg", "assets")],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas"],
    noarchive=False,
)

pyz = PYZ(a.pure)

# 去掉 WebEngine 开发工具包和多余翻译，减小体积
a.datas = [
    entry
    for entry in a.datas
    if "devtools" not in entry[0] and "qtwebengine_locales" not in entry[0]
]

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="NEXTBuds",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="../assets/nextbuds.ico",
    version="../scripts/version_info.txt",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="NEXTBuds",
)
