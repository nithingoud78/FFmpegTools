"""Real, cancellable, progress-reporting conversion engines for all 19 FileMorph tools."""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageOps
import pymupdf as fitz  # PyMuPDF

from .binaries import find_ffmpeg, find_ffprobe, find_ghostscript

CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

ProgressCallback = Callable[[float, str], None]


class JobCancelledError(Exception):
    pass


@dataclass
class JobResult:
    output_paths: list[str] = field(default_factory=list)
    input_bytes: int = 0
    output_bytes: int = 0
    message: str = ""
    warning: str = ""

    @property
    def primary_output(self) -> Optional[str]:
        return self.output_paths[0] if self.output_paths else None

    @property
    def savings_pct(self) -> Optional[float]:
        if self.input_bytes > 0 and self.output_bytes > 0:
            return (self.input_bytes - self.output_bytes) / self.input_bytes * 100.0
        return None


def format_size(num: int | float) -> str:
    if num < 1024:
        return f"{int(num)} B"
    if num < 1024 * 1024:
        return f"{num / 1024:.1f} KB"
    if num < 1024 * 1024 * 1024:
        return f"{num / (1024 * 1024):.2f} MB"
    return f"{num / (1024 * 1024 * 1024):.2f} GB"


def parse_size_to_bytes(size_str: str) -> int:
    s = (size_str or "").strip().upper()
    m = re.match(r"^([\d.]+)\s*(GB|G|MB|M|KB|K|B)?$", s)
    if not m:
        return 0
    val = float(m.group(1))
    unit = m.group(2) or "MB"
    mult = {"B": 1, "K": 1024, "KB": 1024, "M": 1024**2, "MB": 1024**2, "G": 1024**3, "GB": 1024**3}.get(unit, 1024**2)
    return int(val * mult)


def parse_page_range(spec: str, total_pages: int) -> list[int]:
    """Parse '1-3, 5, 8-10' into sorted unique 0-indexed page indices."""
    s = (spec or "").strip()
    if not s:
        return list(range(total_pages))
    pages: list[int] = []
    seen = set()
    try:
        for part in s.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a_str, b_str = part.split("-", 1)
                a = int(a_str.strip()) if a_str.strip() else 1
                b = int(b_str.strip()) if b_str.strip() else total_pages
                step = 1 if b >= a else -1
                for p in range(a, b + step, step):
                    idx = p - 1
                    if 0 <= idx < total_pages and idx not in seen:
                        seen.add(idx)
                        pages.append(idx)
            else:
                idx = int(part) - 1
                if 0 <= idx < total_pages and idx not in seen:
                    seen.add(idx)
                    pages.append(idx)
    except ValueError as exc:
        raise ValueError("Invalid page range. Use formats like 1-3, 5, 8.") from exc
    return pages


def parse_time_to_seconds(ts: str) -> Optional[float]:
    s = (ts or "").strip()
    if not s:
        return None
    parts = s.split(":")
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        return None
    if len(nums) == 1:
        return max(0.0, nums[0])
    if len(nums) == 2:
        return max(0.0, nums[0] * 60 + nums[1])
    if len(nums) == 3:
        return max(0.0, nums[0] * 3600 + nums[1] * 60 + nums[2])
    return None


def safe_output_path(input_file: str, suffix: str, ext: str) -> str:
    """Always saves in the exact same source folder; avoids overwriting input file."""
    folder = os.path.dirname(input_file)
    stem = Path(input_file).stem
    ext = ext if ext.startswith(".") else f".{ext}"
    candidate = os.path.join(folder, f"{stem}{suffix}{ext}")
    if os.path.abspath(candidate).lower() == os.path.abspath(input_file).lower():
        candidate = os.path.join(folder, f"{stem}{suffix or '_converted'}{ext}")
    return candidate


def probe_media_duration(path: str) -> float:
    ffprobe = find_ffprobe()
    if not ffprobe:
        return 0.0
    try:
        proc = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            timeout=10, creationflags=CREATE_NO_WINDOW,
        )
        return max(0.0, float(proc.stdout.strip()))
    except Exception:
        return 0.0


def probe_media_info(path: str) -> str:
    """Short human-friendly badge text for file rows."""
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        try:
            with fitz.open(path) as doc:
                n = len(doc)
                return f"{n} page{'s' if n != 1 else ''}"
        except Exception:
            return ""
    if ext in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".gif", ".ico", ".avif", ".tga", ".ppm", ".jfif"}:
        try:
            with Image.open(path) as img:
                return f"{img.width}×{img.height}"
        except Exception:
            return ""
    dur = probe_media_duration(path)
    if dur > 0:
        mins, secs = divmod(int(round(dur)), 60)
        hrs, mins = divmod(mins, 60)
        return f"{hrs}:{mins:02d}:{secs:02d}" if hrs else f"{mins}:{secs:02d}"
    return ""


