# -*- mode: python ; coding: utf-8 -*-
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

block_cipher = None

# ── Packages whose complete submodules/data must be bundled ───────
# NOTE: "google.generativeai" was removed - no file imports it.
# "mediapipe" is REALLY in use again since the gesture control
# (actions/gesture_control.py) and must be bundled with its model files.
# The heavy optional dependencies (torch, tensorflow, ...) still stay
# out - see _excludes below; mediapipe does not need them for pure
# hand tracking.
_collect_packages = [
    "google.genai",
    "uvicorn",
    "cv2",
    "mediapipe",
]

# ── Packages that are NEVER needed and needlessly bloat the build
#    if they appear transitively somewhere as an optional dependency ───
_excludes = [
    "torch", "torchvision", "torchaudio",
    "tensorflow",
    "sklearn", "scipy",
    "spacy", "thinc",
    "lightning",
    "matplotlib",
    "pandas",
    "jax", "jaxlib",
    "google.genai.tests",
    "mediapipe.tasks.python.test",
    "mediapipe.tasks.python.benchmark",
]

datas = []
binaries = []
hiddenimports = []

for pkg in _collect_packages:
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

hiddenimports += collect_submodules("actions")
hiddenimports += collect_submodules("agents")
hiddenimports += collect_submodules("core")

# Windows-specific packages are only needed/found on Windows.
if sys.platform == "win32":
    hiddenimports += [
        "comtypes",
        "comtypes.stream",
        "pycaw",
        "pycaw.pycaw",
        "win10toast",
        "pywinauto",
        "win32com",
        "win32com.client",
        "winrt",
    ]

# ── Runtime data that main.py / dashboard / actions expect relative to
#    BASE_DIR or sys.executable ──────────────────────────────────────────
datas += [
    ("face.png",                 "."),
    ("renker_logo.png",          "."),
    ("renker_logo_r.png",        "."),
    ("assets/earth_texture.jpg", "assets"),
    ("assets/fonts",             "assets/fonts"),
    ("assets/icons",             "assets/icons"),
    ("core/prompt.txt",          "core"),
    ("core/lore.txt",            "core"),
    ("config_example",           "config_example"),
    ("dashboard/static",         "dashboard/static"),
    ("database/schema.sql",      "database"),
]

# Include cloudflared.exe separately as a binary (not a Python DLL, but an
# executable file that is started as an external process)
binaries += [
    ("bin/cloudflared.exe", "bin"),
]

# Embed the MSVC runtime so the app also starts on a freshly installed
# Windows (Qt6Core needs vcruntime140*/msvcp140; especially
# vcruntime140_1.dll is often missing on clean systems). Otherwise:
# "ImportError: DLL load failed while importing QtCore".
import os as _os
_sys32 = _os.path.join(_os.environ.get("SystemRoot", r"C:\Windows"), "System32")
for _rt in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll"):
    _rt_path = _os.path.join(_sys32, _rt)
    if _os.path.exists(_rt_path):
        binaries += [(_rt_path, ".")]

# Embed ICU: PyQt6 does not ship ICU, but Qt6Core imports icuuc.dll.
# On some Windows installations the icuuc/icuin forwarders (which point
# to the combined icu.dll) are missing -> "DLL load failed while importing
# QtCore". We embed the complete ICU set (forwarders + the real icu.dll),
# so the app starts independently of the system ICU.
for _icu in ("icuuc.dll", "icuin.dll", "icu.dll", "msvcp_win.dll"):
    _icu_path = _os.path.join(_sys32, _icu)
    if _os.path.exists(_icu_path):
        binaries += [(_icu_path, ".")]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_excludes,
    noarchive=False,
    optimize=0,
    cipher=block_cipher,
)
pyz = PYZ(a.pure, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='RENCORA',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='rencora.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='RENCORA',
)
