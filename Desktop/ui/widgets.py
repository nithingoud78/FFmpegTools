"""Custom polished widgets: DropZone, FileRow, AnimatedProgressBar, AnimatedToast."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    Property,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.converters import format_size
from .icons import svg_icon, svg_pixmap
from .theme import ThemePalette

IMG_PREVIEW_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".ico", ".tiff", ".tif"}


class DropZone(QFrame):
    """Drag-and-drop & click-to-browse zone with clean compact mode."""
    files_dropped = Signal(list)
    clicked = Signal()

    def __init__(self, theme: ThemePalette, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme = theme
        self._allowed_exts: set[str] = set()
        self._compact = False
        self._dragging = False
        self._hovered = False

        self._lay = QVBoxLayout(self)
        self._lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lay.setSpacing(6)
        self._lay.setContentsMargins(24, 34, 24, 34)

        self.icon_chip = QLabel()
        self.icon_chip.setFixedSize(46, 46)
        self.icon_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title_lbl = QLabel("Drop files here or click to browse")
        self.title_lbl.setObjectName("DropTitle")
        self.title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.sub_lbl = QLabel("Output saves automatically next to the original file")
        self.sub_lbl.setObjectName("DropSub")
        self.sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._lay.addWidget(self.icon_chip, 0, Qt.AlignmentFlag.AlignCenter)
        self._lay.addWidget(self.title_lbl)
        self._lay.addWidget(self.sub_lbl)

        self.apply_theme(theme)

    def apply_theme(self, theme: ThemePalette):
        self._theme = theme
        self.icon_chip.setPixmap(svg_pixmap("upload", theme.accent, 22, 1.9))
        self.icon_chip.setStyleSheet(
            f"background-color: {theme.accent_soft}; border-radius: 14px;"
        )
        self.style().unpolish(self)
        self.style().polish(self)

    def set_allowed_extensions(self, exts: list[str], sub_text: str):
        self._allowed_exts = {e.lower() for e in exts}
        self.sub_lbl.setText(sub_text)

    def set_compact(self, compact: bool):
        if self._compact == compact:
            return
        self._compact = compact
        self.setProperty("compact", "true" if compact else "false")
        if compact:
            self.icon_chip.hide()
            self.sub_lbl.hide()
            self.title_lbl.setText("+  Add more files or drop here")
            self._lay.setContentsMargins(16, 11, 16, 11)
        else:
            self.icon_chip.show()
            self.sub_lbl.show()
            self.title_lbl.setText("Drop files here or click to browse")
            self._lay.setContentsMargins(24, 34, 24, 34)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = 11.0 if self._compact else 14.0
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, r, r)
        t = self._theme
        if self._dragging:
            tint = QColor(t.accent)
            tint.setAlpha(30 if t.is_dark else 22)
            p.fillPath(path, tint)
            pen = QPen(QColor(t.accent), 1.8, Qt.PenStyle.SolidLine)
        else:
            p.fillPath(path, QColor(t.surface_alt if self._hovered else t.drop_bg))
            pen = QPen(QColor(t.accent if self._hovered else t.border_strong), 1.35, Qt.PenStyle.DashLine)
            pen.setDashPattern([5, 4])
        p.setPen(pen)
        p.drawPath(path)
        p.end()

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._dragging = True
            self.update()

    def dragLeaveEvent(self, event):
        self._dragging = False
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self._dragging = False
        self.update()
        paths = []
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if p and os.path.isfile(p):
                if not self._allowed_exts or Path(p).suffix.lower() in self._allowed_exts:
                    paths.append(p)
        if paths:
            self.files_dropped.emit(paths)
        event.acceptProposedAction()


class FileRow(QFrame):
    """Single clean queued file row with thumbnail/badge and reorder/remove actions."""
    remove_clicked = Signal(str)
    move_up = Signal(str)
    move_down = Signal(str)

    def __init__(
        self,
        path: str,
        theme: ThemePalette,
        reorderable: bool = False,
        extra_badge: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.path = path
        self._theme = theme
        self.setObjectName("FileRow")

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 8, 8)
        lay.setSpacing(10)

        # Thumbnail or clean type icon
        thumb = QLabel()
        thumb.setFixedSize(36, 36)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ext = Path(path).suffix.lower()
        pm = None
        if ext in IMG_PREVIEW_EXTS:
            raw = QPixmap(path)
            if not raw.isNull():
                scaled = raw.scaled(72, 72, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                rounded = QPixmap(72, 72)
                rounded.fill(Qt.GlobalColor.transparent)
                p = QPainter(rounded)
                p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                cp = QPainterPath()
                cp.addRoundedRect(QRectF(0, 0, 72, 72), 14, 14)
                p.setClipPath(cp)
                ox = (scaled.width() - 72) // 2
                oy = (scaled.height() - 72) // 2
                p.drawPixmap(-ox, -oy, scaled)
                p.end()
                rounded.setDevicePixelRatio(2)
                pm = rounded
        if pm:
            thumb.setPixmap(pm)
        else:
            icon_name = "file-text" if ext == ".pdf" else ("music" if ext in {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg"} else "film")
            thumb.setPixmap(svg_pixmap(icon_name, theme.accent_2, 17, 1.9))
            thumb.setStyleSheet(f"background-color: {theme.surface}; border: 1px solid {theme.border}; border-radius: 8px;")
        lay.addWidget(thumb)

        # Name + metadata
        info = QVBoxLayout()
        info.setSpacing(2)
        name_lbl = QLabel(os.path.basename(path))
        name_lbl.setObjectName("FileName")
        name_lbl.setToolTip(path)
        info.addWidget(name_lbl)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        meta_row.setContentsMargins(0, 0, 0, 0)
        sz = format_size(os.path.getsize(path)) if os.path.exists(path) else "—"
        ext_pill = QLabel(ext.lstrip(".").upper() or "FILE")
        ext_pill.setObjectName("MetaPill")
        meta_row.addWidget(ext_pill)

        sz_lbl = QLabel(sz)
        sz_lbl.setObjectName("FileMeta")
        meta_row.addWidget(sz_lbl)

        self.badge_lbl = QLabel(extra_badge)
        self.badge_lbl.setObjectName("FileMeta")
        if not extra_badge:
            self.badge_lbl.hide()
        meta_row.addWidget(self.badge_lbl)
        meta_row.addStretch()
        info.addLayout(meta_row)
        lay.addLayout(info, 1)

        if reorderable:
            up_btn = QPushButton()
            up_btn.setObjectName("IconBtn")
            up_btn.setFixedSize(26, 26)
            up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            up_btn.setIcon(svg_icon("chevron-up", theme.text_secondary, 14))
            up_btn.clicked.connect(lambda: self.move_up.emit(self.path))
            lay.addWidget(up_btn)

            dn_btn = QPushButton()
            dn_btn.setObjectName("IconBtn")
            dn_btn.setFixedSize(26, 26)
            dn_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            dn_btn.setIcon(svg_icon("chevron-down", theme.text_secondary, 14))
            dn_btn.clicked.connect(lambda: self.move_down.emit(self.path))
            lay.addWidget(dn_btn)

        rm_btn = QPushButton()
        rm_btn.setObjectName("IconBtn")
        rm_btn.setFixedSize(26, 26)
        rm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        rm_btn.setIcon(svg_icon("x", theme.text_muted, 14))
        rm_btn.clicked.connect(lambda: self.remove_clicked.emit(self.path))
        lay.addWidget(rm_btn)

    def set_extra_badge(self, text: str):
        if text:
            self.badge_lbl.setText(f"·  {text}")
            self.badge_lbl.show()


class CleanCheckBox(QCheckBox):
    """QCheckBox with crisp custom-painted rounded box and vector checkmark."""

    def __init__(self, text: str, theme: ThemePalette, parent: QWidget | None = None):
        super().__init__(text, parent)
        self._theme = theme
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(26)

    def apply_theme(self, theme: ThemePalette):
        self._theme = theme
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self._theme
        sz = 17.0
        y = (self.height() - sz) / 2.0
        rect = QRectF(1.0, y, sz, sz)
        path = QPainterPath()
        path.addRoundedRect(rect, 5.0, 5.0)
        if self.isChecked():
            p.fillPath(path, QColor(t.accent))
            pen = QPen(QColor(t.accent_text), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            ck = QPainterPath()
            ck.moveTo(5.0, y + 8.8)
            ck.lineTo(8.1, y + 12.0)
            ck.lineTo(13.8, y + 5.6)
            p.drawPath(ck)
        else:
            p.fillPath(path, QColor(t.surface_alt))
            p.setPen(QPen(QColor(t.border_strong), 1.4))
            p.drawPath(path)

        p.setPen(QColor(t.text))
        text_rect = QRectF(sz + 10.0, 0.0, self.width() - sz - 10.0, self.height())
        p.setFont(self.font())
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        p.end()


class CleanComboBox(QComboBox):
    """QComboBox with crisp custom-painted chevron icon."""

    def __init__(self, theme: ThemePalette, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def apply_theme(self, theme: ThemePalette):
        self._theme = theme
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx = self.width() - 16.0
        cy = self.height() / 2.0
        pen = QPen(QColor(self._theme.text_muted), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        chev = QPainterPath()
        chev.moveTo(cx - 4.0, cy - 2.0)
        chev.lineTo(cx, cy + 2.2)
        chev.lineTo(cx + 4.0, cy - 2.0)
        p.drawPath(chev)
        p.end()


class GradientButton(QPushButton):
    """Crisp custom-painted gradient primary button with hover lift."""

    def __init__(self, text: str, theme: ThemePalette, parent: QWidget | None = None):
        super().__init__(text, parent)
        self._theme = theme
        self._hovered = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(42)

    def apply_theme(self, theme: ThemePalette):
        self._theme = theme
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0, 0, self.width(), self.height())
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)

        t = self._theme
        if not self.isEnabled():
            p.fillPath(path, QColor(t.surface_alt))
            p.setPen(QColor(t.border))
            p.drawPath(path)
            p.setPen(QColor(t.text_muted))
        else:
            grad = QLinearGradient(0, 0, self.width(), 0)
            if self._hovered:
                grad.setColorAt(0.0, QColor(t.accent))
                grad.setColorAt(1.0, QColor(t.accent_hover))
            else:
                grad.setColorAt(0.0, QColor(t.accent_2))
                grad.setColorAt(1.0, QColor(t.accent))
            p.fillPath(path, grad)
            p.setPen(QColor(t.accent_text))

        font = self.font()
        font.setWeight(font.Weight.Bold)
        font.setPointSizeF(10.0)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())
        p.end()


class AnimatedProgressBar(QWidget):
    """Smooth gradient capsule progress bar with animated shimmer sweep."""

    def __init__(self, theme: ThemePalette, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._value = 0.0
        self._shimmer = 0.0
        self.setFixedHeight(8)

        self._val_anim = QPropertyAnimation(self, b"valueProp", self)
        self._val_anim.setDuration(260)
        self._val_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._shimmer_anim = QPropertyAnimation(self, b"shimmerProp", self)
        self._shimmer_anim.setDuration(1400)
        self._shimmer_anim.setStartValue(-0.3)
        self._shimmer_anim.setEndValue(1.3)
        self._shimmer_anim.setLoopCount(-1)

    def apply_theme(self, theme: ThemePalette):
        self._theme = theme
        self.update()

    def get_value(self) -> float:
        return self._value

    def set_value(self, v: float):
        self._value = max(0.0, min(1.0, v))
        self.update()

    valueProp = Property(float, get_value, set_value)

    def get_shimmer(self) -> float:
        return self._shimmer

    def set_shimmer(self, v: float):
        self._shimmer = v
        self.update()

    shimmerProp = Property(float, get_shimmer, set_shimmer)

    def animate_to(self, target: float):
        self._val_anim.stop()
        self._val_anim.setStartValue(self._value)
        self._val_anim.setEndValue(max(0.0, min(1.0, target)))
        self._val_anim.start()

    def start_shimmer(self):
        if self._shimmer_anim.state() != QPropertyAnimation.State.Running:
            self._shimmer_anim.start()

    def stop_shimmer(self):
        self._shimmer_anim.stop()
        self._shimmer = -0.3
        self.update()

    def reset(self):
        self._val_anim.stop()
        self.stop_shimmer()
        self._value = 0.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        r = h / 2.0

        track_path = QPainterPath()
        track_path.addRoundedRect(QRectF(0, 0, w, h), r, r)
        p.fillPath(track_path, QColor(self._theme.surface_alt))

        fill_w = max(0.0, min(float(w), w * self._value))
        if fill_w > 1.0:
            fill_path = QPainterPath()
            fill_path.addRoundedRect(QRectF(0, 0, fill_w, h), r, r)
            grad = QLinearGradient(0, 0, w, 0)
            grad.setColorAt(0.0, QColor(self._theme.accent_2))
            grad.setColorAt(1.0, QColor(self._theme.accent))
            p.fillPath(fill_path, grad)

            # Moving highlight shimmer
            if self._shimmer_anim.state() == QPropertyAnimation.State.Running:
                p.setClipPath(fill_path)
                sx = self._shimmer * w
                sw = w * 0.28
                sh = QLinearGradient(sx - sw / 2, 0, sx + sw / 2, 0)
                sh.setColorAt(0.0, QColor(255, 255, 255, 0))
                sh.setColorAt(0.5, QColor(255, 255, 255, 95))
                sh.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.fillRect(QRectF(sx - sw / 2, 0, sw, h), sh)
        p.end()


class AnimatedToast(QFrame):
    """Floating slide-in / fade-out toast with optional action button and auto-dismiss."""

    def __init__(self, theme: ThemePalette, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("ToastFrame")
        self._theme = theme
        self._action_cb: Optional[Callable[[], None]] = None
        self.hide()

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 110 if theme.is_dark else 38))
        self.setGraphicsEffect(shadow)

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.setDuration(280)
        self._pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.dismiss)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        row = QHBoxLayout()
        row.setContentsMargins(14, 12, 10, 12)
        row.setSpacing(10)

        self.badge = QLabel()
        self.badge.setFixedSize(28, 28)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignTop)

        txt = QVBoxLayout()
        txt.setSpacing(2)
        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("ToastTitle")
        self.title_lbl.setWordWrap(True)
        self.sub_lbl = QLabel()
        self.sub_lbl.setObjectName("ToastSub")
        self.sub_lbl.setWordWrap(True)
        txt.addWidget(self.title_lbl)
        txt.addWidget(self.sub_lbl)
        row.addLayout(txt, 1)

        self.action_btn = QPushButton("Show")
        self.action_btn.setObjectName("ToastAction")
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.clicked.connect(self._on_action)
        row.addWidget(self.action_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        close_btn = QPushButton()
        close_btn.setObjectName("IconBtn")
        close_btn.setFixedSize(24, 24)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setIcon(svg_icon("x", theme.text_muted, 13))
        close_btn.clicked.connect(self.dismiss)
        row.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)

        outer.addLayout(row)

        self.bar = QFrame()
        self.bar.setFixedHeight(3)
        outer.addWidget(self.bar)
        self.setFixedWidth(364)

    def apply_theme(self, theme: ThemePalette):
        self._theme = theme
        eff = self.graphicsEffect()
        if isinstance(eff, QGraphicsDropShadowEffect):
            eff.setColor(QColor(0, 0, 0, 110 if theme.is_dark else 38))
        self.style().unpolish(self)
        self.style().polish(self)
        self.title_lbl.style().unpolish(self.title_lbl)
        self.title_lbl.style().polish(self.title_lbl)
        self.sub_lbl.style().unpolish(self.sub_lbl)
        self.sub_lbl.style().polish(self.sub_lbl)

    def show_toast(
        self,
        kind: str,  # "success", "error", "info"
        title: str,
        subtitle: str = "",
        action_label: str = "",
        action_cb: Optional[Callable[[], None]] = None,
        duration_ms: int = 5200,
    ):
        t = self._theme
        if kind == "success":
            color, soft, icon_name = t.success, t.success_soft, "check"
        elif kind == "error":
            color, soft, icon_name = t.error, t.error_soft, "alert"
        elif kind == "warning":
            color, soft, icon_name = t.warning, "rgba(251, 191, 36, 0.14)", "alert"
        else:
            color, soft, icon_name = t.accent, t.accent_soft, "sparkles"

        self.badge.setPixmap(svg_pixmap(icon_name, color, 15, 2.3))
        self.badge.setStyleSheet(f"background-color: {soft}; border-radius: 14px;")
        self.bar.setStyleSheet(
            f"background-color: {color}; border-bottom-left-radius: 12px; border-bottom-right-radius: 12px;"
        )
        self.title_lbl.setText(title)
        self.sub_lbl.setText(subtitle)
        self.sub_lbl.setVisible(bool(subtitle))

        self._action_cb = action_cb
        self.action_btn.setText(action_label)
        self.action_btn.setVisible(bool(action_label and action_cb))

        self.setFixedWidth(364)
        self.layout().activate()
        self.resize(364, max(62, self.sizeHint().height()))
        self.reposition(animate=True)
        self.show()
        self.raise_()
        self._dismiss_timer.start(duration_ms)

    def reposition(self, animate: bool = False):
        p = self.parentWidget()
        if not p:
            return
        tx = p.width() - self.width() - 22
        ty = 20
        if animate:
            self._pos_anim.stop()
            self._pos_anim.setStartValue(QPoint(tx, ty - 28))
            self._pos_anim.setEndValue(QPoint(tx, ty))
            self._pos_anim.start()
        else:
            self.move(tx, ty)

    def enterEvent(self, event):
        self._dismiss_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.isVisible():
            self._dismiss_timer.start(2200)
        super().leaveEvent(event)

    def _on_action(self):
        cb = self._action_cb
        self.dismiss()
        if cb:
            cb()

    def dismiss(self):
        self._dismiss_timer.stop()
        if not self.isVisible():
            return
        p = self.parentWidget()
        if not p:
            self.hide()
            return
        self._pos_anim.stop()
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(QPoint(p.width() + 20, self.y()))
        try:
            self._pos_anim.finished.disconnect()
        except Exception:
            pass

        def _hide_once():
            self.hide()
            try:
                self._pos_anim.finished.disconnect(_hide_once)
            except Exception:
                pass

        self._pos_anim.finished.connect(_hide_once)
        self._pos_anim.start()