def _run_ffmpeg_with_progress(
    cmd: list[str],
    duration: float,
    cancel_event: threading.Event,
    on_progress: Callable[[float], None],
) -> None:
    if cancel_event.is_set():
        raise JobCancelledError()

    full_cmd = [cmd[0], "-progress", "pipe:1", "-nostats"] + cmd[1:]
    proc = subprocess.Popen(
        full_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        creationflags=CREATE_NO_WINDOW,
    )
    stderr_lines: list[str] = []

    def _drain_err():
        if proc.stderr:
            for line in proc.stderr:
                stderr_lines.append(line)
                if len(stderr_lines) > 40:
                    stderr_lines.pop(0)

    t_err = threading.Thread(target=_drain_err, daemon=True)
    t_err.start()

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                raise JobCancelledError()

            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                raw = line.split("=", 1)[1].strip()
                if raw.isdigit() and duration > 0:
                    sec = int(raw) / 1_000_000.0
                    on_progress(min(0.99, max(0.0, sec / duration)))
            elif line.startswith("progress=end"):
                on_progress(1.0)

        proc.wait()
        t_err.join(timeout=2)
        if cancel_event.is_set():
            raise JobCancelledError()
        if proc.returncode != 0:
            err = "".join(stderr_lines[-8:]).strip()
            raise RuntimeError(err or f"FFmpeg exited with code {proc.returncode}")
    except JobCancelledError:
        if proc.poll() is None:
            proc.kill()
        raise


def _check_cancel(cancel_event: threading.Event):
    if cancel_event.is_set():
        raise JobCancelledError()


def _flatten_alpha_for_jpeg(img: Image.Image, bg=(255, 255, 255)) -> Image.Image:
    if img.mode in ("RGBA", "LA", "PA"):
        canvas = Image.new("RGB", img.size, bg)
        alpha = img.split()[-1]
        canvas.paste(img.convert("RGB"), mask=alpha)
        return canvas
    if img.mode == "P":
        return _flatten_alpha_for_jpeg(img.convert("RGBA"), bg)
    return img.convert("RGB")


def _build_scale_filter(resolution: str) -> str | None:
    if resolution == "original" or not resolution:
        return None
    h = int(resolution)
    return f"scale=-2:'min({h},ih)':flags=lanczos"


def run_job(
    tool_id: str,
    files: list[str],
    opts: dict,
    cancel_event: threading.Event,
    on_progress: ProgressCallback,
) -> JobResult:
    """Dispatch any of the 19 tools and return aggregated JobResult."""
    if not files:
        raise ValueError("Please select at least one file.")

    # Multi-input combined jobs
    if tool_id == "pdf_merge":
        return _pdf_merge(files, cancel_event, on_progress)
    if tool_id == "image_to_pdf":
        return _images_to_pdf(files, opts, cancel_event, on_progress)

    result = JobResult()
    total = len(files)

    handlers = {
        "video_mp4": _video_to_mp4,
        "video_compress": _video_compress,
        "video_gif": _video_to_gif,
        "video_frames": _video_to_frames,
        "video_trim": _video_trim,
        "audio_wav": _audio_to_wav,
        "audio_mp3": _audio_to_mp3,
        "audio_convert": _audio_convert,
        "image_compress": _image_compress,
        "image_convert": _image_convert,
        "image_resize": _image_resize,
        "image_to_ico": _image_to_ico,
        "pdf_compress": _pdf_compress,
        "pdf_to_image": _pdf_to_image,
        "pdf_split": _pdf_split,
        "pdf_rotate": _pdf_rotate,
        "pdf_to_text": _pdf_to_text,
    }
    fn = handlers.get(tool_id)
    if fn is None:
        raise ValueError(f"Unknown tool: {tool_id}")

    for idx, fpath in enumerate(files):
        _check_cancel(cancel_event)
        base_name = os.path.basename(fpath)
        in_sz = os.path.getsize(fpath) if os.path.exists(fpath) else 0
        result.input_bytes += in_sz

        def sub_progress(p: float, label: str = ""):
            overall = (idx + min(1.0, max(0.0, p))) / total
            prefix = f"{idx + 1}/{total} · " if total > 1 else ""
            on_progress(overall, f"{prefix}{label or base_name}")

        on_progress(idx / total, f"{idx + 1}/{total} · {base_name}" if total > 1 else f"Processing {base_name}…")
        outs = fn(fpath, opts, cancel_event, sub_progress)
        if isinstance(outs, tuple):
            paths_list, warn_msg = outs
            if warn_msg:
                result.warning = warn_msg
        else:
            paths_list = outs
        result.output_paths.extend(paths_list)
        for o in paths_list:
            if os.path.exists(o):
                result.output_bytes += os.path.getsize(o)

    on_progress(1.0, "Done")
    count = len(result.output_paths)
    if count == 1:
        result.message = f"Saved {os.path.basename(result.output_paths[0])}"
    else:
        result.message = f"Saved {count} files"
    return result


# ───────────────────────── VIDEO ─────────────────────────

def _require_ffmpeg() -> str:
    ff = find_ffmpeg()
    if not ff:
        raise RuntimeError("FFmpeg not found. Install FFmpeg and add it to PATH.")
    return ff


