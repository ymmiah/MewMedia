"""Player packs and themes: the central design choices.

A pack is data, not code. New packs arrive by updating this
section only, without touching playback or the window logic.
The stylesheet is the single source of truth for the look:
Midnight Line, dark glass, violet accent, large text, rounded
everything, no hard white, no candy colours.
"""
from __future__ import annotations

PACKS = {
    "cinema": {
        "name": "Cinema",
        "description": "Library and tracks, big picture",
        "library": True, "right_panel": True, "tools": True,
        "control_size": "large",
    },
    "minimal": {
        "name": "Minimal",
        "description": "Video only, controls fade",
        "library": False, "right_panel": False, "tools": False,
        "control_size": "small",
    },
    "pro": {
        "name": "Pro Studio",
        "description": "Equaliser, tools, chapters, convert",
        "library": True, "right_panel": True, "tools": True,
        "control_size": "large",
    },
    "large": {
        "name": "Large and Simple",
        "description": "Big buttons, large subtitles",
        "library": False, "right_panel": False, "tools": False,
        "control_size": "extra-large",
    },
}

THEMES = {
    "midnight": {
        "name": "Midnight", "bg": "#0a0e1a", "panel": "#121828",
        "panel2": "#1a2138", "card": "#161e33", "text": "#f3f4f6",
        "dim": "rgba(243,244,246,0.66)", "border": "rgba(167,139,250,0.30)",
        "glass": "rgba(13,17,30,0.78)",
    },
    "cloud": {
        "name": "Cloud", "bg": "#e6e9f1", "panel": "#eef0f6",
        "panel2": "#e2e6f0", "card": "#e9ecf4", "text": "#171c2a",
        "dim": "rgba(23,28,42,0.66)", "border": "rgba(109,40,217,0.32)",
        "glass": "rgba(238,240,246,0.88)",
    },
    "violet": {
        "name": "Violet", "bg": "#170f2e", "panel": "#201540",
        "panel2": "#2a1b52", "card": "#251848", "text": "#f5f0ff",
        "dim": "rgba(245,240,255,0.70)", "border": "rgba(196,181,253,0.42)",
        "glass": "rgba(26,16,52,0.80)",
    },
}

CONTROL_SIZES = {"small": 46, "large": 60, "extra-large": 80}
EQ_PRESETS = ["Flat", "Cinema", "Music", "Speech", "Bass", "Treble"]


