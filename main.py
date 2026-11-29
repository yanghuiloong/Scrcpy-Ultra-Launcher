"""Scrcpy Ultra Launcher — PySide6 + PySide6-Fluent-Widgets desktop entrypoint.

Responsibilities:
1. Windows AppUserModelID registration (for crisp taskbar grouping & icon)
2. High-DPI fractional scaling policy initialization
3. Application font & global crash fallback hook
4. Launching MainWindow cleanly
"""

from __future__ import annotations

import ctypes
import sys
import traceback

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox


def _configure_windows_app_id() -> None:
    """Register explicit Windows AppUserModelID before creating any window."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "ScrcpyUltraLauncher.GUI.2.0"
        )
    except Exception:
        pass


def _install_exception_hook() -> None:
    """Display unexpected fatal errors cleanly even when packaged with console=False."""
    default_hook = sys.excepthook

    def _handle_exception(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            default_hook(exc_type, exc_value, exc_tb)
            return
        details = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            sys.stderr.write(details)
        except Exception:
            pass
        app = QApplication.instance()
        if app is not None:
            QMessageBox.critical(
                None,
                "Scrcpy Ultra Launcher — Unexpected Error",
                f"{exc_type.__name__}: {exc_value}\n\n{details[-1200:]}",
            )

    sys.excepthook = _handle_exception


def main() -> int:
    """Initialize Qt runtime and launch the FluentWindow main interface."""
    _configure_windows_app_id()

    # Crisp vector rendering across 100% / 125% / 150% / 175% / 200% Windows DPI scales
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Scrcpy Ultra Launcher")
    app.setOrganizationName("ScrcpyUltraLauncher")

    # Modern sans-serif fallback chain (Segoe UI Variable on Win11 / Microsoft YaHei UI on Win10)
    font = QFont("Microsoft YaHei UI", 10)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(font)

    _install_exception_hook()

    from ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
