"""Path resolution utilities for Scrcpy Ultra Launcher.

Strictly separates:
1. Bundled static resources (icon.ico, assets/*) -> sys._MEIPASS when frozen
2. External sibling resources (internal/, tools/, config.json) -> EXE directory

CRITICAL INVARIANT:
The `internal/` directory belongs exclusively to the official scrcpy-win64 package.
This launcher ONLY performs read-only lookups and invocations against `internal/`.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def get_base_dir() -> Path:
    """Return the directory containing external sibling files (internal/, tools/, config.json)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    # core/paths.py -> project root
    return Path(__file__).resolve().parent.parent


def get_resource_dir() -> Path:
    """Return the directory containing bundled static resources (icon.ico, assets/)."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_path(relative_path: str = "") -> Path:
    """Resolve a static resource bundled with the application."""
    base = get_resource_dir()
    if relative_path:
        return base / relative_path
    return base


class AppPaths:
    """Read-only path resolver for launcher runtime dependencies."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir: Path = (base_dir or get_base_dir()).resolve()
        self.resource_dir: Path = get_resource_dir()

    @property
    def internal_dir(self) -> Path:
        """Official scrcpy-win64 directory (STRICTLY READ-ONLY)."""
        return self.base_dir / "internal"

    @property
    def tools_dir(self) -> Path:
        """Auxiliary tools directory (e.g., AltSnap)."""
        primary = self.base_dir / "tools"
        if primary.is_dir():
            return primary
        legacy = self.internal_dir / "tools"
        if legacy.is_dir():
            return legacy
        return primary

    @property
    def config_path(self) -> Path:
        """User configuration file in launcher root directory."""
        return self.base_dir / "config.json"

    def locate_scrcpy(self) -> Path:
        """Locate the official scrcpy core executable (never the root launcher scrcpy.exe)."""
        candidates = [
            self.internal_dir / "scrcpy.exe",
            self.internal_dir / "scrcpy-core.exe",
            self.base_dir / "scrcpy-core.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return self.internal_dir / "scrcpy.exe"

    def locate_adb(self) -> str:
        """Locate adb executable with priority: internal/adb.exe -> root adb.exe -> PATH."""
        candidates = [
            self.internal_dir / "adb.exe",
            self.base_dir / "adb.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
        return "adb"

    def locate_altsnap(self) -> Path:
        """Locate tools/AltSnap.exe if present."""
        return self.tools_dir / "AltSnap.exe"

    def locate_icon(self) -> Path | None:
        """Locate bundled application icon (preferring .ico, falling back to PNG)."""
        for rel in ("icon.ico", "assets/icon.png", "icon.png"):
            res = self.resource_dir / rel
            if res.is_file():
                return res
            ext = self.base_dir / rel
            if ext.is_file():
                return ext
        return None

    def locate_logo_png(self) -> Path | None:
        """Locate bundled PNG logo for UI display."""
        for rel in ("assets/icon.png", "icon.png", "icon.ico"):
            res = self.resource_dir / rel
            if res.is_file():
                return res
            ext = self.base_dir / rel
            if ext.is_file():
                return ext
        return None

    def detect_scrcpy_version(self) -> tuple[bool, str]:
        """Read-only version check by invoking `scrcpy.exe --version`."""
        scrcpy_exe = self.locate_scrcpy()
        if not scrcpy_exe.is_file():
            return False, ""
        try:
            result = subprocess.run(
                [str(scrcpy_exe), "--version"],
                cwd=str(scrcpy_exe.parent),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                creationflags=CREATE_NO_WINDOW,
            )
            output = (result.stdout or result.stderr or "").strip()
            if output:
                first_line = output.splitlines()[0].strip()
                # Strip trailing URL like "<https://github.com/Genymobile/scrcpy>"
                if "<" in first_line:
                    first_line = first_line.split("<", 1)[0].strip()
                return True, first_line
            return True, "Unknown"
        except Exception:
            return True, "Unknown"

    def detect_adb_status(self) -> tuple[bool, str]:
        """Read-only check for ADB availability and path."""
        adb = self.locate_adb()
        if adb != "adb":
            return Path(adb).is_file(), adb
        # Check PATH
        try:
            result = subprocess.run(
                ["adb", "version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=3,
                creationflags=CREATE_NO_WINDOW,
            )
            if result.returncode == 0:
                first = (result.stdout or "").strip().splitlines()[0] if result.stdout else "adb (PATH)"
                return True, first
        except Exception:
            pass
        return False, adb
