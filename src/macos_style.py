# src/macos_style.py
from __future__ import annotations

import sys
from PySide6 import QtCore, QtGui, QtWidgets


def apply_macos_app_style(app: QtWidgets.QApplication) -> None:
    """Best-effort native macOS feel (no heavy stylesheet)."""
    if sys.platform != "darwin":
        return

    # Prefer native style (usually already on mac, but explicit is fine)
    style = QtWidgets.QStyleFactory.create("macOS")
    if style is not None:
        app.setStyle(style)

    # Common mac behaviors
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontShowIconsInMenus, True)

    # Use system font; bump to mac-default-ish size
    f = app.font()
    # Qt already maps to SF on mac, but ensure sizing is comfortable
    if f.pointSize() < 13:
        f.setPointSize(13)
        app.setFont(f)

    # Slightly nicer dialog text rendering
    app.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)