"""Main Window for FileMorph Desktop — sleek, minimal, animated PySide6 UI."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPropertyAnimation,
    QSettings,
    QSize,
    Qt,
    QThread,
    Signal,
)
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.binaries import find_ffmpeg, find_ghostscript
from core.converters import (
    JobCancelledError,
    JobResult,
    format_size,
    probe_media_info,
    run_job,
)
from core.tools_meta import CATEGORIES, TOOL_MAP, TOOLS, ToolOption, ToolSpec
from .icons import svg_icon, svg_pixmap
from .theme import DARK, LIGHT, ThemePalette, build_stylesheet
from .widgets import AnimatedProgressBar, AnimatedToast, CleanCheckBox, CleanComboBox, DropZone, FileRow, GradientButton


def asset_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        p = os.path.join(base, rel)
        if os.path.exists(p):
            return p
    # Desktop/ui/main_window.py -> repo root Assets/
    root = Path(__file__).resolve().parent.parent.parent
    return str(root / rel)


def reveal_in_explorer(path: str):
    if not path:
        return
    if os.path.isfile(path) and os.name == "nt":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    elif os.path.exists(os.path.dirname(path)):
        os.startfile(os.path.dirname(path))


class ConversionWorker(QObject):
    progress = Signal(float, str)
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, tool_id: str, files: list[str], opts: dict, cancel_event: threading.Event):
        super().__init__()
        self.tool_id = tool_id
        self.files = files
        self.opts = opts
        self.cancel_event = cancel_event

    def run(self):
        try:
            res = run_job(
                self.tool_id,
                self.files,
                self.opts,
                self.cancel_event,
                lambda p, txt: self.progress.emit(p, txt),
            )
            self.finished.emit(res)
        except JobCancelledError:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))


class MetaProbeWorker(QObject):
    ready = Signal(str, str)

    def __init__(self, paths: list[str]):
        super().__init__()
        self.paths = paths

    def run(self):
        for p in self.paths:
            txt = probe_media_info(p)
            if txt:
                self.ready.emit(p, txt)


class MainWindow(QMainWindow):
    meta_probed = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.settings = QSettings("FileMorph", "Desktop")
        saved_theme = self.settings.value("theme", "dark")
        self.theme: ThemePalette = LIGHT if saved_theme == "light" else DARK

        self.current_tool_id: str = str(self.settings.value("last_tool", "video_mp4"))
        if self.current_tool_id not in TOOL_MAP:
            self.current_tool_id = "video_mp4"

        self.files_by_tool: dict[str, list[str]] = {}
        self.file_rows: dict[str, FileRow] = {}
        self.file_meta_cache: dict[str, str] = {}
        self.option_widgets: dict[str, dict[str, Any]] = {}
        self.option_rows: dict[str, list[tuple[ToolOption, QWidget]]] = {}
        self.nav_buttons: dict[str, QPushButton] = {}

        self._worker_thread: QThread | None = None
        self._cancel_event = threading.Event()
        self._is_busy = False
        self._probe_threads: list[QThread] = []

        self.setWindowTitle("FileMorph")
        self.resize(1060, 740)
        self.setMinimumSize(880, 620)

        ico = asset_path("Assets/logo.ico")
        if os.path.exists(ico):
            self.setWindowIcon(QIcon(ico))

        self._build_ui()
        self._setup_shortcuts()
        self._apply_theme()
        self.meta_probed.connect(self._on_meta_ready)
        self.select_tool(self.current_tool_id, animate=False)

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ───────────── SIDEBAR ─────────────
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(228)
        sb_lay = QVBoxLayout(self.sidebar)
        sb_lay.setContentsMargins(10, 14, 10, 10)
        sb_lay.setSpacing(2)

        # Brand Header
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(8, 2, 8, 8)
        brand_row.setSpacing(10)

        logo_lbl = QLabel()
        logo_lbl.setFixedSize(30, 30)
        mark_path = asset_path("Assets/logo_mark.png")
        if os.path.exists(mark_path):
            pm = QPixmap(mark_path).scaled(60, 60, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            pm.setDevicePixelRatio(2)
            logo_lbl.setPixmap(pm)
        brand_row.addWidget(logo_lbl)

        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(0)
        bt = QLabel("FileMorph")
        bt.setObjectName("BrandTitle")
        bs = QLabel("Media & PDF Suite")
        bs.setObjectName("BrandSub")
        brand_txt.addWidget(bt)
        brand_txt.addWidget(bs)
        brand_row.addLayout(brand_txt, 1)
        sb_lay.addLayout(brand_row)

        # Scrollable nav list
        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_content = QWidget()
        nav_content.setStyleSheet("background: transparent;")
        nav_lay = QVBoxLayout(nav_content)
        nav_lay.setContentsMargins(0, 0, 0, 8)
        nav_lay.setSpacing(2)

        for cat_id, cat_label in CATEGORIES:
            sec = QLabel(cat_label.upper())
            sec.setObjectName("SectionLabel")
            nav_lay.addWidget(sec)
            for tool in TOOLS:
                if tool.category != cat_id:
                    continue
                btn = QPushButton(f"  {tool.short_name}")
                btn.setObjectName("NavBtn")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setFixedHeight(25)
                btn.setIconSize(QSize(13, 13))
                btn.clicked.connect(lambda _=False, tid=tool.id: self.select_tool(tid))
                nav_lay.addWidget(btn)
                self.nav_buttons[tool.id] = btn

        nav_lay.addStretch()
        nav_scroll.setWidget(nav_content)
        sb_lay.addWidget(nav_scroll, 1)

        # Minimal footer: Engine dot + Theme toggle
        footer = QFrame()
        footer.setObjectName("SidebarFooter")
        flay = QHBoxLayout(footer)
        flay.setContentsMargins(8, 10, 4, 2)
        flay.setSpacing(6)

        self.engine_dot = QLabel("●")
        self.engine_dot.setStyleSheet("font-size: 9px;")
        self.engine_lbl = QLabel()
        self.engine_lbl.setObjectName("EngineLabel")
        self._refresh_engine_status()

        flay.addWidget(self.engine_dot)
        flay.addWidget(self.engine_lbl, 1)

        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("IconBtn")
        self.theme_btn.setFixedSize(30, 30)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setToolTip("Toggle Light / Dark theme (Ctrl+T)")
        self.theme_btn.clicked.connect(self.toggle_theme)
        flay.addWidget(self.theme_btn)

        sb_lay.addWidget(footer)
        outer.addWidget(self.sidebar)

        # ───────────── MAIN CANVAS ─────────────
        self.main_canvas = QFrame()
        self.main_canvas.setObjectName("MainCanvas")
        mc_lay = QVBoxLayout(self.main_canvas)
        mc_lay.setContentsMargins(0, 0, 0, 0)
        mc_lay.setSpacing(0)

        self.content_scroll = QScrollArea()
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        scroll_inner = QWidget()
        scroll_inner.setStyleSheet("background: transparent;")
        inner_lay = QHBoxLayout(scroll_inner)
        inner_lay.setContentsMargins(40, 34, 40, 34)

        self.page_container = QWidget()
        self.page_container.setMaximumWidth(740)
        self.page_container.setStyleSheet("background: transparent;")
        self.page_opacity = QGraphicsOpacityEffect(self.page_container)
        self.page_opacity.setOpacity(1.0)
        self.page_container.setGraphicsEffect(self.page_opacity)

        self.page_anim = QPropertyAnimation(self.page_opacity, b"opacity", self)
        self.page_anim.setDuration(220)
        self.page_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        p_lay = QVBoxLayout(self.page_container)
        p_lay.setContentsMargins(0, 0, 0, 0)
        p_lay.setSpacing(18)

        # Header
        hdr = QVBoxLayout()
        hdr.setSpacing(4)
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        self.page_desc = QLabel()
        self.page_desc.setObjectName("PageDesc")
        self.page_desc.setWordWrap(True)
        hdr.addWidget(self.page_title)
        hdr.addWidget(self.page_desc)
        p_lay.addLayout(hdr)

        # Drop Zone
        self.drop_zone = DropZone(self.theme)
        self.drop_zone.clicked.connect(self.browse_files)
        self.drop_zone.files_dropped.connect(self.add_files)
        p_lay.addWidget(self.drop_zone)

        # Queued Files Container
        self.queue_wrap = QWidget()
        self.queue_wrap.setStyleSheet("background: transparent;")
        self.queue_lay = QVBoxLayout(self.queue_wrap)
        self.queue_lay.setContentsMargins(0, 0, 0, 0)
        self.queue_lay.setSpacing(8)
        self.queue_wrap.hide()
        p_lay.addWidget(self.queue_wrap)

        # Options Card
        self.options_card = QFrame()
        self.options_card.setObjectName("Card")
        self.options_grid = QGridLayout(self.options_card)
        self.options_grid.setContentsMargins(20, 18, 20, 18)
        self.options_grid.setHorizontalSpacing(18)
        self.options_grid.setVerticalSpacing(14)
        self.options_grid.setColumnStretch(0, 1)
        self.options_grid.setColumnStretch(1, 1)
        p_lay.addWidget(self.options_card)

        # Action Row
        act_row = QHBoxLayout()
        act_row.setSpacing(10)

        self.run_btn = GradientButton("Convert", self.theme)
        self.run_btn.setMinimumWidth(196)
        self.run_btn.clicked.connect(self.start_job)
        act_row.addWidget(self.run_btn)

        self.clear_btn = QPushButton("Clear files")
        self.clear_btn.setObjectName("SecondaryBtn")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.clicked.connect(self.clear_files)
        self.clear_btn.hide()
        act_row.addWidget(self.clear_btn)

        act_row.addStretch()

        self.save_hint = QLabel("Saves next to source file")
        self.save_hint.setObjectName("HintText")
        act_row.addWidget(self.save_hint)
        p_lay.addLayout(act_row)

        # Animated Progress Card (hidden until running)
        self.progress_card = QFrame()
        self.progress_card.setObjectName("ProgressCard")
        self.progress_card.hide()
        pc_lay = QVBoxLayout(self.progress_card)
        pc_lay.setContentsMargins(18, 14, 18, 14)
        pc_lay.setSpacing(10)

        top_p = QHBoxLayout()
        self.progress_lbl = QLabel("Starting…")
        self.progress_lbl.setObjectName("ProgressLabel")
        self.progress_pct = QLabel("0%")
        self.progress_pct.setObjectName("ProgressPct")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("GhostBtn")
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.cancel_job)
        top_p.addWidget(self.progress_lbl, 1)
        top_p.addWidget(self.progress_pct)
        top_p.addSpacing(8)
        top_p.addWidget(self.cancel_btn)
        pc_lay.addLayout(top_p)

        self.progress_bar = AnimatedProgressBar(self.theme)
        pc_lay.addWidget(self.progress_bar)
        p_lay.addWidget(self.progress_card)

        p_lay.addStretch()
        inner_lay.addWidget(self.page_container, 1)
        self.content_scroll.setWidget(scroll_inner)
        mc_lay.addWidget(self.content_scroll, 1)

        outer.addWidget(self.main_canvas, 1)

        # Floating Animated Toast Overlay
        self.toast = AnimatedToast(self.theme, self.main_canvas)

    def _setup_shortcuts(self):
        a_open = QAction(self)
        a_open.setShortcut(QKeySequence("Ctrl+O"))
        a_open.triggered.connect(self.browse_files)
        self.addAction(a_open)

        a_run = QAction(self)
        a_run.setShortcut(QKeySequence("Ctrl+Return"))
        a_run.triggered.connect(self.start_job)
        self.addAction(a_run)

        a_theme = QAction(self)
        a_theme.setShortcut(QKeySequence("Ctrl+T"))
        a_theme.triggered.connect(self.toggle_theme)
        self.addAction(a_theme)

        a_esc = QAction(self)
        a_esc.setShortcut(QKeySequence("Escape"))
        a_esc.triggered.connect(lambda: self.cancel_job() if self._is_busy else self.toast.dismiss())
        self.addAction(a_esc)

    def _refresh_engine_status(self):
        has_ff = find_ffmpeg() is not None
        has_gs = find_ghostscript() is not None
        if has_ff:
            self.engine_dot.setStyleSheet(f"color: {self.theme.success}; font-size: 9px;")
            self.engine_lbl.setText("Engine Ready")
        else:
            self.engine_dot.setStyleSheet(f"color: {self.theme.warning}; font-size: 9px;")
            self.engine_lbl.setText("Image & PDF Ready")
        tip_lines = [
            f"FFmpeg: {'Ready' if has_ff else 'Not found (needed for Video/Audio)'}",
            f"Ghostscript: {'Ready' if has_gs else 'Optional (built-in PDF engine active)'}",
            "Pillow & PyMuPDF: Ready",
        ]
        self.engine_lbl.setToolTip("\n".join(tip_lines))
        self.engine_dot.setToolTip("\n".join(tip_lines))

    def _apply_theme(self):
        self.setStyleSheet(build_stylesheet(self.theme))
        self.drop_zone.apply_theme(self.theme)
        self.run_btn.apply_theme(self.theme)
        self.progress_bar.apply_theme(self.theme)
        self.toast.apply_theme(self.theme)
        self.theme_btn.setIcon(svg_icon("sun" if self.theme.is_dark else "moon", self.theme.text_secondary, 16))
        self._refresh_engine_status()
        self._refresh_nav_icons()
        self._rebuild_options(TOOL_MAP[self.current_tool_id])
        self._rebuild_queue_view()

    def _refresh_nav_icons(self):
        for tid, btn in self.nav_buttons.items():
            tool = TOOL_MAP[tid]
            active = tid == self.current_tool_id
            btn.setProperty("active", "true" if active else "false")
            col = self.theme.accent if active else self.theme.text_muted
            btn.setIcon(svg_icon(tool.icon, col, 15, 1.9))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def toggle_theme(self):
        self.theme = LIGHT if self.theme.is_dark else DARK
        self.settings.setValue("theme", self.theme.name)
        self._apply_theme()

    def select_tool(self, tool_id: str, animate: bool = True):
        if self._is_busy and tool_id != self.current_tool_id:
            self.toast.show_toast("info", "Conversion in progress", "Wait for it to finish or cancel first.")
            return
        self.current_tool_id = tool_id
        self.settings.setValue("last_tool", tool_id)
        tool = TOOL_MAP[tool_id]

        self._refresh_nav_icons()
        self.page_title.setText(tool.name)
        self.page_desc.setText(tool.desc)
        self.run_btn.setText(tool.action_label)

        ext_summary = ", ".join(e.lstrip(".").upper() for e in tool.extensions[:7])
        if len(tool.extensions) > 7:
            ext_summary += f" +{len(tool.extensions) - 7} more"
        self.drop_zone.set_allowed_extensions(tool.extensions, f"Supports {ext_summary}")

        self._rebuild_options(tool)
        self._rebuild_queue_view()

        if animate:
            self.page_anim.stop()
            self.page_opacity.setOpacity(0.18)
            self.page_anim.setStartValue(0.18)
            self.page_anim.setEndValue(1.0)
            self.page_anim.start()

    def _clear_layout(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def _rebuild_options(self, tool: ToolSpec):
        self._clear_layout(self.options_grid)
        if not tool.options:
            self.options_card.hide()
            return
        self.options_card.show()

        values = self.option_widgets.setdefault(tool.id, {})
        rows: list[tuple[ToolOption, QWidget]] = []

        col_idx = 0
        row_idx = 0
        for opt in tool.options:
            cell = QWidget()
            cell.setStyleSheet("background: transparent;")
            c_lay = QVBoxLayout(cell)
            c_lay.setContentsMargins(0, 0, 0, 0)
            c_lay.setSpacing(6)

            if opt.kind == "checkbox":
                cb = CleanCheckBox(opt.label, self.theme)
                cb.setChecked(bool(values.get(opt.key, opt.default)))
                cb.stateChanged.connect(lambda _s, t=tool, o=opt, w=cb: self._on_opt_changed(t.id, o.key, w.isChecked()))
                c_lay.addSpacing(20)
                c_lay.addWidget(cb)
                widget = cb
            else:
                if opt.kind == "slider":
                    hdr = QHBoxLayout()
                    lbl = QLabel(opt.label)
                    lbl.setObjectName("OptLabel")
                    cur_v = int(values.get(opt.key, opt.default))
                    val_lbl = QLabel(f"{cur_v}{opt.suffix}")
                    val_lbl.setObjectName("ProgressPct")
                    hdr.addWidget(lbl)
                    hdr.addStretch()
                    hdr.addWidget(val_lbl)
                    c_lay.addLayout(hdr)
                    sl = QSlider(Qt.Orientation.Horizontal)
                    sl.setRange(int(opt.min_val), int(opt.max_val))
                    sl.setSingleStep(int(opt.step))
                    sl.setValue(cur_v)
                    sl.valueChanged.connect(lambda v, vl=val_lbl, sf=opt.suffix, t=tool, o=opt: (
                        vl.setText(f"{v}{sf}"),
                        self._on_opt_changed(t.id, o.key, v),
                    ))
                    c_lay.addWidget(sl)
                    widget = sl
                else:
                    lbl = QLabel(opt.label)
                    lbl.setObjectName("OptLabel")
                    c_lay.addWidget(lbl)

                    if opt.kind == "select":
                        box = CleanComboBox(self.theme)
                        cur_v = values.get(opt.key, opt.default)
                        for val, disp in opt.choices:
                            box.addItem(disp, val)
                        idx = max(0, box.findData(cur_v))
                        box.setCurrentIndex(idx)
                        box.currentIndexChanged.connect(
                            lambda _i, t=tool, o=opt, w=box: self._on_opt_changed(t.id, o.key, w.currentData())
                        )
                        c_lay.addWidget(box)
                        widget = box
                    elif opt.kind == "number":
                        is_float = opt.step < 1
                        sp = QDoubleSpinBox() if is_float else QSpinBox()
                        if is_float:
                            sp.setDecimals(1)
                            sp.setRange(float(opt.min_val), float(opt.max_val))
                            sp.setSingleStep(float(opt.step))
                            sp.setValue(float(values.get(opt.key, opt.default)))
                        else:
                            sp.setRange(int(opt.min_val), int(opt.max_val))
                            sp.setSingleStep(int(opt.step))
                            sp.setValue(int(values.get(opt.key, opt.default)))
                        if opt.suffix:
                            sp.setSuffix(f" {opt.suffix}")
                        sp.valueChanged.connect(lambda v, t=tool, o=opt: self._on_opt_changed(t.id, o.key, v))
                        c_lay.addWidget(sp)
                        widget = sp
                    else:  # text
                        le = QLineEdit()
                        le.setPlaceholderText(opt.placeholder)
                        le.setText(str(values.get(opt.key, opt.default)))
                        le.textChanged.connect(lambda txt, t=tool, o=opt: self._on_opt_changed(t.id, o.key, txt))
                        c_lay.addWidget(le)
                        widget = le

            values.setdefault(opt.key, opt.default)
            rows.append((opt, cell))
            self.options_grid.addWidget(cell, row_idx, col_idx)
            col_idx += 1
            if col_idx >= 2:
                col_idx = 0
                row_idx += 1

        self.option_rows[tool.id] = rows
        self._update_option_visibility(tool.id)

    def _on_opt_changed(self, tool_id: str, key: str, value: Any):
        self.option_widgets.setdefault(tool_id, {})[key] = value
        self._update_option_visibility(tool_id)

    def _update_option_visibility(self, tool_id: str):
        values = self.option_widgets.get(tool_id, {})
        visible_cells: list[QWidget] = []
        for opt, cell in self.option_rows.get(tool_id, []):
            show = True
            if opt.show_if:
                dep_key, allowed = opt.show_if
                show = values.get(dep_key) in allowed
            cell.setVisible(show)
            if show:
                visible_cells.append(cell)

        # Cleanly reflow visible options into 2 balanced columns
        r, c = 0, 0
        for cell in visible_cells:
            self.options_grid.addWidget(cell, r, c)
            c += 1
            if c >= 2:
                c = 0
                r += 1

    # ───────────── FILE QUEUE ─────────────

    def browse_files(self):
        tool = TOOL_MAP[self.current_tool_id]
        pats = " ".join(f"*{e}" for e in tool.extensions)
        flt = f"{tool.filter_label} ({pats});;All Files (*.*)"
        paths, _ = QFileDialog.getOpenFileNames(self, f"Select files — {tool.name}", "", flt)
        if paths:
            self.add_files(paths)

    def add_files(self, paths: list[str]):
        cur = self.files_by_tool.setdefault(self.current_tool_id, [])
        added: list[str] = []
        for p in paths:
            if p not in cur and os.path.isfile(p):
                cur.append(p)
                added.append(p)
        if added:
            self._rebuild_queue_view()
            self._probe_async(added)

    def _probe_async(self, paths: list[str]):
        to_probe = [p for p in paths if p not in self.file_meta_cache]
        if not to_probe:
            return

        def _worker():
            for p in to_probe:
                txt = probe_media_info(p)
                if txt:
                    self.meta_probed.emit(p, txt)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_meta_ready(self, path: str, text: str):
        self.file_meta_cache[path] = text
        row = self.file_rows.get(path)
        if row:
            try:
                row.set_extra_badge(text)
            except RuntimeError:
                pass

    def _remove_file(self, path: str):
        cur = self.files_by_tool.get(self.current_tool_id, [])
        if path in cur:
            cur.remove(path)
            self._rebuild_queue_view()

    def _move_file(self, path: str, delta: int):
        cur = self.files_by_tool.get(self.current_tool_id, [])
        if path not in cur:
            return
        i = cur.index(path)
        j = i + delta
        if 0 <= j < len(cur):
            cur[i], cur[j] = cur[j], cur[i]
            self._rebuild_queue_view()

    def clear_files(self):
        self.files_by_tool[self.current_tool_id] = []
        self._rebuild_queue_view()

    def _rebuild_queue_view(self):
        self._clear_layout(self.queue_lay)
        self.file_rows.clear()
        files = self.files_by_tool.get(self.current_tool_id, [])
        tool = TOOL_MAP[self.current_tool_id]

        has_files = len(files) > 0
        self.drop_zone.set_compact(has_files)
        self.queue_wrap.setVisible(has_files)
        self.clear_btn.setVisible(has_files)

        for p in files:
            row = FileRow(
                p,
                self.theme,
                reorderable=tool.reorderable and len(files) > 1,
                extra_badge=self.file_meta_cache.get(p, ""),
            )
            row.remove_clicked.connect(self._remove_file)
            row.move_up.connect(lambda fp: self._move_file(fp, -1))
            row.move_down.connect(lambda fp: self._move_file(fp, 1))
            self.queue_lay.addWidget(row)
            self.file_rows[p] = row

    # ───────────── CONVERSION EXECUTION ─────────────

    def start_job(self):
        if self._is_busy:
            return
        tool = TOOL_MAP[self.current_tool_id]
        files = list(self.files_by_tool.get(tool.id, []))
        if not files:
            self.toast.show_toast("info", "No files selected", "Drop or browse files to get started.")
            return
        if tool.requires_ffmpeg and not find_ffmpeg():
            self.toast.show_toast("error", "FFmpeg required", "Install FFmpeg and add it to PATH to run video/audio tools.")
            return

        opts = dict(self.option_widgets.get(tool.id, {}))
        self._cancel_event = threading.Event()
        self._is_busy = True
        self.run_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)

        self.progress_bar.reset()
        self.progress_bar.start_shimmer()
        self.progress_lbl.setText("Preparing…")
        self.progress_pct.setText("0%")
        self.progress_card.show()

        self._worker_thread = QThread(self)
        self._worker = ConversionWorker(tool.id, files, opts, self._cancel_event)
        self._worker.moveToThread(self._worker_thread)
        self._worker_thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._worker.cancelled.connect(self._on_cancelled)
        self._worker_thread.start()

    def cancel_job(self):
        if self._is_busy:
            self._cancel_event.set()
            self.cancel_btn.setEnabled(False)
            self.progress_lbl.setText("Cancelling…")

    def _finish_ui_reset(self):
        self._is_busy = False
        self.run_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)
        self.progress_bar.stop_shimmer()
        self.progress_card.hide()
        if self._worker_thread:
            self._worker_thread.quit()
            self._worker_thread.wait(1000)
            self._worker_thread = None

    def _on_progress(self, fraction: float, label: str):
        self.progress_bar.animate_to(fraction)
        self.progress_pct.setText(f"{int(round(fraction * 100))}%")
        self.progress_lbl.setText(label)

    def _on_finished(self, res: JobResult):
        self.progress_bar.animate_to(1.0)
        self.progress_pct.setText("100%")
        self._finish_ui_reset()

        sub = ""
        if res.input_bytes > 0 and res.output_bytes > 0:
            pct = res.savings_pct
            if pct is not None and pct > 0.5:
                sub = f"{format_size(res.input_bytes)} → {format_size(res.output_bytes)}  (−{pct:.0f}%)"
            else:
                sub = f"{format_size(res.input_bytes)} → {format_size(res.output_bytes)}"
        target = res.primary_output
        if res.warning:
            self.toast.show_toast(
                "warning",
                res.message or "Saved (closest fit)",
                f"{sub}  ·  {res.warning}" if sub else res.warning,
                action_label="Show file" if target else "",
                action_cb=(lambda p=target: reveal_in_explorer(p)) if target else None,
                duration_ms=7500,
            )
        else:
            self.toast.show_toast(
                "success",
                res.message or "Done!",
                sub,
                action_label="Show file" if target else "",
                action_cb=(lambda p=target: reveal_in_explorer(p)) if target else None,
                duration_ms=6500,
            )

    def _on_failed(self, err_msg: str):
        self._finish_ui_reset()
        short = err_msg.strip().splitlines()[-1] if err_msg.strip() else "Something went wrong."
        if len(short) > 130:
            short = short[:127] + "…"
        self.toast.show_toast("error", "Conversion failed", short, duration_ms=7000)

    def _on_cancelled(self):
        self._finish_ui_reset()
        self.toast.show_toast("info", "Cancelled", "No further files were processed.", duration_ms=3200)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "toast") and self.toast.isVisible():
            self.toast.reposition(animate=False)

    def closeEvent(self, event):
        if self._is_busy:
            self._cancel_event.set()
            if self._worker_thread:
                self._worker_thread.quit()
                self._worker_thread.wait(1500)
        super().closeEvent(event)
