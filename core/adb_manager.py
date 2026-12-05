"""Asynchronous ADB device discovery, hotplug monitoring, USB PnP diagnostics, and wireless management.

All ADB subprocess operations run in dedicated QThread workers and communicate
with the UI strictly through Qt Signals so the main thread never blocks.
"""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, QThread, Signal

from core.config import extract_ip_from_address, normalize_wireless_address
from core.paths import CREATE_NO_WINDOW

IS_WINDOWS = sys.platform == "win32"

WIRELESS_SERIAL_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+:\d+$")
IP_SRC_RE = re.compile(r"src\s+(\d+\.\d+\.\d+\.\d+)")
WM_SIZE_PHYSICAL_RE = re.compile(r"Physical size:\s*(\d+)x(\d+)")
WM_SIZE_FALLBACK_RE = re.compile(r"(\d+)x(\d+)")

# Mobile OEM USB Vendor IDs (excluding general PC/motherboard VIDs like ASUS/Lenovo/Intel)
ANDROID_USB_VIDS: tuple[str, ...] = (
    "VID_22D9",  # OPPO / Realme / OnePlus
    "VID_2A70",  # OnePlus
    "VID_18D1",  # Google
    "VID_2717",  # Xiaomi / Redmi / POCO
    "VID_04E8",  # Samsung
    "VID_12D1",  # Huawei
    "VID_3016",  # Honor
    "VID_2D95",  # vivo / iQOO
    "VID_2B4C",  # Nothing
    "VID_22B8",  # Motorola
    "VID_0FCE",  # Sony
    "VID_0BB4",  # HTC
    "VID_19D2",  # ZTE / Nubia
    "VID_2A45",  # Meizu
)

_IGNORED_PNP_CLASSES = frozenset(
    {"HIDCLASS", "KEYBOARD", "MOUSE", "BLUETOOTH", "MEDIA", "AUDIOENDPOINT", "CAMERA", "NET", "SYSTEM", "PRINTER"}
)
_GENERIC_USB_LABELS = frozenset(
    {"USB COMPOSITE DEVICE", "USB 复合设备", "ADB INTERFACE", "ANDROID ADB INTERFACE", "USB INPUT DEVICE", "USB 输入设备"}
)


def is_wireless_serial(serial: str) -> bool:
    """Return True if an ADB serial represents a TCP/IP endpoint (IP:Port)."""
    return bool(WIRELESS_SERIAL_RE.match((serial or "").strip()))


@dataclass
class UsbPnpHint:
    """Read-only Windows USB PnP snapshot for diagnosing unresponsive/charging-only devices."""

    has_adb_interface: bool = False
    has_mobile_usb: bool = False
    device_names: list[str] = field(default_factory=list)


