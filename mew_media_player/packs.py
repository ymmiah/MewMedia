"""Player packs and themes: the central design choices.

A pack is data, not code. New packs arrive by updating this
section only, without touching playback or the window logic.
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
        "name": "Midnight", "bg": "#0d1117", "panel": "#151b2c",
        "panel2": "#1b2236", "text": "#f3f4f6",
        "dim": "rgba(243,244,246,0.68)", "border": "rgba(167,139,250,0.38)",
    },
    "cloud": {
        "name": "Cloud", "bg": "#eef0f4", "panel": "#f8f9fb",
        "panel2": "#ffffff", "text": "#171c2a",
        "dim": "rgba(23,28,42,0.66)", "border": "rgba(109,40,217,0.35)",
    },
    "violet": {
        "name": "Violet", "bg": "#1c1233", "panel": "#241845",
        "panel2": "#2d1d55", "text": "#f5f0ff",
        "dim": "rgba(245,240,255,0.70)", "border": "rgba(196,181,253,0.45)",
    },
}

CONTROL_SIZES = {"small": 44, "large": 58, "extra-large": 76}
EQ_PRESETS = ["Flat", "Cinema", "Music", "Speech", "Bass", "Treble"]


def stylesheet(theme: str, accent: str, control_size: str) -> str:
    t = THEMES.get(theme, THEMES["midnight"])
    btn = CONTROL_SIZES.get(control_size, 58)
    font = 15 if control_size != "extra-large" else 18
    return f"""
    QMainWindow, QWidget {{ background: {t['bg']}; color: {t['text']};
        font-size: {font}px; }}
    QFrame#panel {{ background: {t['panel']}; border: 1px solid {t['border']};
        border-radius: 18px; }}
    QLabel#dim {{ color: {t['dim']}; }}
    QLabel#title {{ font-size: 30px; font-weight: 700; }}
    QLabel#heading {{ font-size: 19px; font-weight: 700; }}
    QPushButton {{ background: {t['panel2']}; color: {t['text']};
        border: 1px solid {t['border']}; border-radius: 999px;
        padding: 10px 20px; min-height: {btn - 20}px; }}
    QPushButton:hover {{ border-color: {accent}; }}
    QPushButton#primary {{ background: {accent}; color: white;
        font-weight: 700; border: none; min-width: {btn}px;
        min-height: {btn}px; border-radius: {btn // 2}px; font-size: 20px; }}
    QPushButton#round {{ min-width: {btn}px; min-height: {btn}px;
        border-radius: {btn // 2}px; padding: 0; }}
    QListWidget {{ background: {t['panel']}; border: 1px solid {t['border']};
        border-radius: 14px; padding: 6px; }}
    QListWidget::item {{ padding: 10px; border-radius: 10px; }}
    QListWidget::item:selected {{ background: {accent}; color: white; }}
    QSlider::groove:horizontal {{ height: 10px; border-radius: 5px;
        background: rgba(128,128,160,0.35); }}
    QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 5px; }}
    QSlider::handle:horizontal {{ width: 24px; height: 24px; margin: -7px 0;
        border-radius: 12px; background: white; }}
    QComboBox, QLineEdit {{ background: {t['panel2']}; color: {t['text']};
        border: 1px solid {t['border']}; border-radius: 999px; padding: 8px 16px; }}
    QMenuBar, QMenu {{ background: {t['panel']}; color: {t['text']}; }}
    QMenu::item:selected {{ background: {accent}; color: white; }}
    """
