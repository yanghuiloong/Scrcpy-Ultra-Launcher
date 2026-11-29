"""AltSnap auxiliary window-dragging tool lifecycle management.

Silently degrades when tools/AltSnap.exe or psutil is unavailable.
Always cleans up any AltSnap instance started by this launcher on exit.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from core.paths import CREATE_NO_WINDOW, AppPaths

try:
    import psutil

    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False


class AltSnapManager:
    """Manages silent launch and clean shutdown of tools/AltSnap.exe."""

    EXE_NAME = "AltSnap.exe"

    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths
        self._process: subprocess.Popen | None = None

    @property
    def exe_path(self) -> Path:
        return self._paths.locate_altsnap()

    def is_available(self) -> bool:
        """Return True if AltSnap.exe exists in tools/."""
        return self.exe_path.is_file()

    def is_process_running(self) -> bool:
        """Return True if our child or any external AltSnap.exe is active."""
        if self._process is not None and self._process.poll() is None:
            return True
        if not PSUTIL_AVAILABLE:
            return False
        try:
            target = self.EXE_NAME.lower()
            for proc in psutil.process_iter(["name"]):
                name = proc.info.get("name")
                if name and name.lower() == target:
                    return True
        except Exception:
            pass
        return False

    def ensure_running(self) -> tuple[bool, str]:
        """Ensure AltSnap is running silently (-h). Returns (ok_or_running, status_code)."""
        if not self.is_available():
            return False, "missing"

        if self._process is not None and self._process.poll() is None:
            return True, "already_running"

        if self.is_process_running():
            return True, "already_running"

        try:
            # cwd must be tools_dir so AltSnap finds hooks.dll and AltSnap.ini
            self._process = subprocess.Popen(
                [str(self.exe_path), "-h"],
                cwd=str(self.exe_path.parent),
                creationflags=CREATE_NO_WINDOW,
            )
            return True, "started"
        except Exception:
            self._process = None
            return False, "failed"

    def stop(self) -> bool:
        """Stop only the AltSnap process launched by this launcher."""
        proc = self._process
        if proc is None:
            return False

        self._process = None
        if proc.poll() is not None:
            return True

        try:
            proc.terminate()
            proc.wait(timeout=2)
            return True
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=1)
            except Exception:
                pass
            return True