def detect_windows_usb_android() -> UsbPnpHint:
    """Inspect currently present Windows USB devices via cfgmgr32.dll (<5ms, no admin, no console)."""
    if not IS_WINDOWS:
        return UsbPnpHint()

    try:
        cfgmgr32 = ctypes.windll.cfgmgr32
        cm_filter_present = 0x00000100
        cm_filter_enumerator = 0x00000001
        cm_drp_devicedesc = 0x00000001
        cm_drp_class = 0x00000008
        cm_drp_friendlyname = 0x0000000D

        cfgmgr32.CM_Get_Device_ID_List_SizeW.argtypes = [
            ctypes.POINTER(wintypes.ULONG),
            wintypes.LPCWSTR,
            wintypes.ULONG,
        ]
        cfgmgr32.CM_Get_Device_ID_List_SizeW.restype = wintypes.ULONG

        cfgmgr32.CM_Get_Device_ID_ListW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.LPWSTR,
            wintypes.ULONG,
            wintypes.ULONG,
        ]
        cfgmgr32.CM_Get_Device_ID_ListW.restype = wintypes.ULONG

        cfgmgr32.CM_Locate_DevNodeW.argtypes = [
            ctypes.POINTER(wintypes.DWORD),
            wintypes.LPCWSTR,
            wintypes.ULONG,
        ]
        cfgmgr32.CM_Locate_DevNodeW.restype = wintypes.ULONG

        cfgmgr32.CM_Get_DevNode_Registry_PropertyW.argtypes = [
            wintypes.DWORD,
            wintypes.ULONG,
            ctypes.POINTER(wintypes.ULONG),
            ctypes.c_void_p,
            ctypes.POINTER(wintypes.ULONG),
            wintypes.ULONG,
        ]
        cfgmgr32.CM_Get_DevNode_Registry_PropertyW.restype = wintypes.ULONG

        def _get_prop(devinst: int, prop_id: int) -> str:
            buf_len = wintypes.ULONG(512)
            buf = ctypes.create_unicode_buffer(256)
            reg_type = wintypes.ULONG(0)
            rc = cfgmgr32.CM_Get_DevNode_Registry_PropertyW(
                devinst, prop_id, ctypes.byref(reg_type), buf, ctypes.byref(buf_len), 0
            )
            if rc == 0:
                return buf.value.strip()
            return ""

        size = wintypes.ULONG(0)
        flags = cm_filter_present | cm_filter_enumerator
        if cfgmgr32.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), "USB", flags) != 0 or size.value == 0:
            return UsbPnpHint()

        raw_buf = ctypes.create_unicode_buffer(size.value)
        if cfgmgr32.CM_Get_Device_ID_ListW("USB", raw_buf, size.value, flags) != 0:
            return UsbPnpHint()

        dev_ids = [s for s in ctypes.wstring_at(raw_buf, size.value).split("\x00") if s]

        has_adb = False
        has_mobile = False
        names: list[str] = []

        for dev_id in dev_ids:
            upper_id = dev_id.upper()
            devinst = wintypes.DWORD(0)
            if cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(devinst), dev_id, 0) != 0:
                continue

            desc = _get_prop(devinst.value, cm_drp_devicedesc)
            friendly = _get_prop(devinst.value, cm_drp_friendlyname)
            dev_class = _get_prop(devinst.value, cm_drp_class)
            upper_class = dev_class.upper()
            if upper_class in _IGNORED_PNP_CLASSES:
                continue

            label = friendly or desc
            combined = f"{desc} {friendly} {dev_class}".upper()

            is_adb_node = ("ADB" in combined) or ("ANDROIDUSB" in combined)
            is_known_vid = any(vid in upper_id for vid in ANDROID_USB_VIDS)
            is_wpd = upper_class == "WPD"

            if is_adb_node:
                has_adb = True
                has_mobile = True

            if is_known_vid or is_wpd:
                has_mobile = True
                if (
                    label
                    and label.upper() not in _GENERIC_USB_LABELS
                    and label not in names
                ):
                    names.append(label)

        return UsbPnpHint(
            has_adb_interface=has_adb,
            has_mobile_usb=has_mobile,
            device_names=names[:3],
        )
    except Exception:
        return UsbPnpHint()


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
    usb_hint: UsbPnpHint = field(default_factory=UsbPnpHint)
    recovered_via_reset: bool = False


