"""Scrcpy CLI argument builder, async process runner, and live log/FPS parser.

Always consumes stdout/stderr in a background QThread (even when launcher is hidden
in pure mirror mode) to eliminate OS pipe buffer deadlocks.
Strictly executes internal/scrcpy.exe in read-only mode with cwd=internal/.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from core.config import AppConfig, codec_to_cli
from core.paths import CREATE_NO_WINDOW

IS_WINDOWS = sys.platform == "win32"
WM_CLOSE = 0x0010

SCRCPY_PORT_MIN = 27183
SCRCPY_PORT_MAX = 27199
_PORT_LOCK = threading.Lock()
_NEXT_PORT = SCRCPY_PORT_MIN

RES_NUM_RE = re.compile(r"\((\d+)\)")
FPS_LINE_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*fps\b", re.IGNORECASE)
# Captures optional hardware-interop tag in group(1), e.g. "(D3D11VA)" / "(VA-API)".
# Unpadded software `Texture: WxH` has group(1) == None; hardware-interop lines report
# GPU macroblock-aligned surface dimensions (e.g. 2560x1792 for 2520x1680 HEVC) and
# must NOT be mistaken for the cropped visible video aspect ratio!
TEXTURE_SIZE_RE = re.compile(
    r"\b(?:New\s+)?Texture(?:\s*\(([^)]+)\))?\s*:\s*(\d+)\s*x\s*(\d+)\b",
    re.IGNORECASE,
)
ORIENTATION_LINE_RE = re.compile(r"\bDisplay orientation set to\b", re.IGNORECASE)
HANDSHAKE_ERROR_RE = re.compile(
    r"Unknown codec id|Demuxer\s+['\"]?(?:video|audio)['\"]?\s*:.*error|"
    r"Demuxer error|Could not retrieve device information",
    re.IGNORECASE,
)

if IS_WINDOWS:
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _ENUMWINDOWSPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.EnumWindows.argtypes = [_ENUMWINDOWSPROC, wintypes.LPARAM]
    _user32.EnumWindows.restype = wintypes.BOOL
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    _user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.PostMessageW.restype = wintypes.BOOL


def allocate_next_scrcpy_port() -> int:
    """Return the next rotating local port in [27183, 27199] to avoid reuse collisions."""
    global _NEXT_PORT
    with _PORT_LOCK:
        port = _NEXT_PORT
        _NEXT_PORT = SCRCPY_PORT_MIN if port >= SCRCPY_PORT_MAX else port + 1
        return port


def format_port_range_arg(port: int) -> str:
    """Format a guaranteed-valid `--port=<start>:<end>` argument with `start <= end <= 65535`."""
    start = max(SCRCPY_PORT_MIN, min(65500, int(port)))
    end = min(65535, max(start + 16, SCRCPY_PORT_MAX))
    return f"--port={start}:{end}"


def _replace_port_arg(command: list[str], port: int) -> list[str]:
    """Return a copy of `command` with `--port=<start>:<end>` set cleanly."""
    port_arg = format_port_range_arg(port)
    updated: list[str] = []
    replaced = False
    for tok in command:
        if tok.startswith("--port="):
            updated.append(port_arg)
            replaced = True
        else:
            updated.append(tok)
    if not replaced:
        updated.append(port_arg)
    return updated


def cleanup_stale_scrcpy_reverses(adb_exe: str, device_serial: str) -> list[str]:
    """Remove only lingering `localabstract:scrcpy_*` reverse tunnels for `device_serial`.

    Never removes non-scrcpy reverse rules belonging to other dev tools.
    """
    if not adb_exe or not device_serial:
        return []
    removed: list[str] = []
    try:
        res = subprocess.run(
            [adb_exe, "-s", device_serial, "reverse", "--list"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3.0,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode != 0:
            return []
        for raw in res.stdout.splitlines():
            parts = raw.strip().split()
            for token in parts:
                if token.startswith("localabstract:scrcpy_"):
                    try:
                        rm = subprocess.run(
                            [adb_exe, "-s", device_serial, "reverse", "--remove", token],
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=3.0,
                            creationflags=CREATE_NO_WINDOW,
                        )
                        if rm.returncode == 0:
                            removed.append(token)
                    except Exception:
                        pass
                    break
    except Exception:
        pass
    return removed


def _post_wm_close_to_pid(pid: int) -> int:
    """Send WM_CLOSE to all top-level windows owned by `pid` so scrcpy exits gracefully."""
    if not IS_WINDOWS or pid <= 0:
        return 0
    hwnds: list[int] = []

    def _cb(hwnd: int, _lp: int) -> bool:
        wpid = wintypes.DWORD(0)
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if int(wpid.value) == pid:
            hwnds.append(int(hwnd))
        return True

    _user32.EnumWindows(_ENUMWINDOWSPROC(_cb), 0)
    sent = 0
    for h in hwnds:
        if _user32.PostMessageW(h, WM_CLOSE, 0, 0):
            sent += 1
    return sent


@dataclass(frozen=True)
class LaunchSpec:
    """Immutable launch specification for a single scrcpy session."""

    scrcpy_exe: Path
    device_serial: str
    device_display_name: str
    command: list[str]
    cwd: Path
    profile_summary: str
    adb_exe: str = "adb"
    codec_cli: str = "h265"
    env_overrides: tuple[tuple[str, str], ...] = ()
    retry_log_message: str = "[INFO] Stream handshake mismatch detected; cleaning tunnel and auto-reconnecting..."


def extract_resolution_max_size(resolution: str) -> int | None:
    """Extract the `-m <max_size>` integer from a canonical resolution option, or None for Native."""
    if not resolution or resolution == "Native":
        return None
    res_match = RES_NUM_RE.search(resolution)
    if res_match:
        try:
            val = int(res_match.group(1))
            return val if val > 0 else None
        except ValueError:
            return None
    return None


def build_scrcpy_env_overrides(config: AppConfig) -> dict[str, str]:
    """Return child-process environment overrides for scrcpy (e.g. SDL3 VSync pacing)."""
    if config.smooth_video_pacing:
        return {"SDL_RENDER_VSYNC": "1"}
    return {}


def build_scrcpy_command(
    scrcpy_exe: Path,
    device_serial: str,
    config: AppConfig,
    screen_width: int = 1920,
    restore_rect: tuple[int | None, int | None, int | None, int | None] | None = None,
) -> list[str]:
    """Assemble the exact official scrcpy CLI command from AppConfig."""
    command: list[str] = [str(scrcpy_exe), "-s", device_serial]

    # Resolution (-m): downscales only; Native omits -m
    max_size = extract_resolution_max_size(config.resolution)
    if max_size is not None:
        command.extend(["-m", str(max_size)])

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
    if config.smooth_video_pacing:
        command.extend(["--video-buffer=40", "--audio-buffer=50"])

    # Window geometry:
    # - When remember_window_geometry is True: restore remembered position & size (validated),
    #   falling back to window_position preset if x/y was cleared or fell off-screen.
    # - When remember_window_geometry is False: ignore saved geometry completely and use
    #   window_position preset + scrcpy's default adaptive window size.
    rx = ry = rw = rh = None
    if config.remember_window_geometry:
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

    # Rotate starting local tunnel port across 27183..27199 (guaranteed start <= end)
    port = allocate_next_scrcpy_port()
    command.append(format_port_range_arg(port))
    return command


class ScrcpyWorker(QThread):
    """Background QThread owning the scrcpy child process and real-time output stream."""

    started_ok = Signal(int)  # child scrcpy.exe PID
    launch_failed = Signal(str)
    log_line = Signal(str)
    fps_updated = Signal(float)
    texture_size_changed = Signal(int, int, bool)  # width, height, is_hw_padded
    orientation_changed = Signal()
    process_exited = Signal(int, bool, str)  # return_code, was_user_stopped, error_kind

    def __init__(self, spec: LaunchSpec, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self._proc_lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None
        self._user_stopped = False
        self._last_error_kind: str = ""

    @property
    def last_error_kind(self) -> str:
        return self._last_error_kind

    def _run_once(self, command: list[str]) -> tuple[int, bool, float, bool]:
        """Spawn scrcpy once; returns `(rc, handshake_err, elapsed_sec, received_stream)`."""
        proc: subprocess.Popen[str] | None = None
        start_ts = time.monotonic()
        handshake_err = False
        received_stream = False

        try:
            proc_env = None
            if self.spec.env_overrides:
                proc_env = os.environ.copy()
                proc_env.update(dict(self.spec.env_overrides))
            proc = subprocess.Popen(
                command,
                cwd=str(self.spec.cwd),
                env=proc_env,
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
            return (-999, False, 0.0, False)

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
                    if HANDSHAKE_ERROR_RE.search(line):
                        handshake_err = True
                    tex_match = TEXTURE_SIZE_RE.search(line)
                    if tex_match:
                        try:
                            hw_tag = (tex_match.group(1) or "").strip()
                            tw = int(tex_match.group(2))
                            th = int(tex_match.group(3))
                            if tw > 0 and th > 0:
                                received_stream = True
                                self.texture_size_changed.emit(tw, th, bool(hw_tag))
                        except ValueError:
                            pass
                    elif ORIENTATION_LINE_RE.search(line):
                        self.orientation_changed.emit()
                    fps_match = FPS_LINE_RE.search(line)
                    if fps_match:
                        try:
                            received_stream = True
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

        elapsed = time.monotonic() - start_ts
        return (return_code, handshake_err, elapsed, received_stream)

    def run(self) -> None:
        # Pre-launch hygiene: clear any lingering scrcpy_* reverse rules on this device only
        cleanup_stale_scrcpy_reverses(self.spec.adb_exe, self.spec.device_serial)

        command = list(self.spec.command)
        return_code, handshake_err, elapsed, received_stream = self._run_once(command)
        if return_code == -999:
            return

        # Silent single auto-retry for transient early ADB socket/demuxer handshake race
        if (
            return_code == 1
            and not self._user_stopped
            and handshake_err
            and not received_stream
            and elapsed < 4.5
        ):
            self.log_line.emit(self.spec.retry_log_message)
            cleanup_stale_scrcpy_reverses(self.spec.adb_exe, self.spec.device_serial)
            time.sleep(0.32)
            if not self._user_stopped:
                prev_port_tok = next((t for t in command if t.startswith("--port=")), "")
                retry_port = allocate_next_scrcpy_port()
                retry_cmd = _replace_port_arg(command, retry_port)
                if prev_port_tok and prev_port_tok in retry_cmd:
                    retry_port = allocate_next_scrcpy_port()
                    retry_cmd = _replace_port_arg(command, retry_port)
                return_code, handshake_err, elapsed, received_stream = self._run_once(retry_cmd)
                if return_code == -999:
                    return

        if return_code == 1 and handshake_err:
            self._last_error_kind = "handshake"
        elif return_code != 0:
            self._last_error_kind = "generic"
        else:
            self._last_error_kind = ""

        # Clean up any leftover reverse rule if session ended abnormally or was terminated
        if return_code != 0 or self._user_stopped:
            cleanup_stale_scrcpy_reverses(self.spec.adb_exe, self.spec.device_serial)

        self.process_exited.emit(return_code, self._user_stopped, self._last_error_kind)

    def stop_session(self) -> None:
        """Gracefully close scrcpy via WM_CLOSE first (allowing clean adb reverse cleanup)."""
        self._user_stopped = True
        with self._proc_lock:
            proc = self._process

        forced = False
        if proc is not None and proc.poll() is None:
            try:
                # Prefer graceful WM_CLOSE so scrcpy.exe runs sc_adb_tunnel_close() cleanly
                sent = _post_wm_close_to_pid(int(proc.pid))
                if sent > 0:
                    try:
                        proc.wait(timeout=1.6)
                    except subprocess.TimeoutExpired:
                        forced = True
                else:
                    forced = True

                if forced and proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=1.5)
            except Exception:
                pass

        if self.isRunning():
            self.wait(3500)

        if forced:
            cleanup_stale_scrcpy_reverses(self.spec.adb_exe, self.spec.device_serial)
