"""Single source of truth for FileMorph tool definitions and metadata."""
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolOption:
    key: str
    label: str
    kind: str  # "select", "number", "text", "checkbox", "slider"
    default: Any
    choices: list[tuple[str, str]] = field(default_factory=list)  # (value, display)
    min_val: float = 0
    max_val: float = 100
    step: float = 1
    placeholder: str = ""
    suffix: str = ""
    show_if: tuple[str, list[Any]] | None = None  # (other_key, allowed_values)


@dataclass(frozen=True)
class ToolSpec:
    id: str
    category: str  # "video", "audio", "image", "pdf"
    name: str
    short_name: str
    desc: str
    icon: str
    extensions: list[str]
    filter_label: str
    multi: bool = True
    reorderable: bool = False
    requires_ffmpeg: bool = False
    action_label: str = "Convert"
    options: list[ToolOption] = field(default_factory=list)


CATEGORIES = [
    ("video", "Video"),
    ("audio", "Audio"),
    ("image", "Image"),
    ("pdf", "PDF"),
]

VIDEO_EXTS = [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts", ".3gp", ".mpg", ".mpeg"]
AUDIO_EXTS = [".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".opus", ".wma", ".aiff"]
IMAGE_EXTS = [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".gif", ".ico", ".avif", ".tga", ".ppm", ".jfif"]
PDF_EXTS = [".pdf"]

TOOLS: list[ToolSpec] = [
    # ───────────────────── VIDEO ─────────────────────
    ToolSpec(
        id="video_mp4",
        category="video",
        name="Video to MP4",
        short_name="To MP4",
        desc="Convert any video to universal H.264 + AAC MP4 playback.",
        icon="film",
        extensions=VIDEO_EXTS,
        filter_label="Video Files",
        requires_ffmpeg=True,
        action_label="Convert to MP4",
        options=[
            ToolOption("quality", "Quality", "select", "balanced", [
                ("high", "High (CRF 18)"),
                ("balanced", "Balanced (CRF 23)"),
                ("compact", "Compact (CRF 28)"),
            ]),
            ToolOption("resolution", "Resolution", "select", "original", [
                ("original", "Original"),
                ("1080", "1080p Full HD"),
                ("720", "720p HD"),
                ("480", "480p SD"),
            ]),
            ToolOption("mute", "Remove audio track", "checkbox", False),
        ],
    ),
    ToolSpec(
        id="video_compress",
        category="video",
        name="Compress Video",
        short_name="Compress",
        desc="Shrink large videos by preset or hit an exact target MB size.",
        icon="minimize",
        extensions=VIDEO_EXTS,
        filter_label="Video Files",
        requires_ffmpeg=True,
        action_label="Compress Video",
        options=[
            ToolOption("mode", "Mode", "select", "preset", [
                ("preset", "Quality Preset"),
                ("target", "Target Size (MB)"),
            ]),
            ToolOption("preset", "Level", "select", "balanced", [
                ("light", "Light (High Quality)"),
                ("balanced", "Balanced (~50% smaller)"),
                ("strong", "Strong (~75% smaller)"),
            ], show_if=("mode", ["preset"])),
            ToolOption("target_mb", "Target Size", "number", 15, min_val=1, max_val=2000, step=1, suffix="MB",
                       show_if=("mode", ["target"])),
            ToolOption("resolution", "Max Height", "select", "720", [
                ("original", "Original"),
                ("1080", "1080p"),
                ("720", "720p"),
                ("480", "480p"),
            ]),
            ToolOption("mute", "Strip audio", "checkbox", False),
        ],
    ),
    ToolSpec(
        id="video_gif",
        category="video",
        name="Video to GIF",
        short_name="To GIF",
        desc="Create crisp animated GIFs using two-pass palette optimization.",
        icon="sparkles",
        extensions=VIDEO_EXTS,
        filter_label="Video Files",
        requires_ffmpeg=True,
        action_label="Create GIF",
        options=[
            ToolOption("fps", "Frame Rate", "number", 15, min_val=1, max_val=30, step=1, suffix="fps"),
            ToolOption("width", "Width (0 = original)", "number", 480, min_val=0, max_val=1920, step=10, suffix="px"),
            ToolOption("start", "Start Time", "text", "", placeholder="00:00:00"),
            ToolOption("duration", "Duration (sec)", "number", 0, min_val=0, max_val=120, step=1, suffix="s"),
        ],
    ),
    ToolSpec(
        id="video_frames",
        category="video",
        name="Video to Frames",
        short_name="Frames",
        desc="Capture a single snapshot or extract frame sequences as images.",
        icon="layers",
        extensions=VIDEO_EXTS,
        filter_label="Video Files",
        requires_ffmpeg=True,
        action_label="Extract Frames",
        options=[
            ToolOption("mode", "Extract", "select", "interval", [
                ("single", "Single Snapshot"),
                ("interval", "Frame Sequence"),
            ]),
            ToolOption("timestamp", "At Time", "text", "00:00:01", placeholder="00:00:01",
                       show_if=("mode", ["single"])),
            ToolOption("fps", "Frames / Sec", "number", 1, min_val=0.1, max_val=30, step=0.5, suffix="fps",
                       show_if=("mode", ["interval"])),
            ToolOption("max_frames", "Max Frames", "number", 20, min_val=1, max_val=500, step=1,
                       show_if=("mode", ["interval"])),
            ToolOption("format", "Format", "select", "png", [
                ("png", "PNG"),
                ("jpg", "JPG"),
                ("webp", "WebP"),
            ]),
        ],
    ),
    ToolSpec(
        id="video_trim",
        category="video",
        name="Trim & Mute Video",
        short_name="Trim / Mute",
        desc="Cut video clips by timestamp and optionally mute the audio track.",
        icon="scissors",
        extensions=VIDEO_EXTS,
        filter_label="Video Files",
        requires_ffmpeg=True,
        action_label="Export Clip",
        options=[
            ToolOption("start", "Start Time", "text", "00:00:00", placeholder="HH:MM:SS"),
            ToolOption("end", "End Time (optional)", "text", "", placeholder="End of video"),
            ToolOption("fast_copy", "Lossless fast cut", "checkbox", True),
            ToolOption("mute", "Mute audio", "checkbox", False),
        ],
    ),

    # ───────────────────── AUDIO ─────────────────────
    ToolSpec(
        id="audio_wav",
        category="audio",
        name="Extract Audio (WAV)",
        short_name="To WAV",
        desc="Extract uncompressed 16-bit PCM WAV audio from video or audio.",
        icon="waveform",
        extensions=VIDEO_EXTS + AUDIO_EXTS,
        filter_label="Media Files",
        requires_ffmpeg=True,
        action_label="Extract WAV",
        options=[
            ToolOption("sample_rate", "Sample Rate", "select", "44100", [
                ("44100", "44.1 kHz (CD)"),
                ("48000", "48 kHz (Studio)"),
            ]),
            ToolOption("channels", "Channels", "select", "2", [
                ("2", "Stereo"),
                ("1", "Mono"),
            ]),
        ],
    ),
    ToolSpec(
        id="audio_mp3",
        category="audio",
        name="Convert to MP3",
        short_name="To MP3",
        desc="Extract or transcode video and audio files into crisp MP3.",
        icon="music",
        extensions=VIDEO_EXTS + AUDIO_EXTS,
        filter_label="Media Files",
        requires_ffmpeg=True,
        action_label="Convert to MP3",
        options=[
            ToolOption("bitrate", "Bitrate", "select", "192k", [
                ("128k", "128 kbps (Compact)"),
                ("192k", "192 kbps (Balanced)"),
                ("320k", "320 kbps (High)"),
            ]),
            ToolOption("channels", "Channels", "select", "2", [
                ("2", "Stereo"),
                ("1", "Mono"),
            ]),
        ],
    ),
    ToolSpec(
        id="audio_convert",
        category="audio",
        name="Audio Converter & Trim",
        short_name="Convert / Trim",
        desc="Convert between MP3, WAV, M4A, FLAC, and OGG with optional trim.",
        icon="sliders",
        extensions=AUDIO_EXTS + VIDEO_EXTS,
        filter_label="Audio & Video",
        requires_ffmpeg=True,
        action_label="Convert Audio",
        options=[
            ToolOption("format", "Output Format", "select", "m4a", [
                ("m4a", "M4A (AAC)"),
                ("mp3", "MP3"),
                ("wav", "WAV (Lossless)"),
                ("flac", "FLAC (Lossless)"),
                ("ogg", "OGG (Vorbis)"),
            ]),
            ToolOption("bitrate", "Bitrate", "select", "192k", [
                ("128k", "128 kbps"),
                ("192k", "192 kbps"),
                ("256k", "256 kbps"),
                ("320k", "320 kbps"),
            ], show_if=("format", ["m4a", "mp3", "ogg"])),
            ToolOption("start", "Start Time", "text", "", placeholder="Optional (00:00)"),
            ToolOption("end", "End Time", "text", "", placeholder="Optional (00:30)"),
        ],
    ),

    # ───────────────────── IMAGE ─────────────────────
    ToolSpec(
        id="image_compress",
        category="image",
        name="Compress Image",
        short_name="Compress",
        desc="Compress any image format to hit a target KB range or quality level.",
        icon="minimize",
        extensions=IMAGE_EXTS,
        filter_label="Image Files",
        action_label="Compress Image",
        options=[
            ToolOption("mode", "Mode", "select", "range", [
                ("range", "Target KB Range"),
                ("quality", "Quality Slider"),
            ]),
            ToolOption("min_kb", "Min Size", "number", 50, min_val=1, max_val=50000, step=10, suffix="KB",
                       show_if=("mode", ["range"])),
            ToolOption("max_kb", "Max Size", "number", 150, min_val=5, max_val=50000, step=10, suffix="KB",
                       show_if=("mode", ["range"])),
            ToolOption("quality", "Quality", "slider", 75, min_val=10, max_val=98, step=1, suffix="%",
                       show_if=("mode", ["quality"])),
            ToolOption("format", "Output Format", "select", "original", [
                ("original", "Original Format"),
                ("jpg", "JPG"),
                ("png", "PNG"),
                ("webp", "WebP"),
            ]),
            ToolOption("strip_meta", "Strip metadata (EXIF)", "checkbox", True),
        ],
    ),
    ToolSpec(
        id="image_convert",
        category="image",
        name="Image Converter",
        short_name="Convert",
        desc="Batch convert images across JPG, PNG, WebP, BMP, TIFF, GIF & AVIF.",
        icon="repeat",
        extensions=IMAGE_EXTS,
        filter_label="Image Files",
        action_label="Convert Images",
        options=[
            ToolOption("format", "Output Format", "select", "webp", [
                ("jpg", "JPG"),
                ("png", "PNG"),
                ("webp", "WebP"),
                ("bmp", "BMP"),
                ("tiff", "TIFF"),
                ("gif", "GIF"),
                ("avif", "AVIF"),
            ]),
            ToolOption("quality", "Quality", "slider", 88, min_val=10, max_val=100, step=1, suffix="%",
                       show_if=("format", ["jpg", "webp", "avif"])),
        ],
    ),
    ToolSpec(
        id="image_resize",
        category="image",
        name="Resize & Rotate Image",
        short_name="Resize",
        desc="Resize by exact pixels, percent, or presets with rotate & flip.",
        icon="maximize",
        extensions=IMAGE_EXTS,
        filter_label="Image Files",
        action_label="Resize Image",
        options=[
            ToolOption("mode", "Resize By", "select", "percent", [
                ("percent", "Percentage"),
                ("dimensions", "Exact Pixels"),
                ("preset", "Smart Preset"),
            ]),
            ToolOption("percent", "Scale", "slider", 50, min_val=5, max_val=200, step=5, suffix="%",
                       show_if=("mode", ["percent"])),
            ToolOption("width", "Width", "number", 1280, min_val=16, max_val=8192, step=10, suffix="px",
                       show_if=("mode", ["dimensions"])),
            ToolOption("height", "Height", "number", 720, min_val=16, max_val=8192, step=10, suffix="px",
                       show_if=("mode", ["dimensions"])),
            ToolOption("keep_aspect", "Keep aspect ratio", "checkbox", True,
                       show_if=("mode", ["dimensions"])),
            ToolOption("preset", "Preset", "select", "1920x1080", [
                ("1920x1080", "Full HD (1920×1080)"),
                ("1280x720", "HD / Thumbnail (1280×720)"),
                ("1080x1080", "Square Post (1080×1080)"),
                ("1080x1920", "Vertical Story (1080×1920)"),
                ("512x512", "Avatar / Icon (512×512)"),
            ], show_if=("mode", ["preset"])),
            ToolOption("rotate", "Rotate", "select", "0", [
                ("0", "None"),
                ("90", "90° CW"),
                ("180", "180°"),
                ("270", "90° CCW"),
            ]),
            ToolOption("flip_h", "Flip horizontal", "checkbox", False),
        ],
    ),
    ToolSpec(
        id="image_to_pdf",
        category="image",
        name="Images to PDF",
        short_name="To PDF",
        desc="Combine one or more images into a clean, single PDF document.",
        icon="file-plus",
        extensions=IMAGE_EXTS,
        filter_label="Image Files",
        reorderable=True,
        action_label="Create PDF",
        options=[
            ToolOption("page_size", "Page Size", "select", "a4", [
                ("fit", "Auto Fit Image"),
                ("a4", "A4"),
                ("letter", "US Letter"),
            ]),
            ToolOption("orientation", "Orientation", "select", "auto", [
                ("auto", "Auto"),
                ("portrait", "Portrait"),
                ("landscape", "Landscape"),
            ], show_if=("page_size", ["a4", "letter"])),
            ToolOption("margin", "Margin", "select", "18", [
                ("0", "None"),
                ("18", "Small"),
                ("36", "Normal"),
            ], show_if=("page_size", ["a4", "letter"])),
        ],
    ),
    ToolSpec(
        id="image_to_ico",
        category="image",
        name="Image to ICO",
        short_name="To ICO",
        desc="Create a multi-size Windows icon / favicon (16–256px) from any image.",
        icon="grid",
        extensions=IMAGE_EXTS,
        filter_label="Image Files",
        action_label="Generate ICO",
        options=[
            ToolOption("fit_mode", "Framing", "select", "pad", [
                ("pad", "Keep Full Image (Pad)"),
                ("crop", "Center Square Crop"),
            ]),
            ToolOption("max_size", "Max Size", "select", "256", [
                ("256", "256px (Full Windows)"),
                ("128", "128px (App Icon)"),
                ("64", "64px (Favicon Pack)"),
            ]),
        ],
    ),

    # ───────────────────── PDF ─────────────────────
    ToolSpec(
        id="pdf_compress",
        category="pdf",
        name="Compress PDF",
        short_name="Compress",
        desc="Shrink PDFs to meet your target size using Ghostscript or PyMuPDF.",
        icon="minimize",
        extensions=PDF_EXTS,
        filter_label="PDF Documents",
        action_label="Compress PDF",
        options=[
            ToolOption("target_size", "Target Max Size", "text", "2MB", placeholder="e.g. 2MB, 500KB"),
            ToolOption("engine", "Engine", "select", "auto", [
                ("auto", "Auto (Best Available)"),
                ("pymupdf", "Built-in (Fast)"),
                ("ghostscript", "Ghostscript (Deep)"),
            ]),
        ],
    ),
    ToolSpec(
        id="pdf_to_image",
        category="pdf",
        name="PDF to Images",
        short_name="To Images",
        desc="Render PDF pages to sharp images at your chosen DPI and format.",
        icon="image",
        extensions=PDF_EXTS,
        filter_label="PDF Documents",
        action_label="Export Images",
        options=[
            ToolOption("format", "Format", "select", "jpg", [
                ("jpg", "JPG"),
                ("png", "PNG"),
                ("webp", "WebP"),
                ("tiff", "TIFF"),
                ("bmp", "BMP"),
                ("svg", "SVG (Vector)"),
                ("ppm", "PPM"),
            ]),
            ToolOption("dpi", "Resolution", "select", "200", [
                ("100", "100 DPI (Web)"),
                ("150", "150 DPI (Standard)"),
                ("200", "200 DPI (Sharp)"),
                ("300", "300 DPI (Print)"),
            ]),
            ToolOption("pages", "Page Range", "text", "", placeholder="All (e.g. 1-3, 5)"),
        ],
    ),
    ToolSpec(
        id="pdf_merge",
        category="pdf",
        name="Merge PDFs",
        short_name="Merge",
        desc="Combine multiple PDFs into one document in your chosen order.",
        icon="merge",
        extensions=PDF_EXTS,
        filter_label="PDF Documents",
        reorderable=True,
        action_label="Merge PDFs",
        options=[],
    ),
    ToolSpec(
        id="pdf_split",
        category="pdf",
        name="Split / Extract PDF",
        short_name="Split",
        desc="Split every page into its own PDF or extract a custom page range.",
        icon="scissors",
        extensions=PDF_EXTS,
        filter_label="PDF Documents",
        action_label="Split PDF",
        options=[
            ToolOption("mode", "Mode", "select", "range", [
                ("range", "Extract Range to 1 PDF"),
                ("each", "Split Every Page"),
            ]),
            ToolOption("pages", "Pages", "text", "1-3", placeholder="e.g. 1-3, 5, 8",
                       show_if=("mode", ["range"])),
        ],
    ),
    ToolSpec(
        id="pdf_rotate",
        category="pdf",
        name="Rotate PDF",
        short_name="Rotate",
        desc="Rotate all or selected pages permanently by 90°, 180°, or 270°.",
        icon="rotate",
        extensions=PDF_EXTS,
        filter_label="PDF Documents",
        action_label="Rotate PDF",
        options=[
            ToolOption("angle", "Rotation", "select", "90", [
                ("90", "90° Clockwise"),
                ("180", "180° Flip"),
                ("270", "90° Counter-Clockwise"),
            ]),
            ToolOption("pages", "Pages (optional)", "text", "", placeholder="All pages (e.g. 1, 3-5)"),
        ],
    ),
    ToolSpec(
        id="pdf_to_text",
        category="pdf",
        name="PDF to Text",
        short_name="To Text",
        desc="Extract clean UTF-8 text from PDF documents into a .txt file.",
        icon="file-text",
        extensions=PDF_EXTS,
        filter_label="PDF Documents",
        action_label="Extract Text",
        options=[
            ToolOption("page_headers", "Include page separators", "checkbox", True),
        ],
    ),
]

TOOL_MAP: dict[str, ToolSpec] = {t.id: t for t in TOOLS}
