"""Build standalone Windows Desktop executable Desktop/FileMorph.exe via PyInstaller."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

DESKTOP = Path(__file__).resolve().parent
ROOT = DESKTOP.parent
ASSETS = ROOT / "Assets"


def main():
    dist_dir = DESKTOP / "dist"
    build_dir = DESKTOP / "build"
    spec_file = DESKTOP / "FileMorph.spec"
    out_exe = ROOT / "FileMorph.exe"

    for p in (dist_dir, build_dir):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    spec_file.unlink(missing_ok=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "FileMorph",
        "--icon", str(ASSETS / "logo.ico"),
        "--add-data", f"{ASSETS / 'logo.ico'};Assets",
        "--add-data", f"{ASSETS / 'logo_mark.png'};Assets",
        "--add-data", f"{ASSETS / 'logo.png'};Assets",
        "--distpath", str(dist_dir),
        "--workpath", str(build_dir),
        "--specpath", str(DESKTOP),
        # Exclude unused heavy Qt/scientific modules to keep EXE slim & fast
        "--exclude-module", "PySide6.QtWebEngineCore",
        "--exclude-module", "PySide6.QtWebEngineWidgets",
        "--exclude-module", "PySide6.QtWebEngineQuick",
        "--exclude-module", "PySide6.QtQuick",
        "--exclude-module", "PySide6.QtQml",
        "--exclude-module", "PySide6.Qt3DCore",
        "--exclude-module", "PySide6.Qt3DRender",
        "--exclude-module", "PySide6.QtMultimedia",
        "--exclude-module", "PySide6.QtCharts",
        "--exclude-module", "PySide6.QtPdf",
        "--exclude-module", "PySide6.QtPdfWidgets",
        "--exclude-module", "PySide6.QtBluetooth",
        "--exclude-module", "PySide6.QtSql",
        "--exclude-module", "PySide6.QtTest",
        "--exclude-module", "PySide6.QtNetwork",
        "--exclude-module", "PySide6.QtOpenGL",
        "--exclude-module", "PySide6.QtDesigner",
        "--exclude-module", "numpy",
        "--exclude-module", "scipy",
        "--exclude-module", "onnxruntime",
        "--exclude-module", "trimesh",
        "--exclude-module", "reportlab",
        "--exclude-module", "openpyxl",
        "--exclude-module", "networkx",
        "--exclude-module", "matplotlib",
        "--exclude-module", "pandas",
        "--exclude-module", "tkinter",
        "--exclude-module", "customtkinter",
        str(DESKTOP / "filemorph.py"),
    ]
    print("Running PyInstaller...")
    res = subprocess.run(cmd, cwd=str(DESKTOP))
    if res.returncode != 0:
        sys.exit(res.returncode)

    built = dist_dir / "FileMorph.exe"
    if not built.exists():
        sys.exit("Build output FileMorph.exe not found!")

    os.replace(str(built), str(out_exe))
    shutil.rmtree(dist_dir, ignore_errors=True)
    shutil.rmtree(build_dir, ignore_errors=True)
    spec_file.unlink(missing_ok=True)
    mb = out_exe.stat().st_size / (1024 * 1024)
    print(f"Built {out_exe} ({mb:.1f} MB)")


if __name__ == "__main__":
    main()
