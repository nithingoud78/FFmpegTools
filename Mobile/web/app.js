/* FileMorph Mobile — 100% real offline conversions for Video, Audio, Image & PDF */
(() => {
  'use strict';

  // Configure PDF.js worker safely for file:/// / local asset origins
  if (window.pdfjsLib) {
    pdfjsLib.GlobalWorkerOptions.workerSrc = 'vendor/pdf.worker.min.js';
  }

  const hasBridge = () => typeof window.FileMorphBridge !== 'undefined' && window.FileMorphBridge !== null;

  // ── Crisp Lucide-style inline SVG icons ──
  const ICONS = {
    film: '<rect x="2" y="2" width="20" height="20" rx="2.5"/><path d="M7 2v20M17 2v20M2 12h20M2 7h5M2 17h5M17 17h5M17 7h5"/>',
    minimize: '<path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/>',
    maximize: '<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>',
    sparkles: '<path d="M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3z"/><path d="M19 3v4M21 5h-4"/>',
    layers: '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5M2 12l10 5 10-5"/>',
    scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4L8.12 15.88M14.47 14.48L20 20M8.12 8.12L12 12"/>',
    waveform: '<path d="M2 12h2M6 8v8M10 4v16M14 7v10M18 9v6M22 12h-2"/>',
    music: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
    repeat: '<path d="M17 2l4 4-4 4"/><path d="M3 11v-1a4 4 0 014-4h14M7 22l-4-4 4-4"/><path d="M21 13v1a4 4 0 01-4 4H3"/>',
    image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    'file-plus': '<path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><path d="M14 2v6h6M12 18v-6M9 15h6"/>',
    'file-text': '<path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
    merge: '<path d="M8 6l4-4 4 4M12 2v10.3a4 4 0 01-1.17 2.83L4 22M20 22l-5-5"/>',
    rotate: '<path d="M21 12a9 9 0 11-2.64-6.36L21 8"/><path d="M21 3v5h-5"/>',
    upload: '<path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><path d="M17 8l-5-5-5 5M12 3v12"/>',
    check: '<path d="M20 6L9 17l-5-5"/>',
    x: '<path d="M18 6L6 18M6 6l12 12"/>',
    alert: '<circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
    moon: '<path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"/>',
    up: '<path d="M18 15l-6-6-6 6"/>',
    down: '<path d="M6 9l6 6 6-6"/>',
  };

  function icon(name, stroke = 1.9) {
    return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${stroke}" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ICONS['file-text']}</svg>`;
  }

  // ── Categories & 19 Tools ──
  const CATEGORIES = [
    { id: 'video', label: 'Video', icon: 'film' },
    { id: 'audio', label: 'Audio', icon: 'music' },
    { id: 'image', label: 'Image', icon: 'image' },
    { id: 'pdf', label: 'PDF', icon: 'file-text' },
  ];

  const TOOLS = [
    // VIDEO
    {
      id: 'video_mp4', category: 'video', short: 'To MP4', name: 'Video to MP4',
      desc: 'Convert or remux videos into universal H.264 + AAC MP4.',
      icon: 'film', accept: 'video/*', multi: false, action: 'Convert to MP4',
      sub: 'MP4, MOV, MKV, WebM, 3GP',
      options: [
        { key: 'quality', label: 'Quality', type: 'select', def: 'balanced', choices: [['high', 'High'], ['balanced', 'Balanced'], ['compact', 'Compact']] },
        { key: 'resolution', label: 'Max Height', type: 'select', def: 'original', choices: [['original', 'Original'], ['1080', '1080p'], ['720', '720p'], ['480', '480p']] },
        { key: 'mute', label: 'Remove audio track', type: 'toggle', def: false, full: true },
      ],
    },
    {
      id: 'video_compress', category: 'video', short: 'Compress', name: 'Compress Video',
      desc: 'Reduce video file size using hardware H.264 encoding.',
      icon: 'minimize', accept: 'video/*', multi: false, action: 'Compress Video',
      sub: 'MP4, MOV, WebM, MKV',
      options: [
        { key: 'preset', label: 'Level', type: 'select', def: 'balanced', choices: [['light', 'Light (High Quality)'], ['balanced', 'Balanced (~50%)'], ['strong', 'Strong (~75%)']] },
        { key: 'resolution', label: 'Max Height', type: 'select', def: '720', choices: [['original', 'Original'], ['1080', '1080p'], ['720', '720p'], ['480', '480p']] },
        { key: 'mute', label: 'Strip audio track', type: 'toggle', def: false, full: true },
      ],
    },
    {
      id: 'video_gif', category: 'video', short: 'To GIF', name: 'Video to GIF',
      desc: 'Encode crisp animated GIFs locally right on your phone.',
      icon: 'sparkles', accept: 'video/*', multi: false, action: 'Create GIF',
      sub: 'MP4, WebM, MOV clips',
      options: [
        { key: 'fps', label: 'FPS', type: 'number', def: 10, min: 2, max: 24, step: 1 },
        { key: 'width', label: 'Width (px)', type: 'number', def: 360, min: 120, max: 960, step: 20 },
        { key: 'start', label: 'Start (sec)', type: 'number', def: 0, min: 0, max: 600, step: 1 },
        { key: 'duration', label: 'Duration (sec)', type: 'number', def: 4, min: 1, max: 30, step: 1 },
      ],
    },
    {
      id: 'video_frames', category: 'video', short: 'Frames', name: 'Video to Frames',
      desc: 'Extract a crisp snapshot or frame sequence from any video.',
      icon: 'layers', accept: 'video/*', multi: false, action: 'Extract Frames',
      sub: 'MP4, WebM, MOV',
      options: [
        { key: 'mode', label: 'Extract', type: 'select', def: 'single', choices: [['single', 'Single Snapshot'], ['sequence', 'Frame Sequence']] },
        { key: 'format', label: 'Format', type: 'select', def: 'jpg', choices: [['jpg', 'JPG'], ['png', 'PNG'], ['webp', 'WebP']] },
        { key: 'timestamp', label: 'At Second', type: 'number', def: 1, min: 0, max: 3600, step: 0.5, showIf: ['mode', ['single']] },
        { key: 'count', label: 'Frames', type: 'number', def: 6, min: 2, max: 30, step: 1, showIf: ['mode', ['sequence']] },
      ],
    },
    {
      id: 'video_trim', category: 'video', short: 'Trim / Mute', name: 'Trim & Mute Video',
      desc: 'Fast lossless trim and optional audio removal.',
      icon: 'scissors', accept: 'video/*', multi: false, action: 'Export Clip',
      sub: 'MP4, MOV, 3GP',
      options: [
        { key: 'start', label: 'Start (sec)', type: 'number', def: 0, min: 0, max: 36000, step: 1 },
        { key: 'end', label: 'End (0 = full)', type: 'number', def: 0, min: 0, max: 36000, step: 1 },
        { key: 'mute', label: 'Mute audio', type: 'toggle', def: false, full: true },
      ],
    },

    // AUDIO
    {
      id: 'audio_wav', category: 'audio', short: 'To WAV', name: 'Extract Audio (WAV)',
      desc: 'Decode video or audio into uncompressed 16-bit PCM WAV.',
      icon: 'waveform', accept: 'video/*,audio/*', multi: false, action: 'Extract WAV',
      sub: 'MP4, WebM, MP3, M4A, AAC, OGG, WAV',
      options: [
        { key: 'sample_rate', label: 'Sample Rate', type: 'select', def: '44100', choices: [['44100', '44.1 kHz'], ['48000', '48 kHz']] },
        { key: 'channels', label: 'Channels', type: 'select', def: '2', choices: [['2', 'Stereo'], ['1', 'Mono']] },
      ],
    },
    {
      id: 'audio_mp3', category: 'audio', short: 'To MP3', name: 'Convert to MP3',
      desc: 'Convert video or audio files to compact MP3 locally.',
      icon: 'music', accept: 'video/*,audio/*', multi: false, action: 'Convert to MP3',
      sub: 'MP4, WAV, M4A, OGG, FLAC, AAC',
      options: [
        { key: 'bitrate', label: 'Bitrate', type: 'select', def: '192', choices: [['128', '128 kbps'], ['192', '192 kbps'], ['320', '320 kbps']] },
        { key: 'channels', label: 'Channels', type: 'select', def: '2', choices: [['2', 'Stereo'], ['1', 'Mono']] },
      ],
    },
    {
      id: 'audio_trim', category: 'audio', short: 'Trim', name: 'Trim & Convert Audio',
      desc: 'Cut audio clips cleanly and export as MP3 or WAV.',
      icon: 'sliders', accept: 'audio/*,video/*', multi: false, action: 'Export Audio',
      sub: 'MP3, WAV, M4A, OGG, MP4',
      options: [
        { key: 'format', label: 'Format', type: 'select', def: 'mp3', choices: [['mp3', 'MP3'], ['wav', 'WAV']] },
        { key: 'bitrate', label: 'Bitrate', type: 'select', def: '192', choices: [['128', '128 kbps'], ['192', '192 kbps'], ['320', '320 kbps']], showIf: ['format', ['mp3']] },
        { key: 'start', label: 'Start (sec)', type: 'number', def: 0, min: 0, max: 36000, step: 0.5 },
        { key: 'end', label: 'End (0 = full)', type: 'number', def: 0, min: 0, max: 36000, step: 0.5 },
      ],
    },

    // IMAGE
    {
      id: 'image_compress', category: 'image', short: 'Compress', name: 'Compress Image',
      desc: 'Compress any image format into your target KB range or quality.',
      icon: 'minimize', accept: 'image/*', multi: true, action: 'Compress Image',
      sub: 'JPG, PNG, WebP, BMP, GIF, TIFF, AVIF',
      options: [
        { key: 'mode', label: 'Mode', type: 'select', def: 'range', choices: [['range', 'Target KB Range'], ['quality', 'Quality Slider']] },
        { key: 'format', label: 'Format', type: 'select', def: 'auto', choices: [['auto', 'Original'], ['jpg', 'JPG'], ['png', 'PNG'], ['webp', 'WebP']] },
        { key: 'min_kb', label: 'Min KB', type: 'number', def: 50, min: 1, max: 20000, step: 5, showIf: ['mode', ['range']] },
        { key: 'max_kb', label: 'Max KB', type: 'number', def: 150, min: 5, max: 20000, step: 5, showIf: ['mode', ['range']] },
        { key: 'quality', label: 'Quality', type: 'slider', def: 75, min: 10, max: 98, step: 1, suffix: '%', full: true, showIf: ['mode', ['quality']] },
      ],
    },
    {
      id: 'image_convert', category: 'image', short: 'Convert', name: 'Image Converter',
      desc: 'Convert single or batch images between JPG, PNG, WebP & BMP.',
      icon: 'repeat', accept: 'image/*', multi: true, action: 'Convert Images',
      sub: 'All standard image formats',
      options: [
        { key: 'format', label: 'Output Format', type: 'select', def: 'webp', choices: [['jpg', 'JPG'], ['png', 'PNG'], ['webp', 'WebP'], ['bmp', 'BMP']] },
        { key: 'quality', label: 'Quality', type: 'slider', def: 88, min: 15, max: 100, step: 1, suffix: '%', showIf: ['format', ['jpg', 'webp']] },
      ],
    },
    {
      id: 'image_resize', category: 'image', short: 'Resize', name: 'Resize & Rotate',
      desc: 'Resize by %, pixels, or smart presets plus rotate & flip.',
      icon: 'maximize', accept: 'image/*', multi: true, action: 'Resize Images',
      sub: 'JPG, PNG, WebP, GIF, BMP',
      options: [
        { key: 'mode', label: 'Resize By', type: 'select', def: 'percent', choices: [['percent', 'Percentage'], ['dimensions', 'Exact Pixels'], ['preset', 'Smart Preset']] },
        { key: 'rotate', label: 'Rotate', type: 'select', def: '0', choices: [['0', 'None'], ['90', '90° CW'], ['180', '180°'], ['270', '90° CCW']] },
        { key: 'percent', label: 'Scale', type: 'slider', def: 50, min: 10, max: 200, step: 5, suffix: '%', full: true, showIf: ['mode', ['percent']] },
        { key: 'width', label: 'Width (px)', type: 'number', def: 1080, min: 16, max: 6000, step: 10, showIf: ['mode', ['dimensions']] },
        { key: 'height', label: 'Height (px)', type: 'number', def: 1080, min: 16, max: 6000, step: 10, showIf: ['mode', ['dimensions']] },
        { key: 'preset', label: 'Preset', type: 'select', def: '1080x1080', full: true, choices: [['1920x1080', 'Full HD (1920×1080)'], ['1280x720', 'HD (1280×720)'], ['1080x1080', 'Square (1080×1080)'], ['1080x1920', 'Story (1080×1920)'], ['512x512', 'Avatar (512×512)']], showIf: ['mode', ['preset']] },
        { key: 'flip_h', label: 'Flip horizontal', type: 'toggle', def: false, full: true },
      ],
    },
    {
      id: 'image_to_pdf', category: 'image', short: 'To PDF', name: 'Images to PDF',
      desc: 'Combine one or more photos into a single clean PDF.',
      icon: 'file-plus', accept: 'image/*', multi: true, reorder: true, action: 'Create PDF',
      sub: 'Pick multiple images to combine',
      options: [
        { key: 'page_size', label: 'Page Size', type: 'select', def: 'a4', choices: [['fit', 'Auto Fit'], ['a4', 'A4'], ['letter', 'US Letter']] },
        { key: 'margin', label: 'Margin', type: 'select', def: '24', choices: [['0', 'None'], ['24', 'Small'], ['44', 'Normal']], showIf: ['page_size', ['a4', 'letter']] },
      ],
    },
    {
      id: 'image_to_ico', category: 'image', short: 'To ICO', name: 'Image to ICO',
      desc: 'Generate a multi-size Windows icon / favicon (.ico).',
      icon: 'grid', accept: 'image/*', multi: false, action: 'Generate ICO',
      sub: 'PNG, JPG, WebP, SVG',
      options: [
        { key: 'fit', label: 'Framing', type: 'select', def: 'pad', choices: [['pad', 'Keep Full (Pad)'], ['crop', 'Square Crop']] },
        { key: 'max_size', label: 'Max Size', type: 'select', def: '256', choices: [['256', '256px (Full)'], ['128', '128px'], ['64', '64px']] },
      ],
    },

    // PDF
    {
      id: 'pdf_compress', category: 'pdf', short: 'Compress', name: 'Compress PDF',
      desc: 'Re-encode PDF pages cleanly to fit your target max size.',
      icon: 'minimize', accept: 'application/pdf,.pdf', multi: false, action: 'Compress PDF',
      sub: 'PDF documents',
      options: [
        { key: 'target', label: 'Target Max Size', type: 'text', def: '1.5MB', placeholder: 'e.g. 1MB, 500KB', full: true },
      ],
    },
    {
      id: 'pdf_to_image', category: 'pdf', short: 'To Images', name: 'PDF to Images',
      desc: 'Render PDF pages to high-res JPG, PNG, or WebP images.',
      icon: 'image', accept: 'application/pdf,.pdf', multi: false, action: 'Export Images',
      sub: 'Multi-page PDF saved as ZIP',
      options: [
        { key: 'format', label: 'Format', type: 'select', def: 'jpg', choices: [['jpg', 'JPG'], ['png', 'PNG'], ['webp', 'WebP']] },
        { key: 'dpi', label: 'DPI', type: 'select', def: '150', choices: [['100', '100 (Web)'], ['150', '150 (Balanced)'], ['220', '220 (Sharp)'], ['300', '300 (Print)']] },
        { key: 'pages', label: 'Page Range (optional)', type: 'text', def: '', placeholder: 'All (e.g. 1-3, 5)', full: true },
      ],
    },
    {
      id: 'pdf_merge', category: 'pdf', short: 'Merge', name: 'Merge PDFs',
      desc: 'Combine multiple PDFs into one file in your chosen order.',
      icon: 'merge', accept: 'application/pdf,.pdf', multi: true, reorder: true, action: 'Merge PDFs',
      sub: 'Pick 2 or more PDFs',
      options: [],
    },
    {
      id: 'pdf_split', category: 'pdf', short: 'Split', name: 'Split / Extract PDF',
      desc: 'Extract a page range or split every page into separate PDFs.',
      icon: 'scissors', accept: 'application/pdf,.pdf', multi: false, action: 'Split PDF',
      sub: 'PDF documents',
      options: [
        { key: 'mode', label: 'Mode', type: 'select', def: 'range', choices: [['range', 'Extract Range'], ['each', 'Every Page (ZIP)']], full: true },
        { key: 'pages', label: 'Pages', type: 'text', def: '1-2', placeholder: 'e.g. 1-3, 5', full: true, showIf: ['mode', ['range']] },
      ],
    },
    {
      id: 'pdf_rotate', category: 'pdf', short: 'Rotate', name: 'Rotate PDF',
      desc: 'Rotate all or selected PDF pages permanently.',
      icon: 'rotate', accept: 'application/pdf,.pdf', multi: false, action: 'Rotate PDF',
      sub: 'PDF documents',
      options: [
        { key: 'angle', label: 'Rotation', type: 'select', def: '90', choices: [['90', '90° Clockwise'], ['180', '180° Flip'], ['270', '90° Counter-CW']] },
        { key: 'pages', label: 'Pages', type: 'text', def: '', placeholder: 'All pages' },
      ],
    },
    {
      id: 'pdf_to_text', category: 'pdf', short: 'To Text', name: 'PDF to Text',
      desc: 'Extract clean selectable text into a UTF-8 .txt file.',
      icon: 'file-text', accept: 'application/pdf,.pdf', multi: false, action: 'Extract Text',
      sub: 'PDF documents',
      options: [
        { key: 'headers', label: 'Include page separators', type: 'toggle', def: true, full: true },
      ],
    },
  ];

  const TOOL_MAP = Object.fromEntries(TOOLS.map(t => [t.id, t]));

  // ── State ──
  const state = {
    category: localStorage.getItem('fm_cat') || 'image',
    toolId: localStorage.getItem('fm_tool') || 'image_compress',
    theme: localStorage.getItem('fm_theme') || 'dark',
    filesByTool: {},
    optsByTool: {},
    busy: false,
    cancelled: false,
    activeNativeJob: null,
  };
  if (!TOOL_MAP[state.toolId]) state.toolId = 'image_compress';
  if (!CATEGORIES.some(c => c.id === state.category)) state.category = TOOL_MAP[state.toolId].category;

  // ── DOM Refs ──
  const $ = id => document.getElementById(id);
  const elThemeBtn = $('theme-btn');
  const elToolStrip = $('tool-strip');
  const elToolStage = $('tool-stage');
  const elTitle = $('tool-title');
  const elDesc = $('tool-desc');
  const elDropZone = $('drop-zone');
  const elDropIcon = $('drop-icon');
  const elDropTitle = $('drop-title');
  const elDropSub = $('drop-sub');
  const elFileInput = $('file-input');
  const elFileList = $('file-list');
  const elOptionsCard = $('options-card');
  const elOptionsGrid = $('options-grid');
  const elRunBtn = $('run-btn');
  const elClearBtn = $('clear-btn');
  const elProgCard = $('progress-card');
  const elProgLabel = $('progress-label');
  const elProgPct = $('progress-pct');
  const elProgFill = $('progress-fill');
  const elCancelBtn = $('cancel-btn');
  const elSaveNote = $('save-note');
  const elBottomNav = $('bottom-nav');

  // Toast
  const elToast = $('toast');
  const elToastBadge = $('toast-badge');
  const elToastTitle = $('toast-title');
  const elToastSub = $('toast-sub');
  const elToastAction = $('toast-action');
  const elToastClose = $('toast-close');
  const elToastBar = $('toast-bar');
  let toastTimer = null;
  let toastActionCb = null;

  // ── Haptics & Native Sync ──
  function vibrate(kind = 'light') {
    try {
      if (hasBridge() && FileMorphBridge.vibrate) FileMorphBridge.vibrate(kind);
    } catch (_) {}
  }

  function applyTheme(theme) {
    state.theme = theme;
    localStorage.setItem('fm_theme', theme);
    const isLight = theme === 'light';
    document.body.classList.toggle('light', isLight);
    elThemeBtn.innerHTML = icon(isLight ? 'moon' : 'sun');
    const bg = isLight ? '#F5F7FA' : '#000000';
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', bg);
    try {
      if (hasBridge() && FileMorphBridge.setSystemBars) {
        FileMorphBridge.setSystemBars(!isLight, bg);
      }
    } catch (_) {}
  }

  // ── Helpers ──
  function fmtBytes(b) {
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / (1024 * 1024)).toFixed(2)} MB`;
  }

  function stemOf(name) {
    const i = name.lastIndexOf('.');
    return i > 0 ? name.slice(0, i) : name;
  }

  function extOf(name) {
    const i = name.lastIndexOf('.');
    return i > 0 ? name.slice(i + 1).toLowerCase() : '';
  }

  function parseSizeBytes(str) {
    const m = String(str || '').trim().toUpperCase().match(/^([\d.]+)\s*(GB|G|MB|M|KB|K|B)?$/);
    if (!m) return 0;
    const mult = { B: 1, K: 1024, KB: 1024, M: 1048576, MB: 1048576, G: 1073741824, GB: 1073741824 }[m[2] || 'MB'] || 1048576;
    return Math.round(parseFloat(m[1]) * mult);
  }

  function parsePageRange(spec, total) {
    const s = String(spec || '').trim();
    if (!s) return Array.from({ length: total }, (_, i) => i);
    const out = [];
    const seen = new Set();
    for (const part of s.split(',')) {
      const p = part.trim();
      if (!p) continue;
      if (p.includes('-')) {
        const [aS, bS] = p.split('-');
        const a = aS.trim() ? parseInt(aS, 10) : 1;
        const b = bS.trim() ? parseInt(bS, 10) : total;
        const step = b >= a ? 1 : -1;
        for (let x = a; step > 0 ? x <= b : x >= b; x += step) {
          const idx = x - 1;
          if (idx >= 0 && idx < total && !seen.has(idx)) { seen.add(idx); out.push(idx); }
        }
      } else {
        const idx = parseInt(p, 10) - 1;
        if (idx >= 0 && idx < total && !seen.has(idx)) { seen.add(idx); out.push(idx); }
      }
    }
    return out;
  }

  function checkCancel() {
    if (state.cancelled) throw new Error('__CANCELLED__');
  }

  function yieldFrame() {
    return new Promise(r => setTimeout(r, 0));
  }

  // ── Toast ──
  function showToast(kind, title, sub = '', actionLabel = '', actionCb = null, ms = 5200) {
    clearTimeout(toastTimer);
    elToast.className = `toast ${kind} show`;
    elToastBadge.innerHTML = icon(kind === 'success' ? 'check' : kind === 'error' ? 'alert' : 'sparkles', 2.2);
    elToastTitle.textContent = title;
    elToastSub.textContent = sub;
    elToastSub.classList.toggle('hidden', !sub);
    toastActionCb = actionCb;
    elToastAction.textContent = actionLabel;
    elToastAction.classList.toggle('hidden', !(actionLabel && actionCb));
    elToastClose.innerHTML = icon('x', 2);

    elToastBar.style.transition = 'none';
    elToastBar.style.transform = 'scaleX(1)';
    requestAnimationFrame(() => {
      elToastBar.style.transition = `transform ${ms}ms linear`;
      elToastBar.style.transform = 'scaleX(0)';
    });
    vibrate(kind === 'success' ? 'success' : kind === 'error' ? 'error' : 'light');
    toastTimer = setTimeout(hideToast, ms);
  }

  function hideToast() {
    clearTimeout(toastTimer);
    elToast.classList.remove('show');
  }

  elToastClose.addEventListener('click', hideToast);
  elToastAction.addEventListener('click', () => {
    const cb = toastActionCb;
    hideToast();
    if (cb) cb();
  });

  // ── Progress ──
  function showProgress(pct, label) {
    elProgCard.classList.add('show');
    const clamped = Math.max(0, Math.min(100, Math.round(pct * 100)));
    elProgPct.textContent = `${clamped}%`;
    elProgFill.style.width = `${clamped}%`;
    if (label) elProgLabel.textContent = label;
  }

  function hideProgress() {
    elProgCard.classList.remove('show');
    elProgFill.style.width = '0%';
  }

  // ── Chunked Native Save / Share (zero OOM on large files!) ──
  function arrayBufferToBase64(bytes) {
    let bin = '';
    const step = 0x8000;
    for (let i = 0; i < bytes.length; i += step) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
    }
    return btoa(bin);
  }

  async function saveBlob(blob, filename, mimeOverride) {
    const mime = mimeOverride || blob.type || 'application/octet-stream';
    if (hasBridge() && FileMorphBridge.startSave) {
      const saveId = FileMorphBridge.startSave(filename, mime);
      if (!saveId) throw new Error('Could not initialize save stream');
      const chunkSize = 192 * 1024; // 192 KB raw -> 256 KB base64
      const buf = new Uint8Array(await blob.arrayBuffer());
      for (let off = 0; off < buf.length; off += chunkSize) {
        const slice = buf.subarray(off, Math.min(buf.length, off + chunkSize));
        FileMorphBridge.writeChunk(saveId, arrayBufferToBase64(slice));
        if (off % (chunkSize * 8) === 0) await yieldFrame();
      }
      const resJson = FileMorphBridge.finishSave(saveId);
      const res = JSON.parse(resJson);
      if (!res.ok) throw new Error(res.error || 'Failed to save file');
      return { name: res.name || filename, uri: res.uri || '', size: blob.size, mime, warning: '' };
    }
    // Browser fallback
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 4000);
    return { name: filename, uri: '', size: blob.size, mime, warning: '' };
  }

  async function uploadToNativeTemp(file, onPct) {
    const uploadId = FileMorphBridge.startTempUpload(file.name);
    if (!uploadId) throw new Error('Could not stage file');
    const chunkSize = 256 * 1024;
    for (let off = 0; off < file.size; off += chunkSize) {
      checkCancel();
      const slice = file.slice(off, Math.min(file.size, off + chunkSize));
      const u8 = new Uint8Array(await slice.arrayBuffer());
      FileMorphBridge.writeTempChunk(uploadId, arrayBufferToBase64(u8));
      if (onPct) onPct(Math.min(1, (off + chunkSize) / file.size));
      await yieldFrame();
    }
    const res = JSON.parse(FileMorphBridge.finishTempUpload(uploadId));
    if (!res.ok) throw new Error(res.error || 'Failed to stage file');
    return res.path;
  }

  function showSavedToast(saved, inputBytes) {
    let sub = '';
    if (inputBytes > 0 && saved.size > 0) {
      const diff = ((inputBytes - saved.size) / inputBytes) * 100;
      sub = diff > 0.5
        ? `${fmtBytes(inputBytes)} → ${fmtBytes(saved.size)} (−${Math.round(diff)}%)`
        : `${fmtBytes(inputBytes)} → ${fmtBytes(saved.size)}`;
    } else if (saved.size > 0) {
      sub = fmtBytes(saved.size);
    }
    const canShare = hasBridge() && saved.uri && FileMorphBridge.shareUri;
    if (saved.warning) {
      showToast(
        'info',
        `Saved ${saved.name}`,
        sub ? `${sub} · ${saved.warning}` : saved.warning,
        canShare ? 'Share' : '',
        canShare ? () => FileMorphBridge.shareUri(saved.uri, saved.mime) : null,
        7500
      );
      return;
    }
    showToast(
      'success',
      `Saved ${saved.name}`,
      sub,
      canShare ? 'Share' : '',
      canShare ? () => FileMorphBridge.shareUri(saved.uri, saved.mime) : null,
      6500
    );
  }

  // ── UI Rendering ──
  function renderBottomNav() {
    elBottomNav.innerHTML = CATEGORIES.map(c => `
      <button class="nav-item ${c.id === state.category ? 'active' : ''}" data-cat="${c.id}">
        <span class="nav-icon-wrap">${icon(c.icon, 1.9)}</span>
        <span>${c.label}</span>
      </button>
    `).join('');
    elBottomNav.querySelectorAll('.nav-item').forEach(btn => {
      btn.addEventListener('click', () => {
        if (state.busy) return;
        const cat = btn.dataset.cat;
        if (cat === state.category) return;
        vibrate('light');
        state.category = cat;
        localStorage.setItem('fm_cat', cat);
        const first = TOOLS.find(t => t.category === cat);
        if (first) selectTool(first.id);
      });
    });
  }

  function renderToolStrip() {
    const tools = TOOLS.filter(t => t.category === state.category);
    elToolStrip.innerHTML = tools.map(t => `
      <button class="tool-pill ${t.id === state.toolId ? 'active' : ''}" data-tool="${t.id}">
        ${icon(t.icon, 1.9)}
        <span>${t.short}</span>
      </button>
    `).join('');
    elToolStrip.querySelectorAll('.tool-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        if (state.busy) return;
        vibrate('light');
        selectTool(btn.dataset.tool);
      });
    });
    const active = elToolStrip.querySelector('.tool-pill.active');
    if (active) active.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
  }

  function selectTool(toolId) {
    const tool = TOOL_MAP[toolId];
    if (!tool) return;
    state.toolId = toolId;
    state.category = tool.category;
    localStorage.setItem('fm_tool', toolId);
    localStorage.setItem('fm_cat', tool.category);

    renderBottomNav();
    renderToolStrip();

    elTitle.textContent = tool.name;
    elDesc.textContent = tool.desc;
    elDropSub.textContent = tool.sub;
    elFileInput.accept = tool.accept;
    elFileInput.multiple = Boolean(tool.multi);
    elRunBtn.textContent = tool.action;
    elSaveNote.textContent = hasBridge()
      ? '100% offline · Saved to Downloads/FileMorph'
      : '100% private · Processed locally in browser';

    // Re-trigger smooth entrance animation
    elToolStage.style.animation = 'none';
    void elToolStage.offsetWidth;
    elToolStage.style.animation = '';

    renderOptions(tool);
    renderFileList();
  }

  function getOpts(tool) {
    const map = (state.optsByTool[tool.id] ||= {});
    for (const o of tool.options) {
      if (!(o.key in map)) map[o.key] = o.def;
    }
    return map;
  }

  function renderOptions(tool) {
    if (!tool.options.length) {
      elOptionsCard.classList.add('hidden');
      elOptionsGrid.innerHTML = '';
      return;
    }
    elOptionsCard.classList.remove('hidden');
    const vals = getOpts(tool);
    elOptionsGrid.innerHTML = '';

    for (const o of tool.options) {
      if (o.showIf) {
        const [dep, allowed] = o.showIf;
        if (!allowed.includes(vals[dep])) continue;
      }
      const wrap = document.createElement('div');
      wrap.className = `field${o.full ? ' full' : ''}`;

      if (o.type === 'toggle') {
        const lbl = document.createElement('label');
        lbl.className = 'toggle-row';
        lbl.innerHTML = `
          <span class="toggle-label">${o.label}</span>
          <input type="checkbox" class="switch-input" ${vals[o.key] ? 'checked' : ''}>
          <span class="switch"></span>
        `;
        lbl.querySelector('input').addEventListener('change', e => {
          vals[o.key] = e.target.checked;
        });
        wrap.appendChild(lbl);
      } else if (o.type === 'slider') {
        const head = document.createElement('div');
        head.className = 'field-head';
        head.innerHTML = `<span class="field-label">${o.label}</span><span class="field-val">${vals[o.key]}${o.suffix || ''}</span>`;
        const sl = document.createElement('input');
        sl.type = 'range';
        sl.className = 'range-ctrl';
        sl.min = o.min; sl.max = o.max; sl.step = o.step || 1;
        sl.value = vals[o.key];
        sl.addEventListener('input', () => {
          vals[o.key] = parseFloat(sl.value);
          head.querySelector('.field-val').textContent = `${vals[o.key]}${o.suffix || ''}`;
        });
        wrap.appendChild(head);
        wrap.appendChild(sl);
      } else if (o.type === 'select') {
        wrap.innerHTML = `<span class="field-label">${o.label}</span>`;
        const sel = document.createElement('select');
        sel.className = 'ctrl';
        for (const [v, text] of o.choices) {
          const opt = document.createElement('option');
          opt.value = v; opt.textContent = text;
          if (String(vals[o.key]) === String(v)) opt.selected = true;
          sel.appendChild(opt);
        }
        sel.addEventListener('change', () => {
          vals[o.key] = sel.value;
          renderOptions(tool);
        });
        wrap.appendChild(sel);
      } else {
        wrap.innerHTML = `<span class="field-label">${o.label}</span>`;
        const inp = document.createElement('input');
        inp.className = 'ctrl';
        inp.type = o.type === 'number' ? 'number' : 'text';
        if (o.type === 'number') {
          if (o.min != null) inp.min = o.min;
          if (o.max != null) inp.max = o.max;
          if (o.step != null) inp.step = o.step;
        }
        if (o.placeholder) inp.placeholder = o.placeholder;
        inp.value = vals[o.key];
        inp.addEventListener('input', () => {
          vals[o.key] = o.type === 'number' ? parseFloat(inp.value || 0) : inp.value;
        });
        wrap.appendChild(inp);
      }
      elOptionsGrid.appendChild(wrap);
    }
  }

  function renderFileList() {
    const tool = TOOL_MAP[state.toolId];
    const files = state.filesByTool[tool.id] || [];
    const has = files.length > 0;
    elDropZone.classList.toggle('compact', has);
    elDropTitle.textContent = has
      ? (tool.multi ? '+ Add more files' : 'Replace file')
      : (tool.multi ? 'Tap to select files' : 'Tap to select a file');
    elFileList.classList.toggle('hidden', !has);
    elClearBtn.classList.toggle('hidden', !has);

    elFileList.innerHTML = '';
    files.forEach((f, idx) => {
      const row = document.createElement('div');
      row.className = 'file-row';

      const thumb = document.createElement('div');
      thumb.className = 'file-thumb';
      if (f.type && f.type.startsWith('image/')) {
        const im = document.createElement('img');
        const u = URL.createObjectURL(f);
        im.src = u;
        im.onload = () => URL.revokeObjectURL(u);
        thumb.appendChild(im);
      } else {
        const ext = extOf(f.name);
        thumb.innerHTML = icon(ext === 'pdf' ? 'file-text' : f.type.startsWith('audio/') ? 'music' : 'film');
      }

      const info = document.createElement('div');
      info.className = 'file-info';
      info.innerHTML = `
        <div class="file-name">${escapeHtml(f.name)}</div>
        <div class="file-meta">
          <span class="meta-pill">${(extOf(f.name) || 'FILE').toUpperCase()}</span>
          <span>${fmtBytes(f.size)}</span>
        </div>
      `;

      const acts = document.createElement('div');
      acts.className = 'row-actions';
      if (tool.reorder && files.length > 1) {
        const bUp = document.createElement('button');
        bUp.className = 'row-btn'; bUp.innerHTML = icon('up', 2);
        bUp.onclick = () => { if (idx > 0) { [files[idx - 1], files[idx]] = [files[idx], files[idx - 1]]; renderFileList(); } };
        const bDn = document.createElement('button');
        bDn.className = 'row-btn'; bDn.innerHTML = icon('down', 2);
        bDn.onclick = () => { if (idx < files.length - 1) { [files[idx + 1], files[idx]] = [files[idx], files[idx + 1]]; renderFileList(); } };
        acts.append(bUp, bDn);
      }
      const bRm = document.createElement('button');
      bRm.className = 'row-btn'; bRm.innerHTML = icon('x', 2);
      bRm.onclick = () => { files.splice(idx, 1); renderFileList(); };
      acts.appendChild(bRm);

      row.append(thumb, info, acts);
      elFileList.appendChild(row);
    });
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  // ── Events ──
  elThemeBtn.addEventListener('click', () => {
    vibrate('light');
    applyTheme(state.theme === 'dark' ? 'light' : 'dark');
  });

  elDropIcon.innerHTML = icon('upload', 1.9);
  elDropZone.addEventListener('click', () => { if (!state.busy) elFileInput.click(); });
  elDropZone.addEventListener('dragover', e => { e.preventDefault(); elDropZone.classList.add('dragover'); });
  elDropZone.addEventListener('dragleave', () => elDropZone.classList.remove('dragover'));
  elDropZone.addEventListener('drop', e => {
    e.preventDefault();
    elDropZone.classList.remove('dragover');
    if (e.dataTransfer?.files?.length) addFiles(e.dataTransfer.files);
  });

  elFileInput.addEventListener('change', e => {
    if (e.target.files?.length) addFiles(e.target.files);
    elFileInput.value = '';
  });

  function addFiles(list) {
    const tool = TOOL_MAP[state.toolId];
    const incoming = Array.from(list);
    if (!tool.multi) {
      state.filesByTool[tool.id] = [incoming[0]];
    } else {
      const cur = (state.filesByTool[tool.id] ||= []);
      for (const f of incoming) cur.push(f);
    }
    vibrate('light');
    renderFileList();
  }

  elClearBtn.addEventListener('click', () => {
    if (state.busy) return;
    state.filesByTool[state.toolId] = [];
    renderFileList();
  });

  elCancelBtn.addEventListener('click', () => {
    state.cancelled = true;
    elProgLabel.textContent = 'Cancelling…';
    if (state.activeNativeJob && hasBridge() && FileMorphBridge.cancelJob) {
      FileMorphBridge.cancelJob(state.activeNativeJob);
    }
  });

  // ── Main Run Dispatch ──
  elRunBtn.addEventListener('click', async () => {
    if (state.busy) return;
    const tool = TOOL_MAP[state.toolId];
    const files = state.filesByTool[tool.id] || [];
    if (!files.length) {
      showToast('info', 'No file selected', 'Tap above to pick a file first.');
      return;
    }

    state.busy = true;
    state.cancelled = false;
    elRunBtn.disabled = true;
    elClearBtn.disabled = true;
    showProgress(0.03, 'Preparing…');

    const opts = getOpts(tool);
    const totalInBytes = files.reduce((a, f) => a + f.size, 0);

    try {
      let saved;
      switch (tool.id) {
        case 'video_mp4':
        case 'video_compress':
        case 'video_trim':
          saved = await runNativeVideo(tool.id, files[0], opts);
          break;
        case 'video_gif':
          saved = await runVideoToGif(files[0], opts);
          break;
        case 'video_frames':
          saved = await runVideoFrames(files[0], opts);
          break;
        case 'audio_wav':
          saved = await runAudioExtract(files[0], 'wav', opts);
          break;
        case 'audio_mp3':
          saved = await runAudioExtract(files[0], 'mp3', opts);
          break;
        case 'audio_trim':
          saved = await runAudioExtract(files[0], opts.format || 'mp3', opts);
          break;
        case 'image_compress':
          saved = await runImageCompressBatch(files, opts);
          break;
        case 'image_convert':
          saved = await runImageConvertBatch(files, opts);
          break;
        case 'image_resize':
          saved = await runImageResizeBatch(files, opts);
          break;
        case 'image_to_pdf':
          saved = await runImagesToPdf(files, opts);
          break;
        case 'image_to_ico':
          saved = await runImageToIco(files[0], opts);
          break;
        case 'pdf_compress':
          saved = await runPdfCompress(files[0], opts);
          break;
        case 'pdf_to_image':
          saved = await runPdfToImage(files[0], opts);
          break;
        case 'pdf_merge':
          saved = await runPdfMerge(files);
          break;
        case 'pdf_split':
          saved = await runPdfSplit(files[0], opts);
          break;
        case 'pdf_rotate':
          saved = await runPdfRotate(files[0], opts);
          break;
        case 'pdf_to_text':
          saved = await runPdfToText(files[0], opts);
          break;
        default:
          throw new Error('Unknown tool');
      }
      showProgress(1, 'Done');
      setTimeout(hideProgress, 350);
      showSavedToast(saved, totalInBytes);
    } catch (err) {
      hideProgress();
      if (err && err.message === '__CANCELLED__') {
        showToast('info', 'Cancelled', 'Conversion stopped.');
      } else {
        const msg = (err && err.message) ? err.message : String(err);
        showToast('error', 'Conversion failed', msg.slice(0, 120), '', null, 6500);
      }
    } finally {
      state.busy = false;
      state.activeNativeJob = null;
      elRunBtn.disabled = false;
      elClearBtn.disabled = false;
    }
  });

  // ── NATIVE ANDROID VIDEO (MediaExtractor + MediaCodec + MediaMuxer) ──
  window.__nativeCallbacks = {};
  window.__onNativeProgress = (jobId, pct, label) => {
    const cb = window.__nativeCallbacks[jobId];
    if (cb && cb.progress) cb.progress(pct, label);
  };
  window.__onNativeDone = (jobId, resJson) => {
    const cb = window.__nativeCallbacks[jobId];
    delete window.__nativeCallbacks[jobId];
    if (cb && cb.done) cb.done(JSON.parse(resJson));
  };

  async function runNativeVideo(toolId, file, opts) {
    if (!hasBridge() || !FileMorphBridge.processVideoAsync) {
      throw new Error('Native video engine runs inside the FileMorph Android app.');
    }
    showProgress(0.05, 'Loading video…');
    const stagedPath = await uploadToNativeTemp(file, p => showProgress(0.05 + p * 0.25, 'Preparing video…'));
    checkCancel();
    const stem = stemOf(file.name);
    const suffix = toolId === 'video_compress' ? '_compressed' : toolId === 'video_trim' ? (opts.mute && !opts.start && !opts.end ? '_muted' : '_trimmed') : '';
    const outName = `${stem}${suffix}.mp4`;
    const jobId = `job_${Date.now()}`;
    state.activeNativeJob = jobId;

    return new Promise((resolve, reject) => {
      window.__nativeCallbacks[jobId] = {
        progress: (pct, label) => showProgress(0.30 + (pct / 100) * 0.70, label || 'Processing video…'),
        done: res => {
          if (res.cancelled) reject(new Error('__CANCELLED__'));
          else if (!res.ok) reject(new Error(res.error || 'Video conversion failed'));
          else resolve({ name: res.name || outName, uri: res.uri || '', size: res.size || 0, mime: 'video/mp4' });
        },
      };
      FileMorphBridge.processVideoAsync(jobId, toolId, stagedPath, outName, JSON.stringify(opts));
    });
  }

  // ── VIDEO HELPERS ──
  function loadVideo(file) {
    return new Promise((resolve, reject) => {
      const v = document.createElement('video');
      v.muted = true;
      v.playsInline = true;
      v.preload = 'auto';
      const url = URL.createObjectURL(file);
      v.src = url;
      v.onloadedmetadata = () => resolve({ video: v, url });
      v.onerror = () => { URL.revokeObjectURL(url); reject(new Error('Could not decode video format')); };
    });
  }

  function seekVideo(video, t) {
    return new Promise((resolve, reject) => {
      const onSeek = () => { video.removeEventListener('seeked', onSeek); resolve(); };
      const onErr = () => { video.removeEventListener('error', onErr); reject(new Error('Seek failed')); };
      video.addEventListener('seeked', onSeek);
      video.addEventListener('error', onErr);
      video.currentTime = Math.min(Math.max(0, t), Math.max(0, (video.duration || 0) - 0.02));
    });
  }

  async function runVideoToGif(file, opts) {
    if (!window.gifenc) throw new Error('GIF encoder not loaded');
    const { video, url } = await loadVideo(file);
    try {
      const durTotal = video.duration || 1;
      const start = Math.max(0, Math.min(durTotal - 0.1, Number(opts.start) || 0));
      const len = Math.max(0.5, Math.min(durTotal - start, Number(opts.duration) || 4));
      const fps = Math.max(2, Math.min(24, Number(opts.fps) || 10));
      const targetW = Math.max(120, Math.min(960, Number(opts.width) || 360));
      const scale = Math.min(1, targetW / (video.videoWidth || targetW));
      const w = Math.max(2, Math.round((video.videoWidth || 320) * scale));
      const h = Math.max(2, Math.round((video.videoHeight || 240) * scale));

      const canvas = document.createElement('canvas');
      canvas.width = w; canvas.height = h;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });

      const frames = Math.max(2, Math.round(len * fps));
      const delay = Math.round(1000 / fps);
      const { GIFEncoder, quantize, applyPalette } = window.gifenc;
      const gif = GIFEncoder();

      for (let i = 0; i < frames; i++) {
        checkCancel();
        showProgress(i / frames, `Encoding GIF frame ${i + 1}/${frames}`);
        await seekVideo(video, start + (i / fps));
        ctx.drawImage(video, 0, 0, w, h);
        const rgba = ctx.getImageData(0, 0, w, h).data;
        const palette = quantize(rgba, 128);
        const index = applyPalette(rgba, palette);
        gif.writeFrame(index, w, h, { palette, delay });
        await yieldFrame();
      }
      gif.finish();
      const blob = new Blob([gif.bytes()], { type: 'image/gif' });
      return await saveBlob(blob, `${stemOf(file.name)}.gif`, 'image/gif');
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  async function runVideoFrames(file, opts) {
    const { video, url } = await loadVideo(file);
    try {
      const fmt = opts.format || 'jpg';
      const mime = fmt === 'png' ? 'image/png' : fmt === 'webp' ? 'image/webp' : 'image/jpeg';
      const canvas = document.createElement('canvas');
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 360;
      const ctx = canvas.getContext('2d');

      if (opts.mode === 'single') {
        showProgress(0.5, 'Capturing frame…');
        await seekVideo(video, Number(opts.timestamp) || 0);
        ctx.drawImage(video, 0, 0);
        const blob = await canvasToBlob(canvas, mime, 0.92);
        return await saveBlob(blob, `${stemOf(file.name)}_frame.${fmt}`, mime);
      }

      const count = Math.max(2, Math.min(30, Number(opts.count) || 6));
      const zip = new JSZip();
      const dur = Math.max(0.2, video.duration || 1);
      for (let i = 0; i < count; i++) {
        checkCancel();
        showProgress(i / count, `Capturing frame ${i + 1}/${count}`);
        await seekVideo(video, (dur * i) / count);
        ctx.drawImage(video, 0, 0);
        const blob = await canvasToBlob(canvas, mime, 0.9);
        zip.file(`${stemOf(file.name)}_frame_${String(i + 1).padStart(3, '0')}.${fmt}`, blob);
        await yieldFrame();
      }
      const zBlob = await zip.generateAsync({ type: 'blob' });
      return await saveBlob(zBlob, `${stemOf(file.name)}_frames.zip`, 'application/zip');
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  // ── AUDIO (WebAudio + WAV + lamejs MP3) ──
  async function runAudioExtract(file, fmt, opts) {
    showProgress(0.12, 'Decoding audio…');
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const ctx = new AudioCtx();
    let audioBuf;
    try {
      const ab = await file.arrayBuffer();
      audioBuf = await ctx.decodeAudioData(ab.slice(0));
    } finally {
      ctx.close().catch(() => {});
    }
    checkCancel();

    const targetRate = Number(opts.sample_rate) || 44100;
    const targetCh = Math.min(audioBuf.numberOfChannels, Number(opts.channels) || 2);
    const startSec = Math.max(0, Math.min(audioBuf.duration, Number(opts.start) || 0));
    const endRaw = Number(opts.end) || 0;
    const endSec = endRaw > startSec ? Math.min(audioBuf.duration, endRaw) : audioBuf.duration;
    const dur = Math.max(0.05, endSec - startSec);

    showProgress(0.32, 'Resampling audio…');
    const offCtx = new OfflineAudioContext(targetCh, Math.ceil(dur * targetRate), targetRate);
    const src = offCtx.createBufferSource();
    src.buffer = audioBuf;
    src.connect(offCtx.destination);
    src.start(0, startSec, dur);
    const rendered = await offCtx.startRendering();
    checkCancel();

    if (fmt === 'wav') {
      showProgress(0.75, 'Encoding WAV…');
      const blob = encodeWavBlob(rendered);
      return await saveBlob(blob, `${stemOf(file.name)}.wav`, 'audio/wav');
    }

    if (!window.lamejs) throw new Error('MP3 encoder not loaded');
    const kbps = Number(opts.bitrate) || 192;
    const enc = new lamejs.Mp3Encoder(rendered.numberOfChannels, rendered.sampleRate, kbps);
    const toInt16 = f32 => {
      const out = new Int16Array(f32.length);
      for (let i = 0; i < f32.length; i++) {
        const s = Math.max(-1, Math.min(1, f32[i]));
        out[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
      }
      return out;
    };
    const left = toInt16(rendered.getChannelData(0));
    const right = rendered.numberOfChannels > 1 ? toInt16(rendered.getChannelData(1)) : null;
    const blockSize = 1152;
    const parts = [];
    for (let i = 0; i < left.length; i += blockSize) {
      checkCancel();
      const l = left.subarray(i, i + blockSize);
      const mp3 = right ? enc.encodeBuffer(l, right.subarray(i, i + blockSize)) : enc.encodeBuffer(l);
      if (mp3.length) parts.push(mp3);
      if ((i / blockSize) % 40 === 0) {
        showProgress(0.35 + (i / left.length) * 0.62, `Encoding MP3 (${Math.round((i / left.length) * 100)}%)`);
        await yieldFrame();
      }
    }
    const end = enc.flush();
    if (end.length) parts.push(end);
    const blob = new Blob(parts, { type: 'audio/mpeg' });
    return await saveBlob(blob, `${stemOf(file.name)}.mp3`, 'audio/mpeg');
  }

  function encodeWavBlob(buf) {
    const ch = buf.numberOfChannels;
    const sr = buf.sampleRate;
    const len = buf.length;
    const ab = new ArrayBuffer(44 + len * ch * 2);
    const v = new DataView(ab);
    const ws = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    ws(0, 'RIFF'); v.setUint32(4, 36 + len * ch * 2, true); ws(8, 'WAVE');
    ws(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
    v.setUint16(22, ch, true); v.setUint32(24, sr, true);
    v.setUint32(28, sr * ch * 2, true); v.setUint16(32, ch * 2, true);
    v.setUint16(34, 16, true); ws(36, 'data'); v.setUint32(40, len * ch * 2, true);
    const channels = [];
    for (let c = 0; c < ch; c++) channels.push(buf.getChannelData(c));
    let off = 44;
    for (let i = 0; i < len; i++) {
      for (let c = 0; c < ch; c++) {
        const s = Math.max(-1, Math.min(1, channels[c][i]));
        v.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
        off += 2;
      }
    }
    return new Blob([ab], { type: 'audio/wav' });
  }

  // ── IMAGE HELPERS ──
  function loadImage(file) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      const url = URL.createObjectURL(file);
      img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error(`Cannot read ${file.name}`)); };
      img.src = url;
    });
  }

  function canvasToBlob(canvas, mime, q) {
    return new Promise((resolve, reject) => {
      canvas.toBlob(b => b ? resolve(b) : reject(new Error('Encoding failed')), mime, q);
    });
  }

  function encodeBmpBlob(canvas) {
    const ctx = canvas.getContext('2d');
    const { width: w, height: h } = canvas;
    const data = ctx.getImageData(0, 0, w, h).data;
    const rowBytes = Math.ceil((w * 3) / 4) * 4;
    const imgSize = rowBytes * h;
    const ab = new ArrayBuffer(54 + imgSize);
    const v = new DataView(ab);
    const u8 = new Uint8Array(ab);
    v.setUint8(0, 0x42); v.setUint8(1, 0x4D);
    v.setUint32(2, 54 + imgSize, true); v.setUint32(10, 54, true);
    v.setUint32(14, 40, true); v.setInt32(18, w, true); v.setInt32(22, h, true);
    v.setUint16(26, 1, true); v.setUint16(28, 24, true); v.setUint32(34, imgSize, true);
    for (let y = 0; y < h; y++) {
      const srcY = h - 1 - y;
      let dst = 54 + y * rowBytes;
      for (let x = 0; x < w; x++) {
        const si = (srcY * w + x) * 4;
        const a = data[si + 3] / 255;
        u8[dst++] = Math.round(data[si + 2] * a + 255 * (1 - a));
        u8[dst++] = Math.round(data[si + 1] * a + 255 * (1 - a));
        u8[dst++] = Math.round(data[si] * a + 255 * (1 - a));
      }
    }
    return new Blob([ab], { type: 'image/bmp' });
  }

  function encodeImageWithFormat(img, w, h, fmt, quality, pngColors = 0) {
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext('2d');
    if (fmt === 'jpg' || fmt === 'bmp') {
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(0, 0, w, h);
    }
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(img, 0, 0, w, h);
    if (fmt === 'bmp') return Promise.resolve(encodeBmpBlob(canvas));
    if (fmt === 'png' && pngColors > 0 && window.UPNG && window.pako) {
      const rgba = ctx.getImageData(0, 0, w, h).data;
      const tight = rgba.buffer.slice(rgba.byteOffset, rgba.byteOffset + rgba.byteLength);
      const buf = UPNG.encode([tight], w, h, pngColors);
      return Promise.resolve(new Blob([buf], { type: 'image/png' }));
    }
    const mime = fmt === 'png' ? 'image/png' : fmt === 'webp' ? 'image/webp' : 'image/jpeg';
    return canvasToBlob(canvas, mime, quality);
  }

  async function compressOneImage(file, opts, onStep) {
    const img = await loadImage(file);
    const origExt = extOf(file.name);
    let fmt = opts.format || 'auto';
    if (fmt === 'auto') {
      fmt = origExt === 'png' ? 'png' : origExt === 'webp' ? 'webp' : 'jpg';
    }
    const mime = fmt === 'png' ? 'image/png' : fmt === 'webp' ? 'image/webp' : 'image/jpeg';

    if (opts.mode === 'quality') {
      const q = (Number(opts.quality) || 75) / 100;
      const colors = (fmt === 'png' && q < 0.85) ? Math.max(16, Math.round(256 * q)) : 0;
      const blob = await encodeImageWithFormat(img, img.width, img.height, fmt, q, colors);
      return { blob, name: `${stemOf(file.name)}_compressed.${fmt}`, mime, warning: '' };
    }

    // FIX: compare KB to KB before converting to bytes (previously compared minB bytes vs max_kb!)
    let minKb = Math.max(1, Number(opts.min_kb) || 50);
    let maxKb = Math.max(1, Number(opts.max_kb) || 150);
    if (minKb > maxKb) [minKb, maxKb] = [maxKb, minKb];
    const minB = minKb * 1024;
    const maxB = maxKb * 1024;
    const midB = (minB + maxB) / 2;

    let best = null;
    let bestDist = Infinity;
    let smallest = null;

    const consider = b => {
      if (!smallest || b.size < smallest.size) smallest = b;
      if (b.size <= maxB) {
        const dist = Math.abs(b.size - midB);
        if (dist < bestDist) { bestDist = dist; best = b; }
        if (b.size >= minB) return true;
      }
      return false;
    };

    // Adaptive scaling down to min 16px so even huge 4K/8K photos or PNGs hit target KB
    let s = 1.0;
    for (let step = 0; step < 16; step++) {
      checkCancel();
      onStep(Math.min(0.95, step / 9));
      const w = Math.max(16, Math.round(img.width * s));
      const h = Math.max(16, Math.round(img.height * s));
      let lastSz = 0;

      if (fmt === 'png') {
        // Test lossless once at scale=1, skip wasteful lossless pass at smaller scales when huge
        const palettes = (step === 0) ? [0, 256, 128, 64, 32, 16] : [256, 128, 64, 32, 16];
        for (const c of palettes) {
          checkCancel();
          const b = await encodeImageWithFormat(img, w, h, 'png', 1, c);
          lastSz = b.size;
          if (consider(b)) {
            return { blob: b, name: `${stemOf(file.name)}_compressed.png`, mime, warning: '' };
          }
          // Skip extra palette passes at huge sizes if even 256 colors is > 6x target
          if (c === 256 && b.size > maxB * 6) break;
          await yieldFrame();
        }
      } else {
        let lo = 0.08, hi = 0.95;
        for (let iter = 0; iter < 7; iter++) {
          checkCancel();
          const mid = (lo + hi) / 2;
          const b = await encodeImageWithFormat(img, w, h, fmt, mid);
          lastSz = b.size;
          if (consider(b)) {
            return { blob: b, name: `${stemOf(file.name)}_compressed.${fmt}`, mime, warning: '' };
          }
          if (b.size <= maxB) lo = mid;
          else hi = mid;
        }
      }

      if (best) break;
      if (w <= 16 && h <= 16) break;
      const est = Math.sqrt(maxB / Math.max(lastSz, 1)) * 0.92;
      s = Math.min(s * 0.80, Math.max(0.03, s * Math.max(0.32, est)));
    }

    const finalBlob = best || smallest;
    const warning = (finalBlob && finalBlob.size > maxB)
      ? `Closest fit (${fmtBytes(finalBlob.size)}). Try JPG or WebP for smaller size.`
      : '';
    return { blob: finalBlob, name: `${stemOf(file.name)}_compressed.${fmt}`, mime, warning };
  }

  async function runImageCompressBatch(files, opts) {
    if (files.length === 1) {
      const r = await compressOneImage(files[0], opts, p => showProgress(p, `Optimizing ${files[0].name}…`));
      const saved = await saveBlob(r.blob, r.name, r.mime);
      saved.warning = r.warning;
      return saved;
    }
    const zip = new JSZip();
    let warnCount = 0;
    for (let i = 0; i < files.length; i++) {
      checkCancel();
      const r = await compressOneImage(files[i], opts, p => showProgress((i + p) / files.length, `${i + 1}/${files.length} · ${files[i].name}`));
      if (r.warning) warnCount++;
      zip.file(r.name, r.blob);
    }
    const zBlob = await zip.generateAsync({ type: 'blob' });
    const saved = await saveBlob(zBlob, 'filemorph_compressed.zip', 'application/zip');
    if (warnCount > 0) saved.warning = `${warnCount} image(s) saved at closest achievable size.`;
    return saved;
  }

  async function runImageConvertBatch(files, opts) {
    const fmt = opts.format || 'webp';
    const q = (Number(opts.quality) || 88) / 100;
    const mime = fmt === 'png' ? 'image/png' : fmt === 'webp' ? 'image/webp' : fmt === 'bmp' ? 'image/bmp' : 'image/jpeg';
    if (files.length === 1) {
      showProgress(0.4, `Converting to ${fmt.toUpperCase()}…`);
      const img = await loadImage(files[0]);
      const b = await encodeImageWithFormat(img, img.width, img.height, fmt, q);
      return await saveBlob(b, `${stemOf(files[0].name)}.${fmt}`, mime);
    }
    const zip = new JSZip();
    for (let i = 0; i < files.length; i++) {
      checkCancel();
      showProgress(i / files.length, `${i + 1}/${files.length} · ${files[i].name}`);
      const img = await loadImage(files[i]);
      const b = await encodeImageWithFormat(img, img.width, img.height, fmt, q);
      zip.file(`${stemOf(files[i].name)}.${fmt}`, b);
    }
    return await saveBlob(await zip.generateAsync({ type: 'blob' }), `filemorph_${fmt}.zip`, 'application/zip');
  }

  async function resizeOneImage(file, opts) {
    const img = await loadImage(file);
    let dw = img.width, dh = img.height;
    if (opts.mode === 'percent') {
      const s = Math.max(0.05, (Number(opts.percent) || 50) / 100);
      dw = Math.max(1, Math.round(img.width * s));
      dh = Math.max(1, Math.round(img.height * s));
    } else if (opts.mode === 'dimensions') {
      const tw = Math.max(1, Number(opts.width) || img.width);
      const th = Math.max(1, Number(opts.height) || img.height);
      const ratio = Math.min(tw / img.width, th / img.height);
      dw = Math.max(1, Math.round(img.width * ratio));
      dh = Math.max(1, Math.round(img.height * ratio));
    } else if (opts.mode === 'preset') {
      const [pw, ph] = String(opts.preset || '1080x1080').split('x').map(Number);
      dw = pw; dh = ph;
    }

    const rot = (Number(opts.rotate) || 0) % 360;
    const swap = rot === 90 || rot === 270;
    const canvas = document.createElement('canvas');
    canvas.width = swap ? dh : dw;
    canvas.height = swap ? dw : dh;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.translate(canvas.width / 2, canvas.height / 2);
    if (rot) ctx.rotate((rot * Math.PI) / 180);
    if (opts.flip_h) ctx.scale(-1, 1);

    if (opts.mode === 'preset') {
      // Cover-crop
      const sc = Math.max(dw / img.width, dh / img.height);
      const sw = dw / sc, sh = dh / sc;
      ctx.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, -dw / 2, -dh / 2, dw, dh);
    } else {
      ctx.drawImage(img, -dw / 2, -dh / 2, dw, dh);
    }
    const ext = extOf(file.name) === 'png' ? 'png' : extOf(file.name) === 'webp' ? 'webp' : 'jpg';
    const mime = ext === 'png' ? 'image/png' : ext === 'webp' ? 'image/webp' : 'image/jpeg';
    const blob = await canvasToBlob(canvas, mime, 0.92);
    return { blob, name: `${stemOf(file.name)}_resized.${ext}`, mime };
  }

  async function runImageResizeBatch(files, opts) {
    if (files.length === 1) {
      showProgress(0.45, 'Resizing image…');
      const r = await resizeOneImage(files[0], opts);
      return await saveBlob(r.blob, r.name, r.mime);
    }
    const zip = new JSZip();
    for (let i = 0; i < files.length; i++) {
      checkCancel();
      showProgress(i / files.length, `${i + 1}/${files.length} · ${files[i].name}`);
      const r = await resizeOneImage(files[i], opts);
      zip.file(r.name, r.blob);
    }
    return await saveBlob(await zip.generateAsync({ type: 'blob' }), 'filemorph_resized.zip', 'application/zip');
  }

  async function runImagesToPdf(files, opts) {
    const { PDFDocument } = PDFLib;
    const pdf = await PDFDocument.create();
    const sizeMode = opts.page_size || 'a4';
    const margin = Number(opts.margin) || 0;
    const dims = { a4: [595.28, 841.89], letter: [612, 792] };

    for (let i = 0; i < files.length; i++) {
      checkCancel();
      showProgress(i / files.length, `Adding image ${i + 1}/${files.length}`);
      const img = await loadImage(files[i]);
      const jpgBlob = await encodeImageWithFormat(img, img.width, img.height, 'jpg', 0.92);
      const jpgBytes = await jpgBlob.arrayBuffer();
      const embedded = await pdf.embedJpg(jpgBytes);

      if (sizeMode === 'fit') {
        const pw = img.width * 0.75, ph = img.height * 0.75;
        const page = pdf.addPage([pw, ph]);
        page.drawImage(embedded, { x: 0, y: 0, width: pw, height: ph });
      } else {
        let [pw, ph] = dims[sizeMode] || dims.a4;
        if (img.width > img.height) [pw, ph] = [ph, pw];
        const page = pdf.addPage([pw, ph]);
        const aw = pw - margin * 2, ah = ph - margin * 2;
        const sc = Math.min(aw / img.width, ah / img.height);
        const dw = img.width * sc, dh = img.height * sc;
        page.drawImage(embedded, { x: (pw - dw) / 2, y: (ph - dh) / 2, width: dw, height: dh });
      }
      await yieldFrame();
    }
    const bytes = await pdf.save();
    return await saveBlob(new Blob([bytes], { type: 'application/pdf' }), `${stemOf(files[0].name)}${files.length > 1 ? '_images' : ''}.pdf`, 'application/pdf');
  }

  async function runImageToIco(file, opts) {
    showProgress(0.35, 'Building multi-size ICO…');
    const img = await loadImage(file);
    const maxSz = Number(opts.max_size) || 256;
    const sizes = [16, 24, 32, 48, 64, 128, 256].filter(s => s <= maxSz);
    const pngs = [];

    for (const s of sizes) {
      const c = document.createElement('canvas');
      c.width = s; c.height = s;
      const ctx = c.getContext('2d');
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = 'high';
      if (opts.fit === 'crop') {
        const sc = Math.max(s / img.width, s / img.height);
        const sw = s / sc, sh = s / sc;
        ctx.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, 0, 0, s, s);
      } else {
        const sc = Math.min(s / img.width, s / img.height);
        const dw = img.width * sc, dh = img.height * sc;
        ctx.drawImage(img, (s - dw) / 2, (s - dh) / 2, dw, dh);
      }
      const b = await canvasToBlob(c, 'image/png', 1);
      pngs.push({ size: s, bytes: new Uint8Array(await b.arrayBuffer()) });
    }

    // ICO binary header + entries + PNG payloads
    const headerSize = 6 + pngs.length * 16;
    const total = headerSize + pngs.reduce((a, p) => a + p.bytes.length, 0);
    const out = new Uint8Array(total);
    const dv = new DataView(out.buffer);
    dv.setUint16(0, 0, true); dv.setUint16(2, 1, true); dv.setUint16(4, pngs.length, true);
    let offset = headerSize;
    pngs.forEach((p, i) => {
      const e = 6 + i * 16;
      out[e] = p.size >= 256 ? 0 : p.size;
      out[e + 1] = p.size >= 256 ? 0 : p.size;
      dv.setUint16(e + 4, 1, true);
      dv.setUint16(e + 6, 32, true);
      dv.setUint32(e + 8, p.bytes.length, true);
      dv.setUint32(e + 12, offset, true);
      out.set(p.bytes, offset);
      offset += p.bytes.length;
    });
    return await saveBlob(new Blob([out], { type: 'image/x-icon' }), `${stemOf(file.name)}.ico`, 'image/x-icon');
  }

  // ── PDF TOOLS (pdf.js + pdf-lib) ──
  async function runPdfCompress(file, opts) {
    const targetBytes = parseSizeBytes(opts.target) || Math.round(1.5 * 1024 * 1024);
    const data = new Uint8Array(await file.arrayBuffer());
    const doc = await pdfjsLib.getDocument({ data: data.slice() }).promise;
    const tiers = [
      { scale: 1.5, q: 0.72 },
      { scale: 1.2, q: 0.58 },
      { scale: 1.0, q: 0.45 },
      { scale: 0.85, q: 0.34 },
      { scale: 0.65, q: 0.28 },
    ];
    let bestBytes = null;
    for (let ti = 0; ti < tiers.length; ti++) {
      const { scale, q } = tiers[ti];
      const outPdf = await PDFLib.PDFDocument.create();
      for (let p = 1; p <= doc.numPages; p++) {
        checkCancel();
        showProgress((ti * doc.numPages + p - 1) / (tiers.length * doc.numPages), `Optimizing page ${p}/${doc.numPages} (pass ${ti + 1})`);
        const page = await doc.getPage(p);
        const vp = page.getViewport({ scale });
        const origVp = page.getViewport({ scale: 1 });
        const c = document.createElement('canvas');
        c.width = Math.ceil(vp.width); c.height = Math.ceil(vp.height);
        const ctx = c.getContext('2d');
        ctx.fillStyle = '#FFFFFF';
        ctx.fillRect(0, 0, c.width, c.height);
        await page.render({ canvasContext: ctx, viewport: vp }).promise;
        const jb = await canvasToBlob(c, 'image/jpeg', q);
        const emb = await outPdf.embedJpg(await jb.arrayBuffer());
        const np = outPdf.addPage([origVp.width, origVp.height]);
        np.drawImage(emb, { x: 0, y: 0, width: origVp.width, height: origVp.height });
        await yieldFrame();
      }
      const bytes = await outPdf.save({ useObjectStreams: true });
      if (!bestBytes || bytes.length < bestBytes.length) bestBytes = bytes;
      if (bytes.length <= targetBytes) break;
    }
    let finalBlob, warn = '';
    if (!bestBytes || bestBytes.length >= data.length) {
      finalBlob = new Blob([data], { type: 'application/pdf' });
      warn = 'PDF is already compact.';
    } else {
      finalBlob = new Blob([bestBytes], { type: 'application/pdf' });
      if (bestBytes.length > targetBytes) warn = `Closest fit (${fmtBytes(bestBytes.length)}).`;
    }
    const saved = await saveBlob(finalBlob, `${stemOf(file.name)}_compressed.pdf`, 'application/pdf');
    saved.warning = warn;
    return saved;
  }

  async function runPdfToImage(file, opts) {
    const fmt = opts.format || 'jpg';
    const dpi = Number(opts.dpi) || 150;
    const scale = dpi / 72;
    const mime = fmt === 'png' ? 'image/png' : fmt === 'webp' ? 'image/webp' : 'image/jpeg';
    const data = new Uint8Array(await file.arrayBuffer());
    const doc = await pdfjsLib.getDocument({ data }).promise;
    const indices = parsePageRange(opts.pages, doc.numPages);
    if (!indices.length) throw new Error('No valid pages in range.');

    const renderPage = async pIdx => {
      const page = await doc.getPage(pIdx + 1);
      const vp = page.getViewport({ scale });
      const c = document.createElement('canvas');
      c.width = Math.ceil(vp.width); c.height = Math.ceil(vp.height);
      const ctx = c.getContext('2d');
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(0, 0, c.width, c.height);
      await page.render({ canvasContext: ctx, viewport: vp }).promise;
      return await canvasToBlob(c, mime, 0.92);
    };

    if (indices.length === 1) {
      showProgress(0.45, `Rendering page ${indices[0] + 1}…`);
      const blob = await renderPage(indices[0]);
      return await saveBlob(blob, `${stemOf(file.name)}_page_${String(indices[0] + 1).padStart(3, '0')}.${fmt}`, mime);
    }

    const zip = new JSZip();
    for (let i = 0; i < indices.length; i++) {
      checkCancel();
      showProgress(i / indices.length, `Rendering page ${indices[i] + 1} (${i + 1}/${indices.length})`);
      const blob = await renderPage(indices[i]);
      zip.file(`${stemOf(file.name)}_page_${String(indices[i] + 1).padStart(3, '0')}.${fmt}`, blob);
      await yieldFrame();
    }
    return await saveBlob(await zip.generateAsync({ type: 'blob' }), `${stemOf(file.name)}_images.zip`, 'application/zip');
  }

  async function runPdfMerge(files) {
    if (files.length < 2) throw new Error('Select at least 2 PDF files to merge.');
    const merged = await PDFLib.PDFDocument.create();
    for (let i = 0; i < files.length; i++) {
      checkCancel();
      showProgress(i / files.length, `Merging ${files[i].name}…`);
      const src = await PDFLib.PDFDocument.load(await files[i].arrayBuffer(), { ignoreEncryption: true });
      const copied = await merged.copyPages(src, src.getPageIndices());
      copied.forEach(p => merged.addPage(p));
      await yieldFrame();
    }
    const bytes = await merged.save();
    return await saveBlob(new Blob([bytes], { type: 'application/pdf' }), `${stemOf(files[0].name)}_merged.pdf`, 'application/pdf');
  }

  async function runPdfSplit(file, opts) {
    const src = await PDFLib.PDFDocument.load(await file.arrayBuffer(), { ignoreEncryption: true });
    const total = src.getPageCount();
    if (opts.mode === 'each') {
      const zip = new JSZip();
      for (let i = 0; i < total; i++) {
        checkCancel();
        showProgress(i / total, `Splitting page ${i + 1}/${total}`);
        const sub = await PDFLib.PDFDocument.create();
        const [p] = await sub.copyPages(src, [i]);
        sub.addPage(p);
        zip.file(`${stemOf(file.name)}_page_${String(i + 1).padStart(3, '0')}.pdf`, await sub.save());
        await yieldFrame();
      }
      return await saveBlob(await zip.generateAsync({ type: 'blob' }), `${stemOf(file.name)}_split.zip`, 'application/zip');
    }
    const indices = parsePageRange(opts.pages, total);
    if (!indices.length) throw new Error('Enter a valid page range (e.g. 1-3, 5).');
    showProgress(0.45, 'Extracting pages…');
    const sub = await PDFLib.PDFDocument.create();
    const copied = await sub.copyPages(src, indices);
    copied.forEach(p => sub.addPage(p));
    const bytes = await sub.save();
    return await saveBlob(new Blob([bytes], { type: 'application/pdf' }), `${stemOf(file.name)}_extracted.pdf`, 'application/pdf');
  }

  async function runPdfRotate(file, opts) {
    const src = await PDFLib.PDFDocument.load(await file.arrayBuffer(), { ignoreEncryption: true });
    const angle = Number(opts.angle) || 90;
    const indices = parsePageRange(opts.pages, src.getPageCount());
    const pages = src.getPages();
    showProgress(0.45, 'Rotating pages…');
    for (const idx of indices) {
      const p = pages[idx];
      const cur = p.getRotation().angle || 0;
      p.setRotation(PDFLib.degrees((cur + angle) % 360));
    }
    const bytes = await src.save();
    return await saveBlob(new Blob([bytes], { type: 'application/pdf' }), `${stemOf(file.name)}_rotated.pdf`, 'application/pdf');
  }

  async function runPdfToText(file, opts) {
    const data = new Uint8Array(await file.arrayBuffer());
    const doc = await pdfjsLib.getDocument({ data }).promise;
    const chunks = [];
    for (let i = 1; i <= doc.numPages; i++) {
      checkCancel();
      showProgress(i / doc.numPages, `Reading page ${i}/${doc.numPages}`);
      const page = await doc.getPage(i);
      const tc = await page.getTextContent();
      const text = tc.items.map(it => it.str).join(' ').replace(/\s+/g, ' ').trim();
      chunks.push(opts.headers ? `─── Page ${i} ───\n${text}` : text);
    }
    const blob = new Blob([chunks.join('\n\n') + '\n'], { type: 'text/plain;charset=utf-8' });
    return await saveBlob(blob, `${stemOf(file.name)}.txt`, 'text/plain');
  }

  // ── Init ──
  applyTheme(state.theme);
  selectTool(state.toolId);
})();
