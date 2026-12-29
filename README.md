<p align="center">
  <img src="Assets/banner.png" alt="FileMorph" width="100%" />
</p>

<h1 align="center">FileMorph</h1>

<p align="center">
  A minimal, local-first media and document toolkit for converting, compressing, and editing <strong>Video</strong>, <strong>Audio</strong>, <strong>Images</strong>, and <strong>PDFs</strong> across Windows and Android.
</p>

<p align="center">
  <a href="https://github.com/nithingoud78/FFmpegTools/releases/latest/download/FileMorph.exe">
    <img src="https://img.shields.io/badge/Windows-FileMorph.exe-7C3AED?style=for-the-badge&logo=windows&logoColor=white" alt="Download FileMorph for Windows" />
  </a>
  &nbsp;&nbsp;
  <a href="https://github.com/nithingoud78/FFmpegTools/releases/latest/download/FileMorph.apk">
    <img src="https://img.shields.io/badge/Android-FileMorph.apk-9333EA?style=for-the-badge&logo=android&logoColor=white" alt="Download FileMorph for Android" />
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-3.0.0-A855F7?style=flat-square" alt="Version 3.0.0" />
  <img src="https://img.shields.io/badge/tools-19%20utilities-6D28D9?style=flat-square" alt="19 utilities" />
  <img src="https://img.shields.io/badge/privacy-100%25%20offline-10B981?style=flat-square" alt="100% Offline" />
  <img src="https://img.shields.io/badge/Android-5.0%2B%20(API%2021--34)-3F3F46?style=flat-square" alt="Android 5.0+" />
  <img src="https://img.shields.io/badge/license-MIT-3F3F46?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <a href="#overview">Overview</a> &nbsp;&middot;&nbsp;
  <a href="#tools">Tools</a> &nbsp;&middot;&nbsp;
  <a href="#getting-started">Getting Started</a> &nbsp;&middot;&nbsp;
  <a href="#requirements">Requirements</a> &nbsp;&middot;&nbsp;
  <a href="#project-structure">Structure</a> &nbsp;&middot;&nbsp;
  <a href="#building-from-source">Build</a>
</p>

---

## Overview

FileMorph replaces fragmented command-line workflows with a single, clean, distraction-free application. Designed with a pure-black OLED Dark Theme and a crisp Light Theme, it focuses strictly on the controls you need — drag and drop files, pick your options, track progress inline, and get instant toast notifications with before/after size savings.

Every operation executes locally on your device. No files are uploaded, no telemetry is collected, and no internet connection is required.

| Edition | Deliverable | Platform | Highlights |
| :--- | :--- | :--- | :--- |
| **Desktop** | [`FileMorph.exe`](FileMorph.exe) | Windows 10 / 11 (64-bit) | PySide6 native UI, drag-and-drop batch queue, thumbnail previews, real-time progress &amp; cancel, same-folder output saving |
| **Android** | [`FileMorph.apk`](FileMorph.apk) | Android 5.0 – 14+ (API 21–34) | Native Java bridge (`com.filemorph.app`), ~0.9 MB APK, hardware `MediaCodec` video encoding, offline bundled JS engines, saves to `Downloads/FileMorph` |
| **Batch Scripts** | [`BatchScripts/`](BatchScripts/) | Windows | Lightweight drag-and-drop `.bat` scripts for instant zero-UI conversions |

---

## Key Capabilities

- **Focused, Minimal Interface** — Pure black (`#000000`) OLED dark mode and neutral light mode with violet–purple accents, custom vector icons, and smooth transitions.
- **No Log Clutter** — Clean animated progress bars with cancellation and floating toast notifications reporting exact size reductions and one-click file access (`Show file` / `Share`).
- **Batch Processing &amp; Ordering** — Queue multiple files at once, view dimensions/page counts/durations, and reorder inputs for merging PDFs or combining images.
- **Smart Output Placement** — Desktop outputs are always written next to the original source file without overwriting inputs. Android outputs save atomically to `Downloads/FileMorph`.
- **Universal Image Compression** — Supports JPG, JPEG, PNG, WebP, BMP, TIFF, GIF, ICO, AVIF, TGA, and PPM with exact **Min–Max KB** targeting (adaptive `√(target/size)` scaling, binary-search quality, and palette quantization), quality slider mode, and optional EXIF stripping.
- **Dual-Engine PDF Compression** — Desktop automatically runs Ghostscript (explicit bicubic downsampling + distiller `QFactor` profiles) and falls back to the built-in PyMuPDF engine when needed, guaranteeing the output is never larger than the source PDF.
- **Honest Validation &amp; Feedback** — Explicit checks for page ranges, timestamps, and min/max sizes, with warning toasts if a strict size target is physically unreachable and a hint to try JPG or WebP.

