# PyInstaller spec - one-file Windows .exe.  Build:  pyinstaller AWCC_Power_App.spec
# assets/ (logo) and schema.sql are bundled; app.paths.resource_path() finds them inside the .exe (sys._MEIPASS).
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules("docx") + collect_submodules("openpyxl") + collect_submodules("PIL")

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[("assets", "assets"), ("app/db/schema.sql", "app/db")],
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "scipy"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AWCC_Power_App",
    debug=False,
    strip=False,
    upx=False,
    console=False,          # windowed app, no black console window
    runtime_tmpdir=None,
)
