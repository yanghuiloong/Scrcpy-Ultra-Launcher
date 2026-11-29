"""Main FluentWindow orchestrating pages, async workers, theme, i18n, and lifecycle."""

from __future__ import annotations

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication, QIcon
from PySide6.QtWidgets import QWidget
from qfluentwidgets import (
    FluentIcon,
    FluentWindow,
    InfoBar,
    InfoBarPosition,
    MessageBox,
    NavigationItemPosition,
    Theme,
    isDarkTheme,
    qconfig,
    setTheme,
    setThemeColor,
)

from core.adb_manager import (
    DeviceInfo,
    DeviceMonitorWorker,
    DeviceScanWorker,
    ScanResult,
    WirelessConnectWorker,
    WirelessDisconnectWorker,
    WirelessWizardWorker,
    extract_ip,
)
from core.altsnap_manager import AltSnapManager
from core.config import AppConfig, ConfigManager, codec_to_cli, normalize_wireless_address
from core.hardware_advisor import (
    SCENE_PRESETS,
    HardwareAdvisor,
    SmartRecommendation,
    sys_build_number,
)
from core.i18n import I18n
from core.paths import AppPaths
from core.scrcpy_runner import LaunchSpec, ScrcpyWorker, build_scrcpy_command
from ui.components.tutorial_dialog import TutorialDialog
from ui.pages.home_page import HomePage
from ui.pages.monitor_page import MonitorPage
from ui.pages.settings_page import SettingsPage
from ui.pages.wireless_page import WirelessPage
from ui.styles.theme_qss import build_app_qss


