"""Asynchronous ADB device discovery, hotplug monitoring, and wireless management.

All ADB subprocess operations run in dedicated QThread workers and communicate
with the UI strictly through Qt Signals so the main thread never blocks.
"""

from __future__ import annotations

import re
import subprocess
import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QThread, Signal

from core.config import extract_ip_from_address, normalize_wireless_address
from core.paths import CREATE_NO_WINDOW

WIRELESS_SERIAL_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+:\d+$")
IP_SRC_RE = re.compile(r"src\s+(\d+\.\d+\.\d+\.\d+)")
WM_SIZE_PHYSICAL_RE = re.compile(r"Physical size:\s*(\d+)x(\d+)")
WM_SIZE_FALLBACK_RE = re.compile(r"(\d+)x(\d+)")


def is_wireless_serial(serial: str) -> bool:
    """Return True if an ADB serial represents a TCP/IP endpoint (IP:Port)."""
    return bool(WIRELESS_SERIAL_RE.match((serial or "").strip()))


@dataclass
class DeviceInfo:
    """Rich metadata for a connected Android device."""

    serial: str
    status: str = "device"  # device | offline | unauthorized
    manufacturer: str = ""
    model: str = ""
    screen_size: tuple[int, int] | None = None
    is_wireless: bool = False

    @property
    def friendly_model(self) -> str:
        """Manufacturer + Model without duplicate prefixes."""
        mfg = self.manufacturer.strip()
        mdl = self.model.strip()
        if mfg and mdl:
            if mdl.lower().startswith(mfg.lower()):
                return mdl
            return f"{mfg} {mdl}"
        return mdl or mfg or self.serial

    def display_name(self, wireless_label: str = "无线") -> str:
        """Localized dropdown label matching original launcher convention."""
        suffix = wireless_label if self.is_wireless else self.serial
        if self.manufacturer or self.model:
            return f"{self.friendly_model} ({suffix})"
        if self.is_wireless:
            return f"{self.serial} ({wireless_label})"
        return self.serial

    @property
    def screen_size_text(self) -> str:
        if self.screen_size:
            return f"{self.screen_size[0]}×{self.screen_size[1]}"
        return ""


@dataclass
class ScanResult:
    """Outcome of a single `adb devices` + device metadata scan."""

    ready_devices: list[DeviceInfo]
    offline_serials: list[str]
    unauthorized_serials: list[str]
    error_code: str = ""  # "", "adb_not_found", "timeout", "exception"
    error_detail: str = ""


