# PyInstaller build recipe for Paint4Kids.
# Build with:  uv run pyinstaller paint4kids.spec --noconfirm
# Windows -> dist/Paint4Kids.exe (one file, no console window).
import sys

from PyInstaller.utils.hooks import collect_all, collect_data_files

datas = [("assets/paint4kids.ico", "assets"), ("assets/paint4kids.png", "assets")]
datas += collect_data_files("customtkinter")  # themes and fonts
binaries = []
hiddenimports = []
for pkg in ("tkinterdnd2", "pillow_heif"):  # tkdnd native library, HEIC decoder
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["run_paint4kids.py"],
    datas=datas,
    binaries=binaries,
    hiddenimports=hiddenimports,
    excludes=["matplotlib", "pytest", "IPython", "pandas", "scipy"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="Paint4Kids",
    console=False,
    icon="assets/paint4kids.ico",
    upx=False,
)
