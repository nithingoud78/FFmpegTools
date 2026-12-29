"""Obsidian Minimal Dark & Crisp Light themes for FileMorph."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    name: str
    is_dark: bool
    bg: str
    sidebar: str
    surface: str
    surface_alt: str
    hover: str
    border: str
    border_strong: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_2: str
    accent_hover: str
    accent_soft: str
    accent_text: str
    success: str
    success_soft: str
    error: str
    error_soft: str
    warning: str
    drop_bg: str
    toast_bg: str
    scroll_thumb: str


DARK = ThemePalette(
    name="dark",
    is_dark=True,
    bg="#000000",
    sidebar="#000000",
    surface="#0A0A0A",
    surface_alt="#121212",
    hover="#1C1C1C",
    border="#1F1F1F",
    border_strong="#2E2E2E",
    text="#F5F5F5",
    text_secondary="#A1A1AA",
    text_muted="#71717A",
    accent="#A855F7",
    accent_2="#7C3AED",
    accent_hover="#C084FC",
    accent_soft="rgba(168, 85, 247, 0.14)",
    accent_text="#FFFFFF",
    success="#34D399",
    success_soft="rgba(52, 211, 153, 0.13)",
    error="#FB7185",
    error_soft="rgba(251, 113, 133, 0.14)",
    warning="#FBBF24",
    drop_bg="#050505",
    toast_bg="#0E0E0E",
    scroll_thumb="#262626",
)

LIGHT = ThemePalette(
    name="light",
    is_dark=False,
    bg="#F6F7FA",
    sidebar="#FFFFFF",
    surface="#FFFFFF",
    surface_alt="#F1F5F9",
    hover="#EBF0F6",
    border="#E2E8F0",
    border_strong="#CBD5E1",
    text="#0F172A",
    text_secondary="#475569",
    text_muted="#94A3B8",
    accent="#7C3AED",
    accent_2="#6D28D9",
    accent_hover="#9333EA",
    accent_soft="rgba(124, 58, 237, 0.10)",
    accent_text="#FFFFFF",
    success="#059669",
    success_soft="rgba(5, 150, 105, 0.10)",
    error="#E11D48",
    error_soft="rgba(225, 29, 72, 0.10)",
    warning="#D97706",
    drop_bg="#F8FAFC",
    toast_bg="#FFFFFF",
    scroll_thumb="#CBD5E1",
)


def build_stylesheet(t: ThemePalette) -> str:
    return f"""
    QWidget {{
        font-family: "Segoe UI Variable", "Segoe UI", "Inter", sans-serif;
        color: {t.text};
        outline: none;
    }}
    QMainWindow, #RootWidget {{
        background-color: {t.bg};
    }}
    #Sidebar {{
        background-color: {t.sidebar};
        border-right: 1px solid {t.border};
    }}
    #BrandTitle {{
        font-size: 16px;
        font-weight: 700;
        color: {t.text};
        letter-spacing: -0.3px;
    }}
    #BrandSub {{
        font-size: 10.5px;
        font-weight: 500;
        color: {t.text_muted};
    }}
    #SectionLabel {{
        font-size: 9.5px;
        font-weight: 700;
        letter-spacing: 1.0px;
        color: {t.text_muted};
        padding-left: 10px;
        padding-top: 5px;
        padding-bottom: 1px;
    }}
    QPushButton#NavBtn {{
        background: transparent;
        border: none;
        border-radius: 7px;
        text-align: left;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 500;
        color: {t.text_secondary};
    }}
    QPushButton#NavBtn:hover {{
        background-color: {t.hover};
        color: {t.text};
    }}
    QPushButton#NavBtn[active="true"] {{
        background-color: {t.accent_soft};
        color: {t.accent};
        font-weight: 600;
        border-left: 2.5px solid {t.accent};
        border-top-left-radius: 3px;
        border-bottom-left-radius: 3px;
    }}
    #SidebarFooter {{
        border-top: 1px solid {t.border};
        background: transparent;
    }}
    #EngineLabel {{
        font-size: 11px;
        color: {t.text_muted};
    }}
    QPushButton#IconBtn {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 4px;
    }}
    QPushButton#IconBtn:hover {{
        background-color: {t.hover};
        border-color: {t.border};
    }}
    #MainCanvas {{
        background-color: {t.bg};
    }}
    #PageTitle {{
        font-size: 24px;
        font-weight: 700;
        color: {t.text};
        letter-spacing: -0.4px;
    }}
    #PageDesc {{
        font-size: 13px;
        color: {t.text_secondary};
    }}
    #Card {{
        background-color: {t.surface};
        border: 1px solid {t.border};
        border-radius: 14px;
    }}
    #DropZone {{
        background-color: transparent;
        border: none;
    }}
    #DropTitle {{
        font-size: 14px;
        font-weight: 600;
        color: {t.text};
    }}
    #DropSub {{
        font-size: 12px;
        color: {t.text_muted};
    }}
    #FileRow {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 10px;
    }}
    #FileRow:hover {{
        border-color: {t.border_strong};
    }}
    #FileName {{
        font-size: 12.5px;
        font-weight: 600;
        color: {t.text};
    }}
    #FileMeta {{
        font-size: 11px;
        color: {t.text_muted};
    }}
    #MetaPill {{
        background-color: {t.surface};
        border: 1px solid {t.border};
        border-radius: 6px;
        padding: 1px 6px;
        font-size: 10.5px;
        font-weight: 600;
        color: {t.text_secondary};
    }}
    #OptLabel {{
        font-size: 11.5px;
        font-weight: 600;
        color: {t.text_secondary};
    }}
    #HintText {{
        font-size: 11.5px;
        color: {t.text_muted};
    }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 9px;
        padding: 7px 11px;
        font-size: 12.5px;
        color: {t.text};
        min-height: 20px;
        selection-background-color: {t.accent};
        selection-color: {t.accent_text};
    }}
    QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
        border-color: {t.border_strong};
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1.5px solid {t.accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {t.surface};
        border: 1px solid {t.border_strong};
        border-radius: 8px;
        padding: 4px;
        selection-background-color: {t.accent_soft};
        selection-color: {t.accent};
        color: {t.text};
        outline: none;
    }}
    QSpinBox::up-button, QSpinBox::down-button,
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
        border: none;
        width: 18px;
        background: transparent;
    }}
    QCheckBox {{
        font-size: 12.5px;
        color: {t.text};
        spacing: 8px;
    }}
    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 5px;
        border: 1.5px solid {t.border_strong};
        background-color: {t.surface_alt};
    }}
    QCheckBox::indicator:hover {{
        border-color: {t.accent};
    }}
    QCheckBox::indicator:checked {{
        background-color: {t.accent};
        border-color: {t.accent};
    }}
    QSlider::groove:horizontal {{
        height: 5px;
        border-radius: 2.5px;
        background-color: {t.border_strong};
    }}
    QSlider::sub-page:horizontal {{
        height: 5px;
        border-radius: 2.5px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t.accent_2}, stop:1 {t.accent});
    }}
    QSlider::handle:horizontal {{
        width: 16px;
        height: 16px;
        margin: -5.5px 0;
        border-radius: 8px;
        background-color: #FFFFFF;
        border: 2px solid {t.accent};
    }}
    QSlider::handle:horizontal:hover {{
        width: 18px;
        height: 18px;
        margin: -6.5px 0;
        border-radius: 9px;
    }}
    QPushButton#PrimaryBtn {{
        background-color: {t.accent};
        color: {t.accent_text};
        border: none;
        border-radius: 10px;
        padding: 10px 24px;
        font-size: 13px;
        font-weight: 700;
        min-height: 22px;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {t.accent_hover};
    }}
    QPushButton#PrimaryBtn:disabled {{
        background-color: {t.surface_alt};
        color: {t.text_muted};
        border: 1px solid {t.border};
    }}
    QPushButton#SecondaryBtn {{
        background-color: {t.surface_alt};
        color: {t.text_secondary};
        border: 1px solid {t.border};
        border-radius: 10px;
        padding: 9px 16px;
        font-size: 12.5px;
        font-weight: 600;
        min-height: 22px;
    }}
    QPushButton#SecondaryBtn:hover {{
        background-color: {t.hover};
        color: {t.text};
        border-color: {t.border_strong};
    }}
    QPushButton#GhostBtn {{
        background: transparent;
        color: {t.text_secondary};
        border: 1px solid {t.border};
        border-radius: 8px;
        padding: 5px 12px;
        font-size: 11.5px;
        font-weight: 600;
    }}
    QPushButton#GhostBtn:hover {{
        background-color: {t.hover};
        color: {t.text};
    }}
    #ProgressCard {{
        background-color: {t.surface};
        border: 1px solid {t.border};
        border-radius: 12px;
    }}
    #ProgressLabel {{
        font-size: 12px;
        font-weight: 600;
        color: {t.text};
    }}
    #ProgressPct {{
        font-size: 12px;
        font-weight: 700;
        color: {t.accent};
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 2px 0;
    }}
    QScrollBar::handle:vertical {{
        background: {t.scroll_thumb};
        border-radius: 3.5px;
        min-height: 28px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0;
    }}
    #ToastFrame {{
        background-color: {t.toast_bg};
        border: 1px solid {t.border_strong};
        border-radius: 12px;
    }}
    #ToastTitle {{
        font-size: 12.5px;
        font-weight: 700;
        color: {t.text};
    }}
    #ToastSub {{
        font-size: 11.5px;
        color: {t.text_secondary};
    }}
    QPushButton#ToastAction {{
        background-color: {t.accent_soft};
        color: {t.accent};
        border: none;
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 700;
    }}
    QPushButton#ToastAction:hover {{
        background-color: {t.hover};
    }}
    """