def _run_adb(
    adb_path: str,
    args: list[str],
    timeout: float = 10.0,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute an ADB command safely with UTF-8 decoding and hidden console."""
    env = None
    if extra_env:
        env = os.environ.copy()
        env.update(extra_env)
    return subprocess.run(
        [adb_path, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
        creationflags=CREATE_NO_WINDOW,
    )


def _parse_adb_devices_output(stdout: str) -> tuple[list[str], list[str], list[str]]:
    """Parse `adb devices` stdout robustly even if daemon startup banners precede the header."""
    lines = (stdout or "").splitlines()
    ready_serials: list[str] = []
    offline_serials: list[str] = []
    unauthorized_serials: list[str] = []

    in_list = False
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.lower().startswith("list of devices attached"):
            in_list = True
            continue
        if stripped.startswith("*"):
            continue
        if not in_list and "\t" not in stripped:
            continue
        if "\t" in stripped:
            serial, status = stripped.split("\t", 1)
            serial = serial.strip()
            status = status.strip()
            if status == "device":
                ready_serials.append(serial)
            elif status == "offline":
                offline_serials.append(serial)
            elif status == "unauthorized":
                unauthorized_serials.append(serial)

    return ready_serials, offline_serials, unauthorized_serials


def query_device_props(adb_path: str, serial: str) -> DeviceInfo:
    """Query manufacturer, model, and physical screen size for one ready device."""
    wireless = is_wireless_serial(serial)
    mfg = ""
    model = ""
    screen_size: tuple[int, int] | None = None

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
    """Long-running background QThread tracking hotplug events via `adb track-devices`.

    Uses raw binary chunk reads (`os.read`) instead of `readline()` so empty
    `b"0000"` snapshots (which contain no newline) never swallow the first real
    device plug-in event.
    """

    devices_changed = Signal()
    log_message = Signal(str)

    def __init__(self, adb_path: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._adb_path = adb_path
        self._stop_event = threading.Event()
        self._proc_lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None

    def set_adb_path(self, adb_path: str) -> None:
        self._adb_path = adb_path

    def run(self) -> None:
        while not self._stop_event.is_set():
            proc: subprocess.Popen[bytes] | None = None
            try:
                proc = subprocess.Popen(
                    [self._adb_path, "track-devices"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=CREATE_NO_WINDOW,
                )
                with self._proc_lock:
                    self._process = proc

                fd = proc.stdout.fileno() if proc.stdout is not None else -1
                if fd < 0:
                    self._stop_event.wait(2.0)
                    continue

                initial_seen = False
                last_snapshot: bytes | None = None

                while not self._stop_event.is_set():
                    try:
                        chunk = os.read(fd, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break

                    # Normalize CRLF vs LF for clean change comparison
                    normalized = chunk.replace(b"\r\n", b"\n").strip()
                    if not initial_seen:
                        initial_seen = True
                        last_snapshot = normalized
                        # If initial snapshot already contains a device that wasn't there during
                        # cold boot, emit once only if chunk came with non-empty data after delay;
                        # empty b"0000" is recorded cleanly so the VERY FIRST device arrival WILL emit!
                        continue

                    if normalized != last_snapshot:
                        last_snapshot = normalized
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
    def _terminate_proc(proc: subprocess.Popen[bytes] | None) -> None:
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
    """Background worker for scanning ADB devices with cold-start wait & smart stale-USB recovery."""

    scan_finished = Signal(object)  # ScanResult
    log_message = Signal(str)

    def __init__(
        self,
        adb_path: str,
        *,
        allow_auto_recovery: bool = False,
        force_deep_reset: bool = False,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._adb_path = adb_path
        self._allow_auto_recovery = allow_auto_recovery
        self._force_deep_reset = force_deep_reset

    def run(self) -> None:
        try:
            recovered = False

            # Explicit deep ADB reset requested by user ("重置 ADB")
            if self._force_deep_reset:
                ready, offline, unauth = self._deep_reset_and_scan()
                recovered = bool(ready)
            else:
                res = _run_adb(self._adb_path, ["devices"], timeout=10.0)
                combined_out = f"{res.stdout or ''}\n{res.stderr or ''}"
                ready, offline, unauth = _parse_adb_devices_output(res.stdout or "")

                # 1. Cold-start daemon race: wait for WinUSB enumeration right after daemon starts
                if not ready and "daemon started successfully" in combined_out.lower():
                    time.sleep(0.9)
                    res2 = _run_adb(self._adb_path, ["devices"], timeout=10.0)
                    ready, offline, unauth = _parse_adb_devices_output(res2.stdout or "")

                # 2. If offline devices exist, kick ADB transport from host side
                if not ready and offline:
                    try:
                        _run_adb(self._adb_path, ["reconnect", "offline"], timeout=5.0)
                        time.sleep(0.6)
                        res_rec = _run_adb(self._adb_path, ["devices"], timeout=10.0)
                        ready, offline, unauth = _parse_adb_devices_output(res_rec.stdout or "")
                        if ready:
                            recovered = True
                    except Exception:
                        pass

                # 3. Smart auto-recovery when 0 ready devices found BUT Windows USB PnP
                #    confirms an Android/ADB device is physically plugged into the PC!
                if not ready and not unauth and self._allow_auto_recovery:
                    pnp_pre = detect_windows_usb_android()
                    if pnp_pre.has_adb_interface or pnp_pre.has_mobile_usb:
                        self.log_message.emit(
                            "[INFO] 检测到 Windows 已连接 USB 设备但 ADB 未响应，正在尝试自动唤醒并重置 ADB 服务..."
                        )
                        try:
                            _run_adb(self._adb_path, ["reconnect"], timeout=5.0)
                            time.sleep(0.4)
                            r_try = _run_adb(self._adb_path, ["devices"], timeout=8.0)
                            ready, offline, unauth = _parse_adb_devices_output(r_try.stdout or "")
                        except Exception:
                            pass

                        if not ready and not unauth:
                            ready, offline, unauth = self._deep_reset_and_scan()
                            if ready:
                                recovered = True

            usb_hint = UsbPnpHint() if ready else detect_windows_usb_android()
            devices: list[DeviceInfo] = [
                query_device_props(self._adb_path, serial) for serial in ready
            ]

            self.scan_finished.emit(
                ScanResult(
                    ready_devices=devices,
                    offline_serials=offline,
                    unauthorized_serials=unauth,
                    usb_hint=usb_hint,
                    recovered_via_reset=recovered,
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

    def _deep_reset_and_scan(self) -> tuple[list[str], list[str], list[str]]:
        """Restart the ADB daemon cleanly (`kill-server` -> `start-server`) and re-scan."""
        try:
            _run_adb(self._adb_path, ["kill-server"], timeout=6.0)
        except Exception:
            pass
        time.sleep(0.35)

        try:
            _run_adb(self._adb_path, ["start-server"], timeout=10.0)
        except Exception:
            pass
        # Allow Windows WinUSB / libadbusb driver enumeration to settle
        time.sleep(0.95)

        res = _run_adb(self._adb_path, ["devices"], timeout=10.0)
        ready, offline, unauth = _parse_adb_devices_output(res.stdout or "")

        # Fallback: on ADB v35/36/37 on Windows 10, some suspended WinUSB ports recover
        # better under legacy USB backend (`ADB_USB_LEGACY=1` / `ADB_LIBUSB=0`).
        if not ready and not unauth:
            pnp = detect_windows_usb_android()
            if pnp.has_adb_interface:
                try:
                    _run_adb(self._adb_path, ["kill-server"], timeout=6.0)
                    time.sleep(0.3)
                    legacy_env = {"ADB_USB_LEGACY": "1", "ADB_LIBUSB": "0"}
                    _run_adb(self._adb_path, ["start-server"], timeout=10.0, extra_env=legacy_env)
                    time.sleep(0.95)
                    res2 = _run_adb(self._adb_path, ["devices"], timeout=10.0, extra_env=legacy_env)
                    ready, offline, unauth = _parse_adb_devices_output(res2.stdout or "")
                except Exception:
                    pass

        return ready, offline, unauth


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
        self.step_changed.emit(1, self._usb_serial)
        ip_address = self._detect_ip()
        if not ip_address:
            self.finished_result.emit(False, "", "ip_not_found")
            return

        target = f"{ip_address}:5555"

        self.step_changed.emit(2, target)
        try:
            tcpip_res = _run_adb(self._adb_path, ["-s", self._usb_serial, "tcpip", "5555"], timeout=10.0)
            out = (tcpip_res.stdout or tcpip_res.stderr or "TCP/IP mode enabled").strip()
            self.log_message.emit(f"[ADB] {out}")
        except Exception as exc:
            self.finished_result.emit(False, target, f"tcpip_failed:{exc}")
            return

        time.sleep(2.0)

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
    finished_result = Signal(bool, str, str)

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

    finished_result = Signal(bool, list, str)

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