def stylesheet(theme: str, accent: str, control_size: str) -> str:
    t = THEMES.get(theme, THEMES["midnight"])
    btn = CONTROL_SIZES.get(control_size, 60)
    font = 16 if control_size != "extra-large" else 19
    return f"""
    QMainWindow, QWidget {{ background: {t['bg']}; color: {t['text']};
        font-size: {font}px; }}
    QFrame#panel {{ background: {t['panel']}; border: 1px solid {t['border']};
        border-radius: 26px; }}
    QFrame#card {{ background: {t['card']}; border: 1px solid {t['border']};
        border-radius: 22px; }}
    QFrame#glass {{ background: {t['glass']}; border: 1px solid {t['border']};
        border-radius: 30px; }}
    QFrame#automoto {{ background: rgba(109,40,217,0.20);
        border: 1px solid {t['border']}; border-radius: 22px; }}
    QLabel {{ background: transparent; }}
    QLabel#dim {{ color: {t['dim']}; }}
    QLabel#section {{ color: {t['dim']}; font-size: 13px; font-weight: 700; }}
    QLabel#title {{ font-size: 42px; font-weight: 800; color: #f8f9fc;
        background: transparent; }}
    QLabel#overlay-dim {{ font-size: 19px; color: rgba(248,249,252,0.88);
        background: transparent; }}
    QLabel#heading {{ font-size: 27px; font-weight: 800; }}
    QLabel#card-heading {{ font-size: 20px; font-weight: 750; }}
    QLabel#thumb {{ border-radius: 14px; background: {t['panel2']}; }}
    QPushButton {{ background: {t['panel2']}; color: {t['text']};
        border: 1px solid {t['border']}; border-radius: 24px;
        padding: 12px 22px; min-height: {btn - 24}px; font-weight: 650; }}
    QPushButton:hover {{ border-color: {accent}; }}
    QPushButton:disabled {{ color: {t['dim']}; }}
    QPushButton#primary {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {accent}, stop:1 #6d28d9);
        color: #f8f9fc; font-weight: 800; border: none;
        min-height: {btn}px; border-radius: {btn // 2}px; font-size: 19px; }}
    QPushButton#play {{ background: {accent};
        color: #f8f9fc; border: none; min-width: {btn + 14}px;
        min-height: {btn + 14}px; border-radius: 30px;
        font-size: 26px; font-weight: 800; }}
    QPushButton#round {{ background: rgba(13,17,30,0.62); color: #f8f9fc;
        border: 1px solid rgba(243,244,246,0.35);
        min-width: {btn}px; min-height: {btn}px;
        border-radius: {btn // 2}px; padding: 0; font-size: 17px; }}
    QPushButton#chip {{ background: rgba(13,17,30,0.66); color: #f8f9fc;
        border: 1px solid rgba(243,244,246,0.35); border-radius: 20px;
        padding: 10px 20px; min-height: 24px; font-weight: 700; }}
    QPushButton#bigplay {{ background: rgba(13,17,30,0.58); color: #f8f9fc;
        border: 2px solid rgba(243,244,246,0.55); border-radius: 58px;
        min-width: 124px; min-height: 124px; font-size: 44px; padding: 0 0 0 10px; }}
    QPushButton#open-row {{ background: transparent; border: none;
        text-align: left; padding: 8px 4px; min-height: 30px; }}
    QPushButton#open-row:hover {{ color: {accent}; }}
    QListWidget {{ background: transparent; border: none; padding: 2px;
        outline: none; }}
    QListWidget::item {{ padding: 6px; border-radius: 16px; margin: 3px 0; }}
    QListWidget::item:selected {{ background: rgba(109,40,217,0.28);
        border: 1px solid {t['border']}; color: {t['text']}; }}
    QListWidget::item:hover {{ background: {t['panel2']}; }}
    QSlider {{ background: transparent; }}
    QSlider::groove:horizontal {{ height: 10px; border-radius: 5px;
        background: rgba(160,168,200,0.38); }}
    QSlider::sub-page:horizontal {{ background: qlineargradient(x1:0, y1:0,
        x2:1, y2:0, stop:0 {accent}, stop:1 #c4b5fd); border-radius: 5px; }}
    QSlider::handle:horizontal {{ width: 26px; height: 26px; margin: -8px 0;
        border-radius: 13px; background: #f8f9fc;
        border: 2px solid {accent}; }}
    QComboBox, QLineEdit {{ background: {t['panel2']}; color: {t['text']};
        border: 1px solid {t['border']}; border-radius: 20px;
        padding: 10px 18px; min-height: 26px; }}
    QComboBox::drop-down {{ border: none; width: 28px; }}
    QComboBox QAbstractItemView {{ background: {t['panel2']};
        color: {t['text']}; border: 1px solid {t['border']};
        border-radius: 14px; selection-background-color: {accent}; }}
    QLineEdit {{ padding: 13px 20px; }}
    QMenuBar {{ background: {t['panel']}; color: {t['text']};
        padding: 8px 14px; spacing: 10px; font-size: 17px;
        border-bottom: 1px solid {t['border']}; }}
    QMenuBar::item {{ padding: 7px 16px; border-radius: 24px;
        background: transparent; }}
    QMenuBar::item:selected {{ background: {accent}; color: #f8f9fc; }}
    QMenu {{ background: {t['panel2']}; color: {t['text']};
        border: 1px solid {t['border']}; border-radius: 16px; padding: 8px; }}
    QMenu::item {{ padding: 9px 22px; border-radius: 10px; }}
    QMenu::item:selected {{ background: {accent}; color: #f8f9fc; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; }}
    QScrollBar::handle:vertical {{ background: {t['border']};
        border-radius: 5px; min-height: 40px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0; }}
    QToolTip {{ background: {t['panel2']}; color: {t['text']};
        border: 1px solid {t['border']}; border-radius: 10px;
        padding: 8px 12px; }}
    """
