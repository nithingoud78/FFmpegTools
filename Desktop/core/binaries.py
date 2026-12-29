"""Auto-discovery for FFmpeg, ffprobe, and Ghostscript across Windows installs."""
import glob
import os
import shutil
import sys
from typing import Optional


def _candidate_dirs() -> list[str]:
    dirs: list[str] = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        dirs.append(exe_dir)
        dirs.append(os.path.dirname(exe_dir))
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        dirs.append(meipass)
    here = os.path.dirname(os.path.abspath(__file__))
    dirs.extend([here, os.path.dirname(here), os.path.dirname(os.path.dirname(here))])

    # Common WinGet / Chocolatey / Scoop / local bin directories
    local_app = os.environ.get("LOCALAPPDATA", "")
    user_profile = os.environ.get("USERPROFILE", "")
    if local_app:
        dirs.append(os.path.join(local_app, "Microsoft", "WinGet", "Links"))
    if user_profile:
        dirs.append(os.path.join(user_profile, "scoop", "shims"))
    dirs.append(r"C:\ProgramData\chocolatey\bin")
    dirs.append(r"C:\ffmpeg\bin")
    return dirs


def _find_exec(names: list[str], extra_globs: list[str] | None = None) -> Optional[str]:
    for name in names:
        found = shutil.which(name)
        if found and os.path.isfile(found):
            return found

    for d in _candidate_dirs():
        for name in names:
            cand = os.path.join(d, name)
            if os.path.isfile(cand):
                return cand

    if extra_globs:
        matches: list[str] = []
        for pattern in extra_globs:
            matches.extend(glob.glob(pattern))
        # Prefer newest version directory first
        matches = sorted(set(matches), reverse=True)
        for m in matches:
            if os.path.isfile(m):
                return m
    return None


def find_ffmpeg() -> Optional[str]:
    globs = [
        r"C:\Program Files\ffmpeg*\bin\ffmpeg.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\WinGet\Packages\*ffmpeg*\*\bin\ffmpeg.exe"),
    ]
    return _find_exec(["ffmpeg.exe", "ffmpeg"], globs)


def find_ffprobe() -> Optional[str]:
    ff = find_ffmpeg()
    if ff:
        sibling = os.path.join(os.path.dirname(ff), "ffprobe.exe" if os.name == "nt" else "ffprobe")
        if os.path.isfile(sibling):
            return sibling
    globs = [
        r"C:\Program Files\ffmpeg*\bin\ffprobe.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\WinGet\Packages\*ffmpeg*\*\bin\ffprobe.exe"),
    ]
    return _find_exec(["ffprobe.exe", "ffprobe"], globs)


def find_ghostscript() -> Optional[str]:
    globs = [
        r"C:\Program Files\gs\gs*\bin\gswin64c.exe",
        r"C:\Program Files (x86)\gs\gs*\bin\gswin32c.exe",
    ]
    return _find_exec(["gswin64c.exe", "gswin64c", "gswin32c.exe", "gs.exe", "gs"], globs)