---

## Tools

### Video

| Tool | Description | Desktop | Android |
| :--- | :--- | :---: | :---: |
| **Video to MP4** | Convert MKV, AVI, MOV, WMV, FLV, WebM, and more to universal H.264 + AAC MP4 with quality presets and resolution cap. | FFmpeg | `MediaCodec` / remux |
| **Compress Video** | Shrink videos using quality presets or a target MB size (desktop) / hardware H.264 bitrate encoding (Android). | FFmpeg | `MediaCodec` |
| **Video to GIF** | Produce crisp animated GIFs with palette optimization, custom FPS, width, start time, and duration. | FFmpeg (2-pass) | `gifenc` |
| **Video to Frames** | Capture a single snapshot at a timestamp or export a sequence of frames (PNG, JPG, WebP). | FFmpeg | Canvas + ZIP |
| **Trim &amp; Mute Video** | Cut clips by start/end timestamp with validation and optionally remove the audio track using lossless stream copy. | FFmpeg | `MediaMuxer` (PTS-aligned) |

### Audio

| Tool | Description | Desktop | Android |
| :--- | :--- | :---: | :---: |
| **Extract Audio (WAV)** | Export uncompressed 16-bit PCM WAV at `44.1 kHz` or `48 kHz` (stereo or mono). | FFmpeg | Web Audio |
| **Convert to MP3** | Extract or transcode video and audio files to MP3 (`128` / `192` / `320 kbps`). | FFmpeg | `lamejs` |
| **Audio Converter &amp; Trim** | Convert across MP3, WAV, M4A, FLAC, and OGG (desktop) or MP3 / WAV (Android) with optional start/end trim. | FFmpeg | Web Audio / `lamejs` |

### Image

| Tool | Description | Desktop | Android |
| :--- | :--- | :---: | :---: |
| **Compress Image** | Target an exact KB range (`Min–Max KB`) with adaptive scaling or use a quality slider across all major formats, with optional metadata stripping and closest-fit alerts. | Pillow | Canvas + `UPNG.js` |
| **Image Converter** | Batch convert between JPG, PNG, WebP, BMP, TIFF, GIF, and AVIF (desktop) or JPG, PNG, WebP, and BMP (Android). | Pillow | Canvas / BMP |
| **Resize &amp; Rotate** | Resize by percentage, exact pixels, or presets (`1080p`, `720p`, `Square`, `Story`, `Avatar`) with rotate &amp; flip. | Pillow | Canvas |
| **Images to PDF** | Combine one or more images into a single PDF (`Auto Fit`, `A4`, `US Letter`, margins, reorderable). | PyMuPDF | `pdf-lib` |
| **Image to ICO** | Pack crisp multi-resolution Windows `.ico` / favicon files (`16`–`256px`). | Pillow | ICO packer |

### PDF

| Tool | Description | Desktop | Android |
| :--- | :--- | :---: | :---: |
| **Compress PDF** | Reduce PDF size toward a target max (`MB`/`KB`) with automatic Ghostscript + PyMuPDF fallback and original-size protection. | Ghostscript / PyMuPDF | `pdf.js` + `pdf-lib` |
| **PDF to Images** | Render pages at `100`–`300 DPI` to JPG, PNG, WebP, TIFF, BMP, SVG, or PPM with optional page ranges. | PyMuPDF | `pdf.js` + ZIP |
| **Merge PDFs** | Combine multiple PDFs into one document in your chosen order. | PyMuPDF | `pdf-lib` |
| **Split / Extract PDF** | Split every page into separate PDFs or extract a custom range (e.g., `1-3, 5, 8`). | PyMuPDF | `pdf-lib` |
| **Rotate PDF** | Permanently rotate all or selected pages by `90°`, `180°`, or `270°`. | PyMuPDF | `pdf-lib` |
| **PDF to Text** | Extract clean UTF-8 text into a `.txt` file with optional page separators. | PyMuPDF | `pdf.js` |

---

## Getting Started

### Windows Desktop (`FileMorph.exe`)

1. Download or launch [`FileMorph.exe`](FileMorph.exe) (standalone 64-bit executable — no Python installation required).
2. Select a tool from the left sidebar under **Video**, **Audio**, **Image**, or **PDF**.
3. Drag and drop one or more files onto the drop zone, or click to browse.
4. Configure options and click the primary action button.
5. Converted files save automatically in the source directory. Click **Show file** on the toast notification to open File Explorer at the output.

