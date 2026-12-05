"""Scrcpy CLI argument builder, async process runner, and live log/FPS parser.

Always consumes stdout/stderr in a background QThread (even when launcher is hidden
in pure mirror mode) to eliminate OS pipe buffer deadlocks.
Strictly executes internal/scrcpy.exe in read-only mode with cwd=internal/.
"""

from __future__ import annotations

import re
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from core.config import AppConfig, codec_to_cli
from core.paths import CREATE_NO_WINDOW

RES_NUM_RE = re.compile(r"\((\d+)\)")
FPS_LINE_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*fps\b", re.IGNORECASE)
TEXTURE_SIZE_RE = re.compile(
    r"\b(?:New\s+)?Texture(?:\s*\([^)]*\))?\s*:\s*(\d+)\s*x\s*(\d+)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LaunchSpec:
    """Immutable launch specification for a single scrcpy session."""

    scrcpy_exe: Path
    device_serial: str
    device_display_name: str
    command: list[str]
    cwd: Path
    profile_summary: str


def build_scrcpy_command(
    scrcpy_exe: Path,
    device_serial: str,
    config: AppConfig,
    screen_width: int = 1920,
    restore_rect: tuple[int | None, int | None, int | None, int | None] | None = None,
) -> list[str]:
    """Assemble the exact official scrcpy CLI command from AppConfig."""
    command: list[str] = [str(scrcpy_exe), "-s", device_serial]

    # Resolution (-m)
    if config.resolution != "Native":
        res_match = RES_NUM_RE.search(config.resolution)
        if res_match:
            command.extend(["-m", res_match.group(1)])

    # Max FPS
    fps_num = config.fps.replace(" fps", "").strip()
    if fps_num.isdigit():
        command.append(f"--max-fps={fps_num}")

    # Video codec
    command.append(f"--video-codec={codec_to_cli(config.codec)}")

    # Bitrate
    command.extend(["-b", f"{int(config.bitrate)}M"])

    # Behavior toggles
    if config.stay_awake:
        command.append("--stay-awake")
    if config.screen_off:
        command.append("--turn-screen-off")
    if config.borderless:
        command.append("--window-borderless")
    if config.print_fps:
        command.append("--print-fps")

    # Window geometry: restore remembered mirror position & size when available;
    # fall back to window_position preset when user explicitly chose a preset position.
    rx = ry = rw = rh = None
    if restore_rect is not None:
        rx, ry, rw, rh = restore_rect
    else:
        rx = config.mirror_window_x
        ry = config.mirror_window_y
        rw = config.mirror_window_width
        rh = config.mirror_window_height

    if rx is not None and ry is not None:
        command.extend(["--window-x", str(int(rx)), "--window-y", str(int(ry))])
    elif config.window_position == "top-left":
        command.extend(["--window-x", "50", "--window-y", "50"])
    elif config.window_position == "top-right":
        est_w = int(rw) if (rw is not None and rw >= 160) else 500
        x_pos = max(50, int(screen_width) - est_w - 40)
        command.extend(["--window-x", str(x_pos), "--window-y", "50"])

    if rw is not None and rh is not None and rw >= 160 and rh >= 160:
        command.extend(["--window-width", str(int(rw)), "--window-height", str(int(rh))])

    # Always bind Left Ctrl as shortcut modifier to avoid AltSnap Alt+Drag conflicts
    command.append("--shortcut-mod=lctrl")
    return command


class ScrcpyWorker(QThread):
    """Background QThread owning the scrcpy child process and real-time output stream."""

    started_ok = Signal(int)  # child scrcpy.exe PID
    launch_failed = Signal(str)
    log_line = Signal(str)
    fps_updated = Signal(float)
    texture_size_changed = Signal(int, int)  # true texture width, height
    process_exited = Signal(int, bool)  # return_code, was_user_stopped

    def __init__(self, spec: LaunchSpec, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self._proc_lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None
        self._user_stopped = False

    def run(self) -> None:
        proc: subprocess.Popen[str] | None = None
        try:
            proc = subprocess.Popen(
                self.spec.command,
                cwd=str(self.spec.cwd),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as exc:
            self.launch_failed.emit(str(exc))
            return

        with self._proc_lock:
            self._process = proc

        self.started_ok.emit(int(proc.pid))

        return_code = 0
        try:
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    line = raw_line.rstrip()
                    if not line:
                        continue
                    self.log_line.emit(f"[SCRCPY] {line}")
                    tex_match = TEXTURE_SIZE_RE.search(line)
                    if tex_match:
                        try:
                            tw = int(tex_match.group(1))
                            th = int(tex_match.group(2))
                            if tw > 0 and th > 0:
                                self.texture_size_changed.emit(tw, th)
                        except ValueError:
                            pass
                    fps_match = FPS_LINE_RE.search(line)
                    if fps_match:
                        try:
                            self.fps_updated.emit(float(fps_match.group(1)))
                        except ValueError:
                            pass
            return_code = proc.wait()
        except Exception as exc:
            self.log_line.emit(f"[ERROR] Failed reading scrcpy output: {exc}")
            try:
                return_code = proc.wait(timeout=2)
            except Exception:
                return_code = -1
        finally:
            if proc.stdout is not None:
                try:
                    proc.stdout.close()
                except Exception:
                    pass
            with self._proc_lock:
                self._process = None

        self.process_exited.emit(return_code, self._user_stopped)

    def stop_session(self) -> None:
        """Cleanly terminate the active scrcpy process and wait for exit."""
        self._user_stopped = True
        with self._proc_lock:
            proc = self._process

        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                try:
                    proc.wait(timeout=2.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=1.5)
            except Exception:
                pass

        if self.isRunning():
            self.wait(3000)
