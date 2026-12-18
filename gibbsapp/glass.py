"""Look & feel.

macOS: the window background is Apple's Liquid Glass material
(``NSGlassEffectView``, macOS 26+), falling back to the vibrancy material
(``NSVisualEffectView``) on older systems; the Qt widgets on top use
translucent, rounded "glass" cards and capsule buttons.  Needs ``pyobjc``;
without it (or with ``GIBBSAPP_NO_GLASS=1``) an opaque look is used.

Linux: the same layout with an opaque frosted-light palette.
"""
from __future__ import annotations

import os
import sys

IS_MAC = sys.platform == "darwin"

ACCENT = "#0A84FF"


def stylesheet(translucent: bool) -> str:
    window_bg = "transparent" if translucent else (
        "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #eef2f8, stop:1 #e3e9f2)")
    card = "rgba(255,255,255,0.55)" if translucent else "rgba(255,255,255,0.92)"
    font = '".AppleSystemUIFont", "SF Pro Text"' if IS_MAC else '"Inter", "Cantarell", "Noto Sans", "DejaVu Sans"'
    return f"""
    QMainWindow, #central {{ background: {window_bg}; }}
    * {{ font-family: {font}; font-size: 13px; color: #1d1d1f; }}
    #card {{
        background: {card};
        border: 1px solid rgba(255,255,255,0.75);
        border-radius: 16px;
    }}
    QToolBar {{ background: transparent; border: none; spacing: 6px; padding: 6px 10px; }}
    QToolButton {{
        background: rgba(255,255,255,0.6); border: 1px solid rgba(0,0,0,0.08);
        border-radius: 15px; padding: 5px 14px; min-height: 20px;
    }}
    QToolButton:hover {{ background: rgba(255,255,255,0.85); }}
    QToolButton:pressed {{ background: rgba(220,226,236,0.9); }}
    QToolButton#primary {{ background: {ACCENT}; color: white; border: none; font-weight: 600; }}
    QToolButton#primary:hover {{ background: #3a9bff; }}
    QToolButton:checked {{ background: rgba(10,132,255,0.18); border: 1px solid rgba(10,132,255,0.45); }}
    QPushButton {{
        background: rgba(255,255,255,0.7); border: 1px solid rgba(0,0,0,0.10);
        border-radius: 13px; padding: 4px 14px;
    }}
    QPushButton:hover {{ background: white; }}
    QTabWidget::pane {{ border: none; background: transparent; }}
    QTabBar::tab {{
        background: rgba(255,255,255,0.45); border: 1px solid rgba(0,0,0,0.06);
        border-radius: 12px; padding: 5px 14px; margin: 3px 2px;
    }}
    QTabBar::tab:selected {{ background: white; border: 1px solid rgba(10,132,255,0.45); color: {ACCENT}; }}
    QTableWidget {{
        background: rgba(255,255,255,0.85); border: none; border-radius: 12px;
        gridline-color: rgba(0,0,0,0.08); selection-background-color: rgba(10,132,255,0.22);
        selection-color: #1d1d1f;
    }}
    QHeaderView::section {{
        background: rgba(245,247,250,0.9); border: none; border-right: 1px solid rgba(0,0,0,0.06);
        border-bottom: 1px solid rgba(0,0,0,0.06); padding: 3px; color: #6e6e73;
    }}
    QTableCornerButton::section {{ background: rgba(245,247,250,0.9); border: none; }}
    QPlainTextEdit {{
        background: rgba(255,255,255,0.85); border: none; border-radius: 12px; padding: 6px;
        font-family: "SF Mono", "Menlo", "DejaVu Sans Mono", monospace; font-size: 12px;
    }}
    QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {{
        background: rgba(255,255,255,0.85); border: 1px solid rgba(0,0,0,0.10);
        border-radius: 8px; padding: 3px 6px;
    }}
    QStatusBar {{ background: transparent; color: #6e6e73; }}
    #banner {{ background: rgba(255,159,10,0.18); border: 1px solid rgba(255,159,10,0.5);
              border-radius: 10px; padding: 6px 10px; }}
    QSplitter::handle {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle {{ background: rgba(0,0,0,0.22); border-radius: 4px; min-height: 24px; min-width: 24px; }}
    QScrollBar::handle:hover {{ background: rgba(0,0,0,0.38); }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    """


def apply_native_glass(window) -> bool:
    """Put Liquid Glass (or vibrancy) behind the Qt content of *window* on macOS."""
    if not IS_MAC or os.environ.get("GIBBSAPP_NO_GLASS"):
        return False
    try:
        import objc  # noqa: F401
        from AppKit import (NSView, NSViewHeightSizable, NSViewWidthSizable,
                            NSWindowStyleMaskFullSizeContentView)
        import AppKit
    except Exception:
        return False
    try:
        qt_view = objc.objc_object(c_void_p=int(window.winId()))
        ns_window = qt_view.window()
        if ns_window is None:
            return False
        ns_window.setTitlebarAppearsTransparent_(True)
        ns_window.setStyleMask_(ns_window.styleMask() | NSWindowStyleMaskFullSizeContentView)
        ns_window.setOpaque_(False)
        ns_window.setBackgroundColor_(AppKit.NSColor.clearColor())
        frame = ns_window.contentView().frame()
        container = NSView.alloc().initWithFrame_(frame)
        glass_cls = getattr(AppKit, "NSGlassEffectView", None)     # macOS 26 Liquid Glass
        if glass_cls is not None:
            effect = glass_cls.alloc().initWithFrame_(frame)
            try:
                effect.setCornerRadius_(0)
            except Exception:
                pass
        else:
            effect = AppKit.NSVisualEffectView.alloc().initWithFrame_(frame)
            effect.setMaterial_(AppKit.NSVisualEffectMaterialUnderWindowBackground)
            effect.setBlendingMode_(AppKit.NSVisualEffectBlendingModeBehindWindow)
            effect.setState_(AppKit.NSVisualEffectStateActive)
        for v in (effect, qt_view):
            v.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
        ns_window.setContentView_(container)
        container.addSubview_(effect)
        qt_view.setFrame_(container.bounds())
        container.addSubview_(qt_view)
        return True
    except Exception:
        return False