def _run_adb(adb_path: str, args: list[str], timeout: float = 10.0) -> subprocess.CompletedProcess[str]:
    """Execute an ADB command safely with UTF-8 decoding and hidden console."""
    return subprocess.run(
        [adb_path, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )


def query_device_props(adb_path: str, serial: str) -> DeviceInfo:
    """Query manufacturer, model, and physical screen size for one ready device."""
    wireless = is_wireless_serial(serial)
    mfg = ""
    model = ""
    screen_size: tuple[int, int] | None = None

    # Fetch properties in a single adb shell call when possible to keep scans snappy
    try:
        res = _run_adb(
            adb_path,
            [
                "-s",
                serial,
                "shell",
                "getprop ro.product.manufacturer && echo ---SEP--- && getprop ro.product.model && echo ---SEP--- && wm size",
            ],
            timeout=5.0,
        )
        parts = (res.stdout or "").split("---SEP---")
        if len(parts) >= 3:
            mfg = parts[0].strip()
            model = parts[1].strip()
            wm_out = parts[2].strip()
            match = WM_SIZE_PHYSICAL_RE.search(wm_out) or WM_SIZE_FALLBACK_RE.search(wm_out)
            if match:
                screen_size = (int(match.group(1)), int(match.group(2)))
    except Exception:
        pass

    # Fallback individual queries if combined shell syntax failed on unusual ROMs
    if not model:
        try:
            mfg = _run_adb(adb_path, ["-s", serial, "shell", "getprop", "ro.product.manufacturer"], timeout=4.0).stdout.strip()
        except Exception:
            pass
        try:
            model = _run_adb(adb_path, ["-s", serial, "shell", "getprop", "ro.product.model"], timeout=4.0).stdout.strip()
        except Exception:
            pass
    if screen_size is None:
        try:
            wm_out = _run_adb(adb_path, ["-s", serial, "shell", "wm", "size"], timeout=4.0).stdout.strip()
            match = WM_SIZE_PHYSICAL_RE.search(wm_out) or WM_SIZE_FALLBACK_RE.search(wm_out)
            if match:
                screen_size = (int(match.group(1)), int(match.group(2)))
        except Exception:
            pass

    return DeviceInfo(
        serial=serial,
        status="device",
        manufacturer=mfg,
        model=model,
        screen_size=screen_size,
        is_wireless=wireless,
    )


class DeviceMonitorWorker(QThread):
    """Long-running background QThread tracking hotplug events via `adb track-devices`."""

    devices_changed = Signal()
    log_message = Signal(str)

    def __init__(self, adb_path: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._adb_path = adb_path
        self._stop_event = threading.Event()
        self._proc_lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None

    def set_adb_path(self, adb_path: str) -> None:
        self._adb_path = adb_path

    def run(self) -> None:
        while not self._stop_event.is_set():
            proc: subprocess.Popen[str] | None = None
            try:
                proc = subprocess.Popen(
                    [self._adb_path, "track-devices"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=CREATE_NO_WINDOW,
                )
                with self._proc_lock:
                    self._process = proc

                first_output = True
                while not self._stop_event.is_set():
                    if proc.poll() is not None:
                        break
                    if proc.stdout is None:
                        break
                    line = proc.stdout.readline()
                    if not line:
                        if proc.poll() is not None:
                            break
                        continue
                    if first_output:
                        first_output = False
                        continue
                    if not self._stop_event.is_set():
                        self.devices_changed.emit()

            except FileNotFoundError:
                self._stop_event.wait(5.0)
            except Exception as exc:
                if not self._stop_event.is_set():
                    self.log_message.emit(f"[WARN] Device monitor restarted: {exc}")
                self._stop_event.wait(2.0)
            finally:
                self._terminate_proc(proc)
                with self._proc_lock:
                    if self._process is proc:
                        self._process = None

    @staticmethod
    def _terminate_proc(proc: subprocess.Popen[str] | None) -> None:
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=1.0)
        except Exception:
            pass
        for stream in (proc.stdout, proc.stderr):
            try:
                if stream:
                    stream.close()
            except Exception:
                pass

    def stop(self) -> None:
        """Stop monitoring cleanly and release `adb.exe` file lock."""
        self._stop_event.set()
        with self._proc_lock:
            proc = self._process
        self._terminate_proc(proc)
        if self.isRunning():
            self.wait(3000)


class DeviceScanWorker(QThread):
    """One-shot background worker for scanning connected ADB devices and properties."""

    scan_finished = Signal(object)  # ScanResult

    def __init__(self, adb_path: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._adb_path = adb_path

    def run(self) -> None:
        try:
            result = _run_adb(self._adb_path, ["devices"], timeout=10.0)
            lines = (result.stdout or "").strip().splitlines()
            ready_serials: list[str] = []
            offline_serials: list[str] = []
            unauthorized_serials: list[str] = []

            for line in lines[1:]:
                stripped = line.strip()
                if not stripped or "\t" not in stripped:
                    continue
                serial, status = stripped.split("\t", 1)
                status = status.strip()
                if status == "device":
                    ready_serials.append(serial.strip())
                elif status == "offline":
                    offline_serials.append(serial.strip())
                elif status == "unauthorized":
                    unauthorized_serials.append(serial.strip())

            devices: list[DeviceInfo] = [
                query_device_props(self._adb_path, serial) for serial in ready_serials
            ]

            self.scan_finished.emit(
                ScanResult(
                    ready_devices=devices,
                    offline_serials=offline_serials,
                    unauthorized_serials=unauthorized_serials,
                )
            )
        except FileNotFoundError:
            self.scan_finished.emit(
                ScanResult([], [], [], error_code="adb_not_found")
            )
        except subprocess.TimeoutExpired:
            self.scan_finished.emit(
                ScanResult([], [], [], error_code="timeout")
            )
        except Exception as exc:
            self.scan_finished.emit(
                ScanResult([], [], [], error_code="exception", error_detail=str(exc))
            )


class WirelessWizardWorker(QThread):
    """Background worker for USB -> IP detection -> tcpip 5555 -> adb connect."""

    step_changed = Signal(int, str)  # step index (1..3), detail text
    log_message = Signal(str)
    finished_result = Signal(bool, str, str)  # success, target_address, message_or_reason

    def __init__(self, adb_path: str, usb_serial: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._adb_path = adb_path
        self._usb_serial = usb_serial

    def run(self) -> None:
        # Step 1: Detect WLAN IP
        self.step_changed.emit(1, self._usb_serial)
        ip_address = self._detect_ip()
        if not ip_address:
            self.finished_result.emit(False, "", "ip_not_found")
            return

        target = f"{ip_address}:5555"

        # Step 2: Enable TCP/IP 5555
        self.step_changed.emit(2, target)
        try:
            tcpip_res = _run_adb(self._adb_path, ["-s", self._usb_serial, "tcpip", "5555"], timeout=10.0)
            out = (tcpip_res.stdout or tcpip_res.stderr or "TCP/IP mode enabled").strip()
            self.log_message.emit(f"[ADB] {out}")
        except Exception as exc:
            self.finished_result.emit(False, target, f"tcpip_failed:{exc}")
            return

        # Give Android adbd 2 seconds to restart in TCP mode
        time.sleep(2.0)

        # Step 3: Connect via TCP/IP
        self.step_changed.emit(3, target)
        try:
            conn_res = _run_adb(self._adb_path, ["connect", target], timeout=15.0)
            out = (conn_res.stdout or conn_res.stderr or "").strip()
            self.log_message.emit(f"[ADB] {out}")
            if "connected" in out.lower():
                self.finished_result.emit(True, target, out)
            else:
                self.finished_result.emit(False, target, out or "connect_failed")
        except subprocess.TimeoutExpired:
            self.finished_result.emit(False, target, "timeout")
        except Exception as exc:
            self.finished_result.emit(False, target, str(exc))

    def _detect_ip(self) -> str | None:
        try:
            res = _run_adb(self._adb_path, ["-s", self._usb_serial, "shell", "ip", "route"], timeout=10.0)
            output = res.stdout or ""
            for line in output.splitlines():
                if "wlan" in line:
                    match = IP_SRC_RE.search(line)
                    if match:
                        return match.group(1)
            # Fallback: try `ip addr show wlan0`
            res2 = _run_adb(
                self._adb_path,
                ["-s", self._usb_serial, "shell", "ip", "-f", "inet", "addr", "show", "wlan0"],
                timeout=6.0,
            )
            match2 = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)/", res2.stdout or "")
            if match2:
                return match2.group(1)
        except Exception as exc:
            self.log_message.emit(f"[ERROR] Failed to detect WLAN IP: {exc}")
        return None


class WirelessConnectWorker(QThread):
    """Background worker for manual IP / IP:Port `adb connect`."""

    log_message = Signal(str)
    finished_result = Signal(bool, str, str)  # success, target_address, detail

    def __init__(self, adb_path: str, raw_address: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._adb_path = adb_path
        self._target = normalize_wireless_address(raw_address)

    def run(self) -> None:
        if not self._target:
            self.finished_result.emit(False, "", "empty_address")
            return
        try:
            res = _run_adb(self._adb_path, ["connect", self._target], timeout=15.0)
            out = (res.stdout or res.stderr or "").strip()
            self.log_message.emit(f"[ADB] {out}")
            if "connected" in out.lower():
                self.finished_result.emit(True, self._target, out)
            else:
                self.finished_result.emit(False, self._target, out or "connect_failed")
        except subprocess.TimeoutExpired:
            self.finished_result.emit(False, self._target, "timeout")
        except Exception as exc:
            self.finished_result.emit(False, self._target, str(exc))


class WirelessDisconnectWorker(QThread):
    """Background worker for disconnecting one or all wireless ADB devices."""

    finished_result = Signal(bool, list, str)  # success, disconnected_serials, error

    def __init__(self, adb_path: str, serials: list[str], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._adb_path = adb_path
        self._serials = list(serials)

    def run(self) -> None:
        disconnected: list[str] = []
        last_error = ""
        for serial in self._serials:
            try:
                _run_adb(self._adb_path, ["disconnect", serial], timeout=10.0)
                disconnected.append(serial)
            except Exception as exc:
                last_error = str(exc)
        self.finished_result.emit(len(disconnected) > 0 or not self._serials, disconnected, last_error)


def extract_ip(address: str) -> str:
    """Re-export IP extraction helper for callers."""
    return extract_ip_from_address(address)