class EngineCheckWorker(QThread):
    """Read-only background detector for internal/scrcpy.exe, adb.exe, and tools/AltSnap.exe."""

    checked = Signal(bool, str, bool, str, bool)  # scrcpy_ok, ver, adb_ok, adb_detail, altsnap_ok

    def __init__(self, paths: AppPaths, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._paths = paths

    def run(self) -> None:
        scrcpy_ok, scrcpy_ver = self._paths.detect_scrcpy_version()
        adb_ok, adb_detail = self._paths.detect_adb_status()
        altsnap_ok = self._paths.locate_altsnap().is_file()
        self.checked.emit(scrcpy_ok, scrcpy_ver, adb_ok, adb_detail, altsnap_ok)


class MainWindow(FluentWindow):
    """Scrcpy Ultra Launcher main desktop window built on PySide6-Fluent-Widgets."""

    def __init__(self) -> None:
        super().__init__()

        # Core services
        self._paths = AppPaths()
        self._config_manager = ConfigManager(self._paths.config_path)
        self._config: AppConfig = self._config_manager.load()
        self._i18n = I18n(self._config.language)
        self._altsnap = AltSnapManager(self._paths)
        self._pc_info = HardwareAdvisor.get_pc_info()

        # Runtime state
        self._devices: list[DeviceInfo] = []
        self._selected_serial: str = ""
        self._pending_wireless_serial: str | None = None
        self._smart_rec: SmartRecommendation | None = None
        self._auto_config_done_once = False
        self._shutting_down = False
        self._hidden_for_pure_mode = False

        # Background workers
        self._monitor_worker: DeviceMonitorWorker | None = None
        self._scan_worker: DeviceScanWorker | None = None
        self._engine_worker: EngineCheckWorker | None = None
        self._wizard_worker: WirelessWizardWorker | None = None
        self._connect_worker: WirelessConnectWorker | None = None
        self._disconnect_worker: WirelessDisconnectWorker | None = None
        self._scrcpy_worker: ScrcpyWorker | None = None

        # Debounce timer for hotplug refresh
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(1000)
        self._debounce_timer.timeout.connect(self._on_hotplug_debounced)

        # Configure window chrome & theme before laying out pages
        self._setup_window()
        self._apply_theme(self._config.theme_mode, persist=False)
        qconfig.themeChanged.connect(self._on_system_theme_changed)

        # Build pages and navigation
        self._init_pages()
        self._init_navigation()
        self._apply_custom_qss()
        self._retranslate_all()

        # Kick off non-blocking startup tasks after event loop starts
        QTimer.singleShot(80, self._startup_sequence)

    # ------------------------------------------------------------ Window Init
    def _setup_window(self) -> None:
        self.setWindowTitle(self._i18n.t("app_title"))
        self.resize(1040, 740)
        self.setMinimumSize(880, 620)

        icon_path = self._paths.locate_icon()
        if icon_path is not None:
            self.setWindowIcon(QIcon(str(icon_path)))

        # Graceful non-Mica fallback on Windows 10 (prevents backdrop flicker)
        if sys_build_number() < 22000:
            self.setMicaEffectEnabled(False)

        # Harmonized Apple-style sidebar/titlebar chrome in both Light & Dark non-Mica modes
        self.setCustomBackgroundColor("#ECEEF2", "#101115")

        # Compact collapsible sidebar: stays sleek icon-rail at default width, expands on toggle
        self.navigationInterface.setReturnButtonVisible(False)
        self.navigationInterface.setExpandWidth(192)
        self.navigationInterface.setMinimumExpandWidth(1260)
        self.navigationInterface.setCollapsible(True)

        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + (geo.height() - self.height()) // 2
        self.move(max(geo.x(), x), max(geo.y(), y))

    def _init_pages(self) -> None:
        self._home_page = HomePage(self._i18n, self._config, self)
        self._home_page.setObjectName("homeInterface")

        self._wireless_page = WirelessPage(self._i18n, self._config.last_ip, self)
        self._wireless_page.setObjectName("wirelessInterface")

        self._monitor_page = MonitorPage(self._i18n, self)
        self._monitor_page.setObjectName("monitorInterface")

        self._settings_page = SettingsPage(
            self._i18n,
            self._paths,
            self._pc_info,
            current_theme=self._config.theme_mode,
            parent=self,
        )
        self._settings_page.setObjectName("settingsInterface")

        # Home page connections
        self._home_page.refresh_requested.connect(self._trigger_device_scan)
        self._home_page.open_wireless_requested.connect(lambda: self.switchTo(self._wireless_page))
        self._home_page.open_guide_requested.connect(self._open_tutorial_dialog)
        self._home_page.device_selected.connect(self._on_device_selected)
        self._home_page.preset_selected.connect(self._on_preset_selected)
        self._home_page.params_changed.connect(self._on_config_mutated)
        self._home_page.altsnap_toggled.connect(self._on_altsnap_toggled)
        self._home_page.start_mirror_requested.connect(self._start_mirroring)
        self._home_page.stop_mirror_requested.connect(self._stop_mirroring)

        # Wireless page connections
        self._wireless_page.refresh_requested.connect(self._trigger_device_scan)
        self._wireless_page.wizard_requested.connect(self._start_wireless_wizard)
        self._wireless_page.manual_connect_requested.connect(self._start_manual_connect)
        self._wireless_page.disconnect_requested.connect(self._confirm_disconnect_one)
        self._wireless_page.disconnect_all_requested.connect(self._confirm_disconnect_all)
        self._wireless_page.delete_history_requested.connect(self._delete_wireless_history)

        # Monitor page connections
        self._monitor_page.back_to_home_requested.connect(lambda: self.switchTo(self._home_page))
        self._monitor_page.start_mirror_requested.connect(self._start_mirroring)
        self._monitor_page.stop_mirror_requested.connect(self._stop_mirroring)
        self._monitor_page.logs_copied.connect(
            lambda: self._toast_success(self._i18n.t("log_copied_toast"))
        )
        self._monitor_page.logs_cleared.connect(
            lambda: self._toast_info(self._i18n.t("log_cleared_toast"))
        )

        # Settings page connections
        self._settings_page.theme_changed.connect(lambda mode: self._apply_theme(mode, persist=True))
        self._settings_page.language_changed.connect(self._on_language_changed)
        self._settings_page.rescan_engine_requested.connect(lambda: self._run_engine_check(notify=True))
        self._settings_page.open_guide_requested.connect(self._open_tutorial_dialog)

    def _init_navigation(self) -> None:
        t = self._i18n.t
        self._nav_home = self.addSubInterface(
            self._home_page, FluentIcon.HOME, t("nav_home"), NavigationItemPosition.TOP
        )
        self._nav_wireless = self.addSubInterface(
            self._wireless_page, FluentIcon.WIFI, t("nav_wireless"), NavigationItemPosition.TOP
        )
        self._nav_monitor = self.addSubInterface(
            self._monitor_page, FluentIcon.COMMAND_PROMPT, t("nav_monitor"), NavigationItemPosition.TOP
        )
        self._nav_guide = self.navigationInterface.addItem(
            routeKey="quickGuideAction",
            icon=FluentIcon.HELP,
            text=t("nav_guide"),
            onClick=self._open_tutorial_dialog,
            selectable=False,
            position=NavigationItemPosition.BOTTOM,
        )
        self._nav_settings = self.addSubInterface(
            self._settings_page, FluentIcon.SETTING, t("nav_settings"), NavigationItemPosition.BOTTOM
        )
        self.switchTo(self._home_page)

    # ------------------------------------------------------------ Startup Flow
    def _startup_sequence(self) -> None:
        if self._shutting_down:
            return

        # 1. Read-only check of internal/ & tools/
        self._run_engine_check(notify=False)

        # 2. AltSnap drag assist (only if enabled & binary present; silently degrades otherwise)
        altsnap_available = self._altsnap.is_available()
        self._home_page.set_altsnap_available(altsnap_available)
        if self._config.altsnap_enabled:
            self._start_altsnap_if_available()

        # 3. Initial async ADB device scan & hotplug monitor
        self._trigger_device_scan()
        self._start_device_monitor()

        # 4. Show onboarding tutorial for first-time users
        if self._config.show_tutorial:
            QTimer.singleShot(700, self._open_tutorial_dialog)

    # ---------------------------------------------------------- Theme & Locale
    def _apply_theme(self, mode: str, persist: bool = True) -> None:
        mode = mode if mode in ("light", "dark", "auto") else "auto"
        self._config.theme_mode = mode

        theme_map = {
            "light": Theme.LIGHT,
            "dark": Theme.DARK,
            "auto": Theme.AUTO,
        }
        setTheme(theme_map[mode], save=False)
        setThemeColor("#0A84FF" if isDarkTheme() else "#007AFF", save=False)

        if hasattr(self, "_home_page"):
            self._apply_custom_qss()
            self._monitor_page.recolor_logs()
            self._settings_page.set_theme_selection(mode)

        if persist:
            self._config_manager.save(self._config)

    def _on_system_theme_changed(self, _theme: Theme) -> None:
        if self._shutting_down or not hasattr(self, "_home_page"):
            return
        setThemeColor("#0A84FF" if isDarkTheme() else "#007AFF", save=False)
        self._apply_custom_qss()
        self._monitor_page.recolor_logs()

    def _apply_custom_qss(self) -> None:
        qss = build_app_qss()
        for page in (self._home_page, self._wireless_page, self._monitor_page, self._settings_page):
            page.setStyleSheet(qss)

    def _on_language_changed(self, lang: str) -> None:
        if lang == self._i18n.lang:
            return
        self._i18n.set_language(lang)
        self._config.language = self._i18n.lang
        self._config_manager.save(self._config)
        self._retranslate_all()

    def _retranslate_all(self) -> None:
        t = self._i18n.t
        self.setWindowTitle(t("app_title"))
        self._nav_home.setText(t("nav_home"))
        self._nav_wireless.setText(t("nav_wireless"))
        self._nav_monitor.setText(t("nav_monitor"))
        self._nav_guide.setText(t("nav_guide"))
        self._nav_settings.setText(t("nav_settings"))

        self._home_page.retranslate_ui()
        self._wireless_page.retranslate_ui()
        self._monitor_page.retranslate_ui()
        self._settings_page.retranslate_ui()

    # ---------------------------------------------------------- Engine & Tools
    def _run_engine_check(self, notify: bool = False) -> None:
        if self._engine_worker is not None and self._engine_worker.isRunning():
            return
        worker = EngineCheckWorker(self._paths, self)
        worker.checked.connect(
            lambda sc_ok, sc_ver, adb_ok, adb_det, alt_ok: self._on_engine_checked(
                sc_ok, sc_ver, adb_ok, adb_det, alt_ok, notify
            )
        )
        worker.finished.connect(worker.deleteLater)
        self._engine_worker = worker
        worker.start()

    def _on_engine_checked(
        self,
        scrcpy_ok: bool,
        scrcpy_ver: str,
        adb_ok: bool,
        adb_detail: str,
        altsnap_ok: bool,
        notify: bool,
    ) -> None:
        self._engine_worker = None
        self._settings_page.set_engine_status(scrcpy_ok, scrcpy_ver, adb_ok, adb_detail, altsnap_ok)
        self._home_page.set_altsnap_available(altsnap_ok)
        if notify:
            self._toast_info(self._i18n.t("toast_engine_refreshed"))

    def _start_altsnap_if_available(self) -> None:
        ok, status = self._altsnap.ensure_running()
        if status == "started":
            self._log(self._i18n.t("log_altsnap_started"))
        elif status == "already_running":
            self._log(self._i18n.t("log_altsnap_running"))
        elif status == "missing":
            self._log(self._i18n.t("log_altsnap_missing"))
        elif not ok:
            self._log("[WARN] Failed to launch tools/AltSnap.exe")

    def _on_altsnap_toggled(self, enabled: bool) -> None:
        if enabled:
            self._start_altsnap_if_available()
        else:
            if self._altsnap.stop():
                self._log(self._i18n.t("log_altsnap_stopped"))

    # -------------------------------------------------------- Device Discovery
    def _start_device_monitor(self) -> None:
        if self._monitor_worker is not None and self._monitor_worker.isRunning():
            return
        worker = DeviceMonitorWorker(self._paths.locate_adb(), self)
        worker.devices_changed.connect(self._on_hotplug_signal)
        worker.log_message.connect(self._log)
        self._monitor_worker = worker
        worker.start()
        self._log(self._i18n.t("log_hotplug_started"))

    def _on_hotplug_signal(self) -> None:
        if not self._shutting_down:
            self._debounce_timer.start()

    def _on_hotplug_debounced(self) -> None:
        if self._shutting_down:
            return
        self._log(self._i18n.t("log_hotplug_triggered"))
        self._trigger_device_scan()

    def _trigger_device_scan(self) -> None:
        if self._shutting_down:
            return
        if self._scan_worker is not None and self._scan_worker.isRunning():
            return

        self._home_page.set_scanning(True)
        self._log(self._i18n.t("log_refreshing"))

        worker = DeviceScanWorker(self._paths.locate_adb(), self)
        worker.scan_finished.connect(self._on_scan_finished)
        worker.finished.connect(worker.deleteLater)
        self._scan_worker = worker
        worker.start()

    def _on_scan_finished(self, result: ScanResult) -> None:
        self._scan_worker = None
        if self._shutting_down:
            return

        t = self._i18n.t
        if result.error_code == "adb_not_found":
            self._log(t("log_adb_not_found"))
        elif result.error_code == "timeout":
            self._log(t("log_adb_timeout"))
        elif result.error_code == "exception":
            self._log(t("log_scan_failed", e=result.error_detail))

        if result.offline_serials:
            self._log(t("log_device_offline", devices=", ".join(result.offline_serials)))
        if result.unauthorized_serials:
            self._log(t("log_device_unauth", devices=", ".join(result.unauthorized_serials)))

        self._devices = result.ready_devices

        # Resolve target selected serial
        available_serials = [d.serial for d in self._devices]
        if self._pending_wireless_serial and self._pending_wireless_serial in available_serials:
            self._selected_serial = self._pending_wireless_serial
            self._pending_wireless_serial = None
            dev = self._find_device(self._selected_serial)
            if dev is not None:
                self._log(t("log_auto_select", name=dev.display_name(t("device_wireless_suffix"))))
                # Update wireless history with friendly device model name
                self._config_manager.record_wireless_connection(
                    self._config, dev.serial, dev.friendly_model
                )
                self._config_manager.save(self._config)
        elif self._selected_serial not in available_serials:
            self._selected_serial = available_serials[0] if available_serials else ""

        # Sync device friendly names back into wireless history records
        history_updated = False
        for dev in self._devices:
            if dev.is_wireless:
                for rec in self._config.wireless_history:
                    if rec.get("address") == dev.serial and not rec.get("name") and dev.friendly_model != dev.serial:
                        rec["name"] = dev.friendly_model
                        history_updated = True
        if history_updated:
            self._config_manager.save(self._config)

        # Push device updates to all pages
        self._home_page.set_devices(
            self._devices,
            self._selected_serial,
            offline_count=len(result.offline_serials),
            unauth_count=len(result.unauthorized_serials),
        )
        self._wireless_page.set_devices_and_history(
            self._devices,
            self._config.wireless_history,
            last_ip=self._config.last_ip,
        )
        self._monitor_page.set_has_device(bool(self._devices))

        if self._devices:
            self._log(t("log_found_devices", count=len(self._devices)))
            current = self._find_device(self._selected_serial)
            if current is not None:
                self._smart_rec = HardwareAdvisor.generate_recommendation(
                    current.screen_size, current.friendly_model, self._pc_info.ram_gb
                )
                if not self._config.user_has_custom_settings and not self._auto_config_done_once:
                    self._apply_smart_recommendation(current, show_toast=False)
                elif not self._auto_config_done_once:
                    self._log(t("log_using_saved_params"))
                    self._home_page.set_smart_recommendation(self._smart_rec, active=False)
                self._auto_config_done_once = True
        else:
            self._log(t("log_no_device"))

    def _on_device_selected(self, serial: str) -> None:
        self._selected_serial = serial
        dev = self._find_device(serial)
        if dev is not None:
            self._smart_rec = HardwareAdvisor.generate_recommendation(
                dev.screen_size, dev.friendly_model, self._pc_info.ram_gb
            )
            self._home_page.set_smart_recommendation(self._smart_rec, active=False)

    def _find_device(self, serial: str) -> DeviceInfo | None:
        for dev in self._devices:
            if dev.serial == serial:
                return dev
        return None

    # ---------------------------------------------------- Presets & Parameters
    def _on_preset_selected(self, key: str) -> None:
        t = self._i18n.t
        if key == "smart":
            dev = self._find_device(self._selected_serial)
            self._apply_smart_recommendation(dev, show_toast=True)
            return

        profile = SCENE_PRESETS.get(key)
        if profile is None:
            return

        self._config.resolution = profile.resolution
        self._config.fps = profile.fps
        self._config.bitrate = profile.bitrate
        self._config.codec = profile.codec
        self._config.user_has_custom_settings = True
        self._home_page.apply_config_to_ui(self._config)
        self._config_manager.save(self._config)

        label_map = {
            "ultra_quality": t("preset_ultra"),
            "gaming": t("preset_gaming"),
            "low_latency": t("preset_low_latency"),
        }
        self._toast_success(t("preset_applied_toast", name=label_map.get(key, key)))

    def _apply_smart_recommendation(self, dev: DeviceInfo | None, show_toast: bool = False) -> None:
        t = self._i18n.t
        screen_size = dev.screen_size if dev else None
        model = dev.friendly_model if dev else "PC"
        rec = HardwareAdvisor.generate_recommendation(screen_size, model, self._pc_info.ram_gb)
        self._smart_rec = rec

        self._config.resolution = rec.resolution
        self._config.fps = rec.fps
        self._config.bitrate = rec.bitrate
        self._config.codec = rec.codec
        self._home_page.apply_config_to_ui(self._config)
        self._home_page.set_smart_recommendation(rec, active=True)
        self._config_manager.save(self._config)

        screen_str = f"{rec.screen_size[0]}x{rec.screen_size[1]}" if rec.screen_size else "Unknown"
        self._log(t("log_autoconfig_summary", model=rec.device_model, screen=screen_str, ram=rec.pc_ram))
        self._log(
            t(
                "log_autoconfig_recommend",
                res=rec.resolution,
                fps=rec.fps,
                bitrate=rec.bitrate,
                codec=rec.codec,
            )
        )
        if show_toast:
            self._toast_success(t("preset_applied_toast", name=t("preset_smart")))

    def _on_config_mutated(self) -> None:
        self._config_manager.save(self._config)

    # ------------------------------------------------------- Wireless Actions
    def _start_wireless_wizard(self, usb_serial: str) -> None:
        if self._wizard_worker is not None and self._wizard_worker.isRunning():
            return

        self._log(self._i18n.t("log_wireless_detecting_ip", device=usb_serial))
        self._wireless_page.set_wizard_state(running=True, current_step=1)

        worker = WirelessWizardWorker(self._paths.locate_adb(), usb_serial, self)
        worker.step_changed.connect(self._on_wizard_step_changed)
        worker.log_message.connect(self._log)
        worker.finished_result.connect(self._on_wizard_finished)
        worker.finished.connect(worker.deleteLater)
        self._wizard_worker = worker
        worker.start()

    def _on_wizard_step_changed(self, step: int, detail: str) -> None:
        t = self._i18n.t
        self._wireless_page.set_wizard_state(running=True, current_step=step)
        if step == 2:
            ip = extract_ip(detail)
            self._log(t("log_wireless_ip_found", ip=ip))
            self._log(t("log_wireless_tcpip", device=detail))
            self._log(t("log_wireless_wait"))
            self._wireless_page.set_ip_text(ip)
        elif step == 3:
            self._log(t("log_wireless_connecting", target=detail))

    def _on_wizard_finished(self, success: bool, target: str, detail: str) -> None:
        self._wizard_worker = None
        t = self._i18n.t

        if success:
            self._wireless_page.set_wizard_state(running=False, succeeded=True)
            self._log(t("log_wireless_connected", target=target))
            self._pending_wireless_serial = target
            self._config_manager.record_wireless_connection(self._config, target)
            self._config_manager.save(self._config)
            self._wireless_page.set_devices_and_history(
                self._devices, self._config.wireless_history, last_ip=self._config.last_ip
            )
            self._toast_success(t("wizard_success_msg", target=target), title=t("wizard_success_title"), duration=5000)
            QTimer.singleShot(450, self._trigger_device_scan)
        else:
            self._wireless_page.set_wizard_state(running=False, succeeded=False)
            if detail == "ip_not_found":
                msg = t("log_wireless_ip_failed")
            elif detail == "timeout":
                msg = t("log_adb_timeout")
            else:
                msg = t("log_wireless_failed", output=detail)
            self._log(msg)
            self._toast_warning(msg)

    def _start_manual_connect(self, raw_address: str) -> None:
        t = self._i18n.t
        target = normalize_wireless_address(raw_address)
        if not target:
            self._toast_warning(t("manual_ip_empty"))
            return
        if self._connect_worker is not None and self._connect_worker.isRunning():
            return

        self._wireless_page.set_connecting_state(True)
        self._log(t("log_wireless_connecting", target=target))

        worker = WirelessConnectWorker(self._paths.locate_adb(), target, self)
        worker.log_message.connect(self._log)
        worker.finished_result.connect(self._on_manual_connect_finished)
        worker.finished.connect(worker.deleteLater)
        self._connect_worker = worker
        worker.start()

    def _on_manual_connect_finished(self, success: bool, target: str, detail: str) -> None:
        self._connect_worker = None
        self._wireless_page.set_connecting_state(False)
        t = self._i18n.t

        if success:
            self._log(t("log_wireless_connected", target=target))
            self._pending_wireless_serial = target
            self._config_manager.record_wireless_connection(self._config, target)
            self._config_manager.save(self._config)
            self._wireless_page.set_ip_text(extract_ip(target))
            self._wireless_page.set_devices_and_history(
                self._devices, self._config.wireless_history, last_ip=self._config.last_ip
            )
            self._toast_success(t("wizard_success_msg", target=target), title=t("wizard_success_title"), duration=4000)
            QTimer.singleShot(450, self._trigger_device_scan)
        else:
            msg = t("log_adb_timeout") if detail == "timeout" else t("log_wireless_failed", output=detail)
            self._log(msg)
            self._toast_warning(msg)

    def _confirm_disconnect_one(self, serial: str) -> None:
        t = self._i18n.t
        dlg = MessageBox(
            t("confirm_disconnect_title"),
            t("confirm_disconnect_msg", device=serial),
            self,
        )
        dlg.yesButton.setText(t("btn_disconnect"))
        dlg.cancelButton.setText(t("btn_cancel"))
        if dlg.exec():
            self._run_disconnect([serial], is_all=False)

    def _confirm_disconnect_all(self) -> None:
        wireless_serials = [d.serial for d in self._devices if d.is_wireless]
        if not wireless_serials:
            return
        t = self._i18n.t
        dlg = MessageBox(
            t("confirm_disconnect_title"),
            t("confirm_disconnect_all_msg", count=len(wireless_serials)),
            self,
        )
        dlg.yesButton.setText(t("btn_disconnect_all"))
        dlg.cancelButton.setText(t("btn_cancel"))
        if dlg.exec():
            self._run_disconnect(wireless_serials, is_all=True)

    def _run_disconnect(self, serials: list[str], is_all: bool) -> None:
        if self._disconnect_worker is not None and self._disconnect_worker.isRunning():
            return
        worker = WirelessDisconnectWorker(self._paths.locate_adb(), serials, self)
        worker.finished_result.connect(lambda ok, items, err: self._on_disconnect_finished(ok, items, err, is_all))
        worker.finished.connect(worker.deleteLater)
        self._disconnect_worker = worker
        worker.start()

    def _on_disconnect_finished(self, _ok: bool, items: list[str], err: str, is_all: bool) -> None:
        self._disconnect_worker = None
        t = self._i18n.t
        if is_all:
            self._log(t("log_wireless_disconnected_all"))
            self._toast_info(t("log_wireless_disconnected_all").replace("[INFO] ", ""))
        else:
            for serial in items:
                self._log(t("log_wireless_disconnected", device=serial))
            if items:
                self._toast_info(t("log_wireless_disconnected", device=items[0]).replace("[INFO] ", ""))
        if err:
            self._log(f"[ERROR] {err}")
        QTimer.singleShot(450, self._trigger_device_scan)

    def _delete_wireless_history(self, address: str) -> None:
        self._config_manager.remove_wireless_record(self._config, address)
        self._config_manager.save(self._config)
        self._wireless_page.set_devices_and_history(
            self._devices, self._config.wireless_history, last_ip=self._config.last_ip
        )

    # -------------------------------------------------------- Scrcpy Lifecycle
    def _start_mirroring(self) -> None:
        t = self._i18n.t
        if self._scrcpy_worker is not None and self._scrcpy_worker.isRunning():
            return

        dev = self._home_page.current_device()
        if dev is None:
            self._log(t("log_no_valid_device"))
            self._toast_warning(t("toast_no_device"))
            return

        scrcpy_exe = self._paths.locate_scrcpy()
        if not scrcpy_exe.is_file():
            self._log(t("log_scrcpy_not_found", path=str(scrcpy_exe)))
            self._toast_error(t("toast_scrcpy_missing"))
            return

        # Persist user's confirmed settings
        self._config.user_has_custom_settings = True
        self._config_manager.save(self._config)

        # Ensure AltSnap is active if user kept it enabled
        if self._config.altsnap_enabled and self._altsnap.is_available():
            self._altsnap.ensure_running()

        screen = QGuiApplication.primaryScreen()
        screen_width = screen.geometry().width() if screen is not None else 1920

        command = build_scrcpy_command(scrcpy_exe, dev.serial, self._config, screen_width=screen_width)
        codec_short = codec_to_cli(self._config.codec).upper()
        profile_summary = f"{self._config.resolution} · {self._config.fps} · {codec_short} · {self._config.bitrate}M"
        display_name = dev.display_name(t("device_wireless_suffix"))

        spec = LaunchSpec(
            scrcpy_exe=scrcpy_exe,
            device_serial=dev.serial,
            device_display_name=display_name,
            command=command,
            cwd=scrcpy_exe.parent,
            profile_summary=profile_summary,
        )

        self._log("=" * 52)
        self._log(f"[Device] {display_name}")
        self._log(f"[Params] {profile_summary}")
        self._log(f"[Command] {' '.join(command)}")
        self._log("=" * 52)

        worker = ScrcpyWorker(spec, self)
        worker.started_ok.connect(lambda: self._on_scrcpy_started(spec))
        worker.launch_failed.connect(self._on_scrcpy_launch_failed)
        worker.log_line.connect(self._log)
        worker.fps_updated.connect(self._on_scrcpy_fps_updated)
        worker.process_exited.connect(self._on_scrcpy_exited)
        worker.finished.connect(worker.deleteLater)
        self._scrcpy_worker = worker
        worker.start()

    def _stop_mirroring(self) -> None:
        if self._scrcpy_worker is not None and self._scrcpy_worker.isRunning():
            self._log(self._i18n.t("log_scrcpy_stopping"))
            self._scrcpy_worker.stop_session()

    def _on_scrcpy_started(self, spec: LaunchSpec) -> None:
        t = self._i18n.t
        self._log(t("log_scrcpy_launched"))
        self._home_page.set_mirroring_state(True)
        self._monitor_page.set_session_state(
            running=True,
            device_name=spec.device_display_name,
            profile_summary=spec.profile_summary,
            print_fps_enabled=self._config.print_fps,
        )

        if self._config.show_log_on_start:
            self.switchTo(self._monitor_page)
        else:
            # Pure mirror mode: hide launcher cleanly until scrcpy closes
            self._log(t("log_scrcpy_pure_mode"))
            self._hidden_for_pure_mode = True
            self.hide()

    def _on_scrcpy_launch_failed(self, err: str) -> None:
        self._scrcpy_worker = None
        msg = self._i18n.t("log_launch_failed", e=err)
        self._log(msg)
        self._toast_error(msg)
        self._home_page.set_mirroring_state(False)
        self._monitor_page.set_session_state(running=False)

    def _on_scrcpy_fps_updated(self, fps: float) -> None:
        self._monitor_page.update_fps(fps)
        self._home_page.set_mirroring_state(True, live_fps=fps)

    def _on_scrcpy_exited(self, return_code: int, was_user_stopped: bool) -> None:
        self._scrcpy_worker = None
        if self._shutting_down:
            return

        t = self._i18n.t
        self._home_page.set_mirroring_state(False)
        self._monitor_page.set_session_state(running=False)

        if return_code == 0 or was_user_stopped:
            self._log(t("log_scrcpy_exited_ok"))
        else:
            self._log(t("log_scrcpy_exited_err", code=return_code))
            if return_code == 2:
                self._log(t("diag_code_2"))
            elif return_code == 1:
                self._log(t("diag_code_1"))

        # Exit launcher automatically if user opted in (routes through unified closeEvent cleanup)
        if self._config.auto_exit_on_close and not was_user_stopped:
            self.close()
            return

        # Restore window if hidden in Pure Mode
        if self._hidden_for_pure_mode:
            self._hidden_for_pure_mode = False
            self.showNormal()
            self.raise_()
            self.activateWindow()

        if return_code != 0 and not was_user_stopped:
            self.switchTo(self._monitor_page)
            self._toast_warning(t("toast_mirror_ended_err", code=return_code), duration=5000)

        QTimer.singleShot(500, self._trigger_device_scan)

    # --------------------------------------------------------- Dialogs & Logs
    def _open_tutorial_dialog(self) -> None:
        dlg = TutorialDialog(self._i18n, self)
        dlg.exec()
        if dlg.dont_show_again and self._config.show_tutorial:
            self._config.show_tutorial = False
            self._config_manager.save(self._config)

    def _log(self, message: str) -> None:
        self._monitor_page.append_log(message)

    def _toast_info(self, text: str, title: str = "", duration: int = 2600) -> None:
        InfoBar.info(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )

    def _toast_success(self, text: str, title: str = "", duration: int = 3000) -> None:
        InfoBar.success(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )

    def _toast_warning(self, text: str, title: str = "", duration: int = 4000) -> None:
        InfoBar.warning(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )

    def _toast_error(self, text: str, title: str = "", duration: int = 5000) -> None:
        InfoBar.error(
            title=title or self._i18n.t("app_title"),
            content=text,
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=duration,
            parent=self,
        )

    # -------------------------------------------------------- Unified Cleanup
    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Terminate all child processes/threads and release internal/ file locks cleanly."""
        self._shutting_down = True
        self._debounce_timer.stop()

        # 1. Stop `adb track-devices` monitor so internal/adb.exe is released
        if self._monitor_worker is not None:
            self._monitor_worker.stop()
            self._monitor_worker = None

        # 2. Terminate active scrcpy session so internal/scrcpy.exe & DLLs are released
        if self._scrcpy_worker is not None:
            self._scrcpy_worker.stop_session()
            self._scrcpy_worker = None

        # 3. Wait briefly for any short-lived background workers
        for attr in ("_scan_worker", "_engine_worker", "_wizard_worker", "_connect_worker", "_disconnect_worker"):
            worker = getattr(self, attr, None)
            if worker is not None and worker.isRunning():
                worker.quit()
                worker.wait(1500)
            setattr(self, attr, None)

        # 4. Stop AltSnap ONLY if we launched it
        self._altsnap.stop()

        # 5. Persist configuration atomically
        self._config_manager.save(self._config)

        super().closeEvent(event)