def _video_to_mp4(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    out = safe_output_path(path, "", ".mp4")
    crf = {"high": "18", "balanced": "23", "compact": "28"}.get(opts.get("quality", "balanced"), "23")
    preset = {"high": "slow", "balanced": "medium", "compact": "fast"}.get(opts.get("quality", "balanced"), "medium")
    vf = _build_scale_filter(opts.get("resolution", "original"))

    cmd = [ff, "-y", "-i", path]
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if opts.get("mute"):
        cmd += ["-an"]
    else:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    cmd += [out]

    dur = probe_media_duration(path)
    _run_ffmpeg_with_progress(cmd, dur, cancel, lambda p: prog(p, f"Encoding {os.path.basename(path)} ({int(p*100)}%)"))
    return [out]


def _video_compress(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    out = safe_output_path(path, "_compressed", ".mp4")
    dur = probe_media_duration(path)
    vf = _build_scale_filter(opts.get("resolution", "720"))
    mute = bool(opts.get("mute"))

    if opts.get("mode") == "target" and dur > 0:
        target_mb = max(0.5, float(opts.get("target_mb", 15)))
        total_kbps = (target_mb * 8192) / dur
        audio_kbps = 0 if mute else min(128, max(48, int(total_kbps * 0.14)))
        video_kbps = max(120, int(total_kbps - audio_kbps))
        cmd = [ff, "-y", "-i", path]
        if vf:
            cmd += ["-vf", vf]
        cmd += ["-c:v", "libx264", "-preset", "medium",
                "-b:v", f"{video_kbps}k", "-maxrate", f"{int(video_kbps*1.35)}k",
                "-bufsize", f"{int(video_kbps*2)}k", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        cmd += ["-an"] if mute else ["-c:a", "aac", "-b:a", f"{audio_kbps}k"]
        cmd += [out]
    else:
        crf = {"light": "24", "balanced": "28", "strong": "33"}.get(opts.get("preset", "balanced"), "28")
        cmd = [ff, "-y", "-i", path]
        if vf:
            cmd += ["-vf", vf]
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", crf, "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        cmd += ["-an"] if mute else ["-c:a", "aac", "-b:a", "128k"]
        cmd += [out]

    _run_ffmpeg_with_progress(cmd, dur, cancel, lambda p: prog(p, f"Compressing {os.path.basename(path)} ({int(p*100)}%)"))
    return [out]


def _video_to_gif(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    out = safe_output_path(path, "", ".gif")
    fps = max(1, min(30, int(opts.get("fps", 15))))
    width = int(opts.get("width", 480) or 0)
    start = (opts.get("start") or "").strip()
    duration = float(opts.get("duration", 0) or 0)

    filters = [f"fps={fps}"]
    if width > 0:
        filters.append(f"scale={width}:-1:flags=lanczos")
    vf_base = ",".join(filters)

    trim_args: list[str] = []
    if start:
        trim_args += ["-ss", start]
    if duration > 0:
        trim_args += ["-t", str(duration)]

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        palette = tf.name
    try:
        dur = duration if duration > 0 else probe_media_duration(path)
        cmd1 = [ff, "-y"] + trim_args + ["-i", path, "-vf", f"{vf_base},palettegen=stats_mode=diff", palette]
        _run_ffmpeg_with_progress(cmd1, dur, cancel, lambda p: prog(p * 0.45, f"Building palette ({int(p*100)}%)"))

        cmd2 = [ff, "-y"] + trim_args + ["-i", path, "-i", palette,
                "-lavfi", f"{vf_base} [x]; [x][1:v] paletteuse=dither=sierra2_4a", out]
        _run_ffmpeg_with_progress(cmd2, dur, cancel, lambda p: prog(0.45 + p * 0.55, f"Rendering GIF ({int(p*100)}%)"))
        return [out]
    finally:
        if os.path.exists(palette):
            try:
                os.remove(palette)
            except OSError:
                pass


def _video_to_frames(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    folder = os.path.dirname(path)
    stem = Path(path).stem
    fmt = opts.get("format", "png")
    mode = opts.get("mode", "interval")

    if mode == "single":
        ts = (opts.get("timestamp") or "00:00:01").strip()
        out = safe_output_path(path, "_frame", f".{fmt}")
        cmd = [ff, "-y", "-ss", ts, "-i", path, "-frames:v", "1"]
        if fmt == "jpg":
            cmd += ["-q:v", "2"]
        cmd += [out]
        _run_ffmpeg_with_progress(cmd, 0.0, cancel, lambda p: prog(p, "Capturing frame…"))
        return [out] if os.path.exists(out) else []

    fps = max(0.1, float(opts.get("fps", 1)))
    max_frames = max(1, int(opts.get("max_frames", 20)))
    pattern = os.path.join(folder, f"{stem}_frame_%03d.{fmt}")
    cmd = [ff, "-y", "-i", path, "-vf", f"fps={fps}", "-frames:v", str(max_frames)]
    if fmt == "jpg":
        cmd += ["-q:v", "2"]
    cmd += [pattern]

    dur = probe_media_duration(path)
    _run_ffmpeg_with_progress(cmd, dur, cancel, lambda p: prog(p, f"Extracting frames ({int(p*100)}%)"))
    produced = sorted(
        os.path.join(folder, f)
        for f in os.listdir(folder)
        if f.startswith(f"{stem}_frame_") and f.lower().endswith(f".{fmt}")
    )
    return produced


def _video_trim(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    ext = Path(path).suffix or ".mp4"
    start = (opts.get("start") or "").strip()
    end = (opts.get("end") or "").strip()
    mute = bool(opts.get("mute"))
    fast = bool(opts.get("fast_copy", True))

    suffix = "_muted" if mute and not start and not end else "_trimmed"
    out = safe_output_path(path, suffix, ext if fast else ".mp4")

    cmd = [ff, "-y"]
    if start:
        cmd += ["-ss", start]
    cmd += ["-i", path]
    if end:
        s_sec = parse_time_to_seconds(start) or 0.0
        e_sec = parse_time_to_seconds(end)
        if e_sec is None:
            raise ValueError("Invalid end timestamp. Use HH:MM:SS or seconds.")
        if e_sec <= s_sec:
            raise ValueError("End time must be greater than start time.")
        cmd += ["-t", f"{e_sec - s_sec:.3f}"]

    if fast:
        cmd += ["-c", "copy"]
        if mute:
            cmd += ["-an"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        cmd += ["-an"] if mute else ["-c:a", "aac", "-b:a", "192k"]
    cmd += [out]

    dur = probe_media_duration(path)
    _run_ffmpeg_with_progress(cmd, dur, cancel, lambda p: prog(p, f"Exporting clip ({int(p*100)}%)"))
    return [out]


# ───────────────────────── AUDIO ─────────────────────────

def _audio_to_wav(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    out = safe_output_path(path, "", ".wav")
    sr = str(opts.get("sample_rate", "44100"))
    ch = str(opts.get("channels", "2"))
    cmd = [ff, "-y", "-i", path, "-vn", "-acodec", "pcm_s16le", "-ar", sr, "-ac", ch, out]
    dur = probe_media_duration(path)
    _run_ffmpeg_with_progress(cmd, dur, cancel, lambda p: prog(p, f"Extracting WAV ({int(p*100)}%)"))
    return [out]


def _audio_to_mp3(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    out = safe_output_path(path, "", ".mp3")
    br = opts.get("bitrate", "192k")
    ch = str(opts.get("channels", "2"))
    cmd = [ff, "-y", "-i", path, "-vn", "-c:a", "libmp3lame", "-b:a", br, "-ac", ch, out]
    dur = probe_media_duration(path)
    _run_ffmpeg_with_progress(cmd, dur, cancel, lambda p: prog(p, f"Encoding MP3 ({int(p*100)}%)"))
    return [out]


def _audio_convert(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    ff = _require_ffmpeg()
    fmt = opts.get("format", "m4a")
    br = opts.get("bitrate", "192k")
    start = (opts.get("start") or "").strip()
    end = (opts.get("end") or "").strip()
    out = safe_output_path(path, "_converted" if Path(path).suffix.lower() == f".{fmt}" else "", f".{fmt}")

    cmd = [ff, "-y"]
    if start:
        cmd += ["-ss", start]
    cmd += ["-i", path]
    if end:
        s_sec = parse_time_to_seconds(start) or 0.0
        e_sec = parse_time_to_seconds(end)
        if e_sec is None:
            raise ValueError("Invalid end timestamp. Use HH:MM:SS or seconds.")
        if e_sec <= s_sec:
            raise ValueError("End time must be greater than start time.")
        cmd += ["-t", f"{e_sec - s_sec:.3f}"]
    cmd += ["-vn"]
    if fmt == "mp3":
        cmd += ["-c:a", "libmp3lame", "-b:a", br]
    elif fmt == "m4a":
        cmd += ["-c:a", "aac", "-b:a", br]
    elif fmt == "wav":
        cmd += ["-c:a", "pcm_s16le", "-ar", "44100"]
    elif fmt == "flac":
        cmd += ["-c:a", "flac"]
    elif fmt == "ogg":
        cmd += ["-c:a", "libvorbis", "-b:a", br]
    cmd += [out]

    dur = probe_media_duration(path)
    _run_ffmpeg_with_progress(cmd, dur, cancel, lambda p: prog(p, f"Converting audio ({int(p*100)}%)"))
    return [out]


# ───────────────────────── IMAGE ─────────────────────────

def _save_image_buf(img: Image.Image, ext: str, quality: int, strip_meta: bool, colors: int | None = None) -> bytes:
    buf = io.BytesIO()
    ext = ext.lower()
    exif = b"" if strip_meta else img.info.get("exif", b"")
    if ext in (".jpg", ".jpeg", ".jfif"):
        out_img = _flatten_alpha_for_jpeg(img)
        kwargs = {"format": "JPEG", "quality": quality, "optimize": True, "progressive": True}
        if exif:
            kwargs["exif"] = exif
        out_img.save(buf, **kwargs)
    elif ext == ".png":
        out_img = img
        if colors and img.mode not in ("1", "L"):
            src = img.convert("RGBA") if img.mode not in ("RGB", "RGBA") else img
            out_img = src.quantize(colors=colors, method=Image.Quantize.FASTOCTREE if src.mode == "RGBA" else Image.Quantize.MEDIANCUT)
        out_img.save(buf, format="PNG", optimize=True, compress_level=9)
    elif ext == ".webp":
        kwargs = {"format": "WEBP", "quality": quality, "method": 6}
        if exif:
            kwargs["exif"] = exif
        img.save(buf, **kwargs)
    elif ext == ".avif":
        img.save(buf, format="AVIF", quality=quality)
    elif ext == ".bmp":
        _flatten_alpha_for_jpeg(img).save(buf, format="BMP")
    elif ext in (".tif", ".tiff"):
        img.save(buf, format="TIFF", compression="tiff_lzw")
    elif ext == ".gif":
        img.convert("P", palette=Image.Palette.ADAPTIVE, colors=256).save(buf, format="GIF", optimize=True)
    else:
        img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _image_compress(path: str, opts: dict, cancel: threading.Event, prog) -> list[str] | tuple[list[str], str]:
    orig_ext = Path(path).suffix.lower() or ".jpg"
    fmt = opts.get("format", "original")
    target_ext = orig_ext if fmt == "original" else f".{fmt}"
    if target_ext in (".jpeg", ".jfif"):
        target_ext = ".jpg"
    strip_meta = bool(opts.get("strip_meta", True))
    out = safe_output_path(path, "_compressed", target_ext)

    with Image.open(path) as raw:
        img = ImageOps.exif_transpose(raw).copy()

    if opts.get("mode") == "quality":
        q = int(opts.get("quality", 75))
        prog(0.4, f"Compressing {os.path.basename(path)}…")
        colors = None
        if target_ext == ".png" and q < 80:
            colors = max(16, int(256 * (q / 85.0)))
        data = _save_image_buf(img, target_ext, q, strip_meta, colors=colors)
        with open(out, "wb") as f:
            f.write(data)
        prog(1.0, "Done")
        return [out]

    min_kb = max(1, int(opts.get("min_kb", 50) or 50))
    max_kb = max(1, int(opts.get("max_kb", 150) or 150))
    if min_kb > max_kb:
        min_kb, max_kb = max_kb, min_kb
    min_b, max_b = min_kb * 1024, max_kb * 1024
    mid_b = (min_b + max_b) / 2.0

    best_data: bytes | None = None
    best_dist = float("inf")
    smallest_data: bytes | None = None
    smallest_len = float("inf")

    def _consider(data: bytes) -> bool:
        nonlocal best_data, best_dist, smallest_data, smallest_len
        sz = len(data)
        if sz < smallest_len:
            smallest_len, smallest_data = sz, data
        if sz <= max_b:
            dist = abs(sz - mid_b)
            if dist < best_dist:
                best_dist, best_data = dist, data
            if sz >= min_b:
                return True
        return False

    # Start with standard scale steps, then adaptively shrink using sqrt(target/size)
    # so even uncompressed formats (BMP/TIFF) or 8K PNGs reliably hit <= max_kb.
    scale = 1.0
    step = 0
    max_steps = 18
    while step < max_steps:
        _check_cancel(cancel)
        prog(min(0.95, step / 10.0), f"Optimizing {os.path.basename(path)} ({int(round(scale * 100))}%)")
        nw = max(16, int(round(img.width * scale)))
        nh = max(16, int(round(img.height * scale)))
        cur = img if scale >= 0.999 else img.resize((nw, nh), Image.Resampling.LANCZOS)
        last_sz = 0

        if target_ext == ".png":
            for colors in (None, 256, 128, 64, 32, 16):
                _check_cancel(cancel)
                data = _save_image_buf(cur, target_ext, 90, strip_meta, colors=colors)
                last_sz = len(data)
                if _consider(data):
                    with open(out, "wb") as f:
                        f.write(data)
                    return [out]
        elif target_ext in (".jpg", ".jpeg", ".webp", ".avif"):
            lo, hi = 10, 95
            while lo <= hi:
                _check_cancel(cancel)
                mid = (lo + hi) // 2
                data = _save_image_buf(cur, target_ext, mid, strip_meta)
                last_sz = len(data)
                if _consider(data):
                    with open(out, "wb") as f:
                        f.write(data)
                    return [out]
                if len(data) <= max_b:
                    lo = mid + 1
                else:
                    hi = mid - 1
        elif target_ext == ".gif":
            for colors in (256, 128, 64, 32, 16):
                _check_cancel(cancel)
                buf = io.BytesIO()
                cur.convert("P", palette=Image.Palette.ADAPTIVE, colors=colors).save(buf, format="GIF", optimize=True)
                data = buf.getvalue()
                last_sz = len(data)
                if _consider(data):
                    with open(out, "wb") as f:
                        f.write(data)
                    return [out]
        else:
            data = _save_image_buf(cur, target_ext, 85, strip_meta)
            last_sz = len(data)
            if _consider(data):
                with open(out, "wb") as f:
                    f.write(data)
                return [out]

        if best_data is not None:
            break
        if nw <= 16 and nh <= 16:
            break

        # Adaptive scale step based on measured file size ratio (with safety floor)
        ratio_src = max(last_sz, 1)
        if target_ext in (".bmp", ".tif", ".tiff", ".ppm", ".tga") and last_sz > max_b:
            est = (max_b / ratio_src) ** 0.5 * 0.94
            next_scale = min(scale * 0.85, max(0.03, scale * est))
        else:
            est = (max_b / ratio_src) ** 0.5 * 0.92
            next_scale = min(scale * 0.82, max(0.03, scale * max(0.35, est)))
        scale = next_scale
        step += 1

    final = best_data if best_data is not None else smallest_data
    if final is None:
        raise RuntimeError("Could not compress image.")
    with open(out, "wb") as f:
        f.write(final)
    warn = ""
    if len(final) > max_b:
        warn = f"Closest size reached ({format_size(len(final))}). Try JPG or WebP for smaller files."
    return [out], warn


def _image_convert(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    _check_cancel(cancel)
    fmt = opts.get("format", "webp").lower()
    ext = f".{fmt}"
    q = int(opts.get("quality", 88))
    out = safe_output_path(path, "_converted" if Path(path).suffix.lower() == ext else "", ext)
    with Image.open(path) as raw:
        img = ImageOps.exif_transpose(raw).copy()
    prog(0.5, f"Converting to {fmt.upper()}…")
    data = _save_image_buf(img, ext, q, strip_meta=False)
    with open(out, "wb") as f:
        f.write(data)
    return [out]


def _image_resize(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    _check_cancel(cancel)
    orig_ext = Path(path).suffix.lower() or ".png"
    out = safe_output_path(path, "_resized", orig_ext)

    with Image.open(path) as raw:
        img = ImageOps.exif_transpose(raw).copy()

    mode = opts.get("mode", "percent")
    if mode == "percent":
        pct = max(5, float(opts.get("percent", 50))) / 100.0
        nw, nh = max(1, int(img.width * pct)), max(1, int(img.height * pct))
        img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    elif mode == "dimensions":
        tw = max(1, int(opts.get("width", img.width)))
        th = max(1, int(opts.get("height", img.height)))
        if opts.get("keep_aspect", True):
            img.thumbnail((tw, th), Image.Resampling.LANCZOS)
        else:
            img = img.resize((tw, th), Image.Resampling.LANCZOS)
    elif mode == "preset":
        pw, ph = map(int, opts.get("preset", "1920x1080").split("x"))
        img = ImageOps.fit(img, (pw, ph), method=Image.Resampling.LANCZOS)

    rot = int(opts.get("rotate", "0"))
    if rot:
        img = img.rotate(-rot, expand=True)
    if opts.get("flip_h"):
        img = ImageOps.mirror(img)

    prog(0.6, f"Saving {img.width}×{img.height}…")
    data = _save_image_buf(img, orig_ext, 92, strip_meta=False)
    with open(out, "wb") as f:
        f.write(data)
    return [out]


def _images_to_pdf(files: list[str], opts: dict, cancel: threading.Event, prog) -> JobResult:
    res = JobResult(input_bytes=sum(os.path.getsize(f) for f in files if os.path.exists(f)))
    out = safe_output_path(files[0], "_images" if len(files) > 1 else "", ".pdf")
    page_size = opts.get("page_size", "a4")
    orient = opts.get("orientation", "auto")
    margin = float(opts.get("margin", "18") or 0)

    sizes_pt = {"a4": (595.28, 841.89), "letter": (612.0, 792.0)}
    doc = fitz.open()
    try:
        for i, fp in enumerate(files):
            _check_cancel(cancel)
            prog(i / len(files), f"Adding image {i + 1}/{len(files)}…")
            with Image.open(fp) as raw:
                im = ImageOps.exif_transpose(raw)
                im = _flatten_alpha_for_jpeg(im)
                iw, ih = im.size
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=92, optimize=True)
                img_bytes = buf.getvalue()

            if page_size == "fit":
                pw, ph = iw * 0.75, ih * 0.75
                page = doc.new_page(width=pw, height=ph)
                page.insert_image(fitz.Rect(0, 0, pw, ph), stream=img_bytes)
            else:
                pw, ph = sizes_pt.get(page_size, sizes_pt["a4"])
                if orient == "landscape" or (orient == "auto" and iw > ih):
                    pw, ph = ph, pw
                page = doc.new_page(width=pw, height=ph)
                avail_w = max(10, pw - margin * 2)
                avail_h = max(10, ph - margin * 2)
                scale = min(avail_w / iw, avail_h / ih)
                dw, dh = iw * scale, ih * scale
                x0 = (pw - dw) / 2
                y0 = (ph - dh) / 2
                page.insert_image(fitz.Rect(x0, y0, x0 + dw, y0 + dh), stream=img_bytes)

        doc.save(out, deflate=True, garbage=3)
    finally:
        doc.close()

    res.output_paths = [out]
    res.output_bytes = os.path.getsize(out)
    res.message = f"Saved {os.path.basename(out)}"
    prog(1.0, "Done")
    return res


def _image_to_ico(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    _check_cancel(cancel)
    out = safe_output_path(path, "", ".ico")
    max_sz = int(opts.get("max_size", "256"))
    fit_mode = opts.get("fit_mode", "pad")
    all_sizes = [16, 24, 32, 48, 64, 128, 256]
    sizes = [s for s in all_sizes if s <= max_sz]

    with Image.open(path) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGBA")

    if fit_mode == "crop":
        square = ImageOps.fit(im, (max_sz, max_sz), method=Image.Resampling.LANCZOS)
    else:
        im.thumbnail((max_sz, max_sz), Image.Resampling.LANCZOS)
        square = Image.new("RGBA", (max_sz, max_sz), (0, 0, 0, 0))
        square.paste(im, ((max_sz - im.width) // 2, (max_sz - im.height) // 2), im)

    prog(0.6, "Packing multi-size ICO…")
    frames = [square.resize((s, s), Image.Resampling.LANCZOS) for s in sizes]
    frames[-1].save(out, format="ICO", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    return [out]


# ───────────────────────── PDF ─────────────────────────

def _compress_pdf_pymupdf(path: str, out: str, target_bytes: int, cancel: threading.Event, prog) -> int:
    """Native PyMuPDF fallback/fast compressor that recompresses embedded images."""
    profiles = [(180, 82), (144, 72), (110, 62), (88, 52), (72, 42)]
    best_bytes: bytes | None = None
    best_sz = float("inf")

    for i, (dpi, q) in enumerate(profiles):
        _check_cancel(cancel)
        prog(i / len(profiles), f"Optimizing PDF ({dpi} DPI)…")
        with fitz.open(path) as doc:
            seen_xrefs = set()
            for page in doc:
                for info in page.get_images(full=True):
                    xref = info[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    try:
                        base = doc.extract_image(xref)
                        if not base or not base.get("image"):
                            continue
                        w, h = base["width"], base["height"]
                        if w < 100 and h < 100:
                            continue
                        with Image.open(io.BytesIO(base["image"])) as im:
                            im = _flatten_alpha_for_jpeg(im)
                            max_dim = max(400, int(dpi * 10))
                            if max(im.width, im.height) > max_dim:
                                im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                            buf = io.BytesIO()
                            im.save(buf, format="JPEG", quality=q, optimize=True)
                            new_bytes = buf.getvalue()
                        if len(new_bytes) < len(base["image"]):
                            doc.update_stream(xref, new_bytes)
                    except Exception:
                        continue
            data = doc.tobytes(garbage=4, deflate=True, clean=True)
        sz = len(data)
        if sz < best_sz:
            best_sz, best_bytes = sz, data
        if sz <= target_bytes:
            break

    if best_bytes is None:
        shutil.copyfile(path, out)
        return os.path.getsize(out)
    with open(out, "wb") as f:
        f.write(best_bytes)
    return len(best_bytes)


def _compress_pdf_ghostscript(gs: str, path: str, out: str, target_bytes: int, cancel: threading.Event, prog) -> tuple[bool, int]:
    """Compress PDF with Ghostscript using explicit downsampling + QFactor distiller params."""
    # Higher QFactor = stronger JPEG compression (0.30 ≈ high quality, 1.25 ≈ compact)
    profiles = [
        (180, 0.25),
        (150, 0.40),
        (120, 0.58),
        (96, 0.78),
        (72, 0.98),
        (60, 1.22),
        (48, 1.45),
    ]
    best_tmp: Optional[str] = None
    best_sz = float("inf")
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        test_path = tf.name
    try:
        for i, (dpi, qf) in enumerate(profiles):
            _check_cancel(cancel)
            prog(i / len(profiles), f"Ghostscript {dpi} DPI…")
            cmd = [
                gs, "-q", "-dBATCH", "-dNOPAUSE", "-dSAFER",
                "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
                "-dDetectDuplicateImages=true", "-dCompressFonts=true", "-dSubsetFonts=true",
                "-dDownsampleColorImages=true", "-dColorImageDownsampleType=/Bicubic",
                f"-dColorImageResolution={dpi}", "-dColorImageDownsampleThreshold=1.0",
                "-dDownsampleGrayImages=true", "-dGrayImageDownsampleType=/Bicubic",
                f"-dGrayImageResolution={dpi}", "-dGrayImageDownsampleThreshold=1.0",
                "-dDownsampleMonoImages=true", "-dMonoImageDownsampleType=/Subsample",
                "-dMonoImageResolution=150", "-dMonoImageDownsampleThreshold=1.0",
                "-dAutoFilterColorImages=false", "-dColorImageFilter=/DCTEncode",
                "-dAutoFilterGrayImages=false", "-dGrayImageFilter=/DCTEncode",
                "-dPassThroughJPEGImages=false",
                f"-sOutputFile={test_path}",
                "-c", f"<< /ColorImageDict << /QFactor {qf} /Blend 1 /HSample [2 1 1 2] /VSample [2 1 1 2] >> >> setdistillerparams",
                "-f", path,
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=CREATE_NO_WINDOW)
            if os.path.exists(test_path):
                sz = os.path.getsize(test_path)
                if 0 < sz < best_sz:
                    best_sz = sz
                    if best_tmp and os.path.exists(best_tmp):
                        os.remove(best_tmp)
                    best_tmp = test_path + ".best"
                    shutil.copyfile(test_path, best_tmp)
                if 0 < sz <= target_bytes:
                    shutil.copyfile(test_path, out)
                    return True, sz
        if best_tmp and os.path.exists(best_tmp):
            shutil.copyfile(best_tmp, out)
            return True, int(best_sz)
        return False, 0
    finally:
        for p in (test_path, test_path + ".best"):
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass


def _pdf_compress(path: str, opts: dict, cancel: threading.Event, prog) -> list[str] | tuple[list[str], str]:
    out = safe_output_path(path, "_compressed", ".pdf")
    orig_sz = os.path.getsize(path) if os.path.exists(path) else 0
    target = parse_size_to_bytes(opts.get("target_size", "2MB")) or (2 * 1024 * 1024)
    engine = opts.get("engine", "auto")
    gs = find_ghostscript() if engine in ("auto", "ghostscript") else None

    if engine == "ghostscript" and not gs:
        raise RuntimeError("Ghostscript not found. Switch engine to Auto or Built-in.")

    best_sz = orig_sz + 1
    if gs:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
            gs_out = tf.name
        try:
            ok, gs_sz = _compress_pdf_ghostscript(gs, path, gs_out, target, cancel, prog)
            if ok and 0 < gs_sz < best_sz:
                shutil.copyfile(gs_out, out)
                best_sz = gs_sz
        finally:
            if os.path.exists(gs_out):
                try:
                    os.remove(gs_out)
                except OSError:
                    pass
        if engine == "ghostscript":
            if best_sz > orig_sz:
                shutil.copyfile(path, out)
                return [out], "PDF is already well optimized."
            return [out], (f"Closest size reached ({format_size(best_sz)})." if best_sz > target else "")

    # In Auto mode, also run built-in PyMuPDF if GS missed the target or isn't available
    if engine == "pymupdf" or best_sz > target:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
            mu_out = tf.name
        try:
            mu_sz = _compress_pdf_pymupdf(path, mu_out, target, cancel, prog)
            if 0 < mu_sz < best_sz:
                shutil.copyfile(mu_out, out)
                best_sz = mu_sz
        finally:
            if os.path.exists(mu_out):
                try:
                    os.remove(mu_out)
                except OSError:
                    pass

    if not os.path.exists(out) or best_sz >= orig_sz:
        shutil.copyfile(path, out)
        return [out], "PDF is already compact — kept smallest version."
    warn = f"Closest size reached ({format_size(best_sz)})." if best_sz > target else ""
    return [out], warn


def _pdf_to_image(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    folder = os.path.dirname(path)
    stem = Path(path).stem
    fmt = opts.get("format", "jpg").lower()
    dpi = int(opts.get("dpi", "200"))
    outputs: list[str] = []

    with fitz.open(path) as doc:
        pages = parse_page_range(opts.get("pages", ""), len(doc))
        if not pages:
            raise ValueError("No valid pages in range.")

        for i, p_idx in enumerate(pages):
            _check_cancel(cancel)
            prog(i / len(pages), f"Rendering page {p_idx + 1}/{len(doc)}…")
            page = doc[p_idx]
            out_path = os.path.join(folder, f"{stem}_page_{p_idx + 1:03d}.{fmt}")

            if fmt == "svg":
                svg = page.get_svg_image()
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(svg)
            else:
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                if fmt == "png":
                    pix.save(out_path)
                elif fmt == "ppm":
                    pix.save(out_path)
                else:
                    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    data = _save_image_buf(im, f".{fmt}", 94, strip_meta=True)
                    with open(out_path, "wb") as f:
                        f.write(data)
            outputs.append(out_path)
    return outputs


def _pdf_merge(files: list[str], cancel: threading.Event, prog) -> JobResult:
    if len(files) < 2:
        raise ValueError("Select at least 2 PDF files to merge.")
    out = safe_output_path(files[0], "_merged", ".pdf")
    in_bytes = sum(os.path.getsize(f) for f in files if os.path.exists(f))
    merged = fitz.open()
    try:
        for i, fp in enumerate(files):
            _check_cancel(cancel)
            prog(i / len(files), f"Merging {os.path.basename(fp)}…")
            with fitz.open(fp) as src:
                merged.insert_pdf(src)
        merged.save(out, deflate=True, garbage=3)
    finally:
        merged.close()
    prog(1.0, "Done")
    return JobResult(output_paths=[out], input_bytes=in_bytes, output_bytes=os.path.getsize(out),
                     message=f"Merged {len(files)} PDFs")


def _pdf_split(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    folder = os.path.dirname(path)
    stem = Path(path).stem
    mode = opts.get("mode", "range")
    outputs: list[str] = []

    with fitz.open(path) as doc:
        if mode == "each":
            for p_idx in range(len(doc)):
                _check_cancel(cancel)
                prog(p_idx / len(doc), f"Splitting page {p_idx + 1}/{len(doc)}…")
                single = fitz.open()
                single.insert_pdf(doc, from_page=p_idx, to_page=p_idx)
                out_p = os.path.join(folder, f"{stem}_page_{p_idx + 1:03d}.pdf")
                single.save(out_p, deflate=True, garbage=3)
                single.close()
                outputs.append(out_p)
        else:
            pages = parse_page_range(opts.get("pages", ""), len(doc))
            if not pages:
                raise ValueError("Enter a valid page range (e.g. 1-3, 5).")
            out_p = safe_output_path(path, "_extracted", ".pdf")
            sub = fitz.open()
            for i, p_idx in enumerate(pages):
                _check_cancel(cancel)
                prog(i / len(pages), f"Extracting page {p_idx + 1}…")
                sub.insert_pdf(doc, from_page=p_idx, to_page=p_idx)
            sub.save(out_p, deflate=True, garbage=3)
            sub.close()
            outputs.append(out_p)
    return outputs


def _pdf_rotate(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    out = safe_output_path(path, "_rotated", ".pdf")
    angle = int(opts.get("angle", "90"))
    with fitz.open(path) as doc:
        pages = parse_page_range(opts.get("pages", ""), len(doc))
        for i, p_idx in enumerate(pages):
            _check_cancel(cancel)
            prog(i / max(1, len(pages)), f"Rotating page {p_idx + 1}…")
            page = doc[p_idx]
            page.set_rotation((page.rotation + angle) % 360)
        doc.save(out, deflate=True, garbage=3)
    return [out]


def _pdf_to_text(path: str, opts: dict, cancel: threading.Event, prog) -> list[str]:
    out = safe_output_path(path, "", ".txt")
    headers = bool(opts.get("page_headers", True))
    chunks: list[str] = []
    with fitz.open(path) as doc:
        for i, page in enumerate(doc):
            _check_cancel(cancel)
            prog(i / max(1, len(doc)), f"Reading page {i + 1}/{len(doc)}…")
            text = page.get_text("text").strip()
            if headers:
                chunks.append(f"─── Page {i + 1} ───\n{text}")
            else:
                chunks.append(text)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n\n".join(chunks).strip() + "\n")
    return [out]