**Keyboard Shortcuts**

| Shortcut | Action |
| :--- | :--- |
| `Ctrl + O` | Browse and add files |
| `Ctrl + Enter` | Start conversion |
| `Ctrl + T` | Toggle Dark / Light theme |
| `Esc` | Cancel active job or dismiss toast |

### Android (`FileMorph.apk`)

1. Download [`FileMorph.apk`](FileMorph.apk) onto any Android 5.0+ device.
2. Open the APK to install (enable *Install unknown apps* if prompted).
3. Choose a category from the bottom bar (`Video`, `Audio`, `Image`, `PDF`), pick a tool pill, select your file(s), and run.
4. Output files are saved to `Downloads/FileMorph` with a **Share** button inside the completion toast.

### Legacy Batch Scripts (`BatchScripts/`)

Drag and drop any supported file directly onto the corresponding `.bat` script in Windows Explorer:

`VideoToMP4.bat` &middot; `VideoToGif.bat` &middot; `VideoToWav.bat` &middot; `ImageCompressor.bat` &middot; `PDFCompressor.bat` &middot; `PDFToImage.bat`

---

## Requirements

- **Desktop — Image &amp; PDF tools:** Zero external dependencies (Pillow and PyMuPDF are bundled).
- **Desktop — Video &amp; Audio tools:** Requires [FFmpeg](https://ffmpeg.org/download.html) available on your system `PATH` (or alongside `FileMorph.exe`).
- **Desktop — Deep PDF Compression (optional):** Automatically detects [Ghostscript](https://ghostscript.com/releases/gsdnld.html) (`gswin64c.exe`) in `PATH` or `C:\Program Files\gs\`; falls back to the built-in compressor otherwise.
- **Android:** Self-contained (`com.filemorph.app`, API `21–34`). No external apps, plugins, or network access required.

---

## Project Structure

```text
FileMorph/
├── FileMorph.exe               # Standalone Windows desktop application
├── FileMorph.apk               # Signed Android application package
│
├── Assets/
│   ├── banner.png              # Repository header banner
│   ├── logo.svg / logo.png     # Vector source & 1024x1024 app icon
│   ├── logo_mark.svg / .png    # Transparent brand mark
│   └── logo.ico                # Multi-resolution Windows icon
│
├── Desktop/
│   ├── filemorph.py            # Desktop entry point
│   ├── core/                   # Conversion engines, metadata & binary discovery
│   ├── ui/                     # PySide6 interface, themes, SVG icons & widgets
│   ├── build_desktop.py        # PyInstaller build script
│   └── requirements.txt        # Python package dependencies
│
├── Mobile/
│   ├── android/                # Native Java bridge, VideoProcessor & APK builder
│   └── web/                    # Responsive UI & bundled offline JS engines
│
├── BatchScripts/               # Original drag-and-drop Windows batch scripts
│   ├── ImageCompressor.bat
│   ├── PDFCompressor.bat
│   ├── PDFToImage.bat
│   ├── VideoToGif.bat
│   ├── VideoToMP4.bat
│   └── VideoToWav.bat
│
├── LICENSE
└── README.md
```

---

## Building from Source

### Desktop (Windows)

```bash
pip install -r Desktop/requirements.txt
python Desktop/filemorph.py        # Run from source
python Desktop/build_desktop.py    # Build root FileMorph.exe
```

### Android APK

Requires JDK 17 and Android SDK Platform 34 + Build-Tools 34 (`ANDROID_HOME`):

```bash
python Mobile/android/build_apk.py # Compiles, aligns, signs & outputs FileMorph.apk
```

---

## Privacy &amp; Reliability

- **Offline by design** — The Android APK requests zero network (`INTERNET`) permissions.
- **Scoped storage compliant** — Uses `MediaStore.Downloads` on Android 10+ and only requests legacy storage permission on Android 6–9.
- **Cryptographically signed** — `FileMorph.apk` is aligned with `zipalign` and verified with APK Signature Schemes **v1**, **v2**, and **v3**.
- **Codec-safe &amp; non-destructive** — Android MP4 remuxing validates H.264/HEVC/MPEG-4 and AAC tracks and aligns presentation timestamps cleanly; Desktop outputs never overwrite source files.
- **End-to-end verified** — Automated functional audits verify all 19 tools on Desktop (`54/54` cases) and Mobile client-side engines (`17/17` cases, zero JS errors).

---

## Author

**K Nithin Kumar Goud** — B.E., Electronics and Communication Engineering (ECE)

Released under the [MIT License](LICENSE).
