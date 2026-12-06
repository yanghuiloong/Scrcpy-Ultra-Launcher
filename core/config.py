"""Configuration model, defaults, backward-compatible loading, and persistence."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

RESOLUTION_OPTIONS: list[str] = [
    "Native",
    "4K (3840)",
    "3K (3200)",
    "2K (2560)",
    "1080P (1920)",
    "720P (1280)",
]

FPS_OPTIONS: list[str] = [
    "165 fps",
    "144 fps",
    "120 fps",
    "90 fps",
    "60 fps",
    "30 fps",
]

CODEC_H265 = "H.265 (High Quality - 推荐)"
CODEC_H264 = "H.264 (Low Latency)"
CODEC_AV1 = "AV1 (需手机芯片支持硬编)"

CODEC_OPTIONS: list[str] = [
    CODEC_H265,
    CODEC_H264,
    CODEC_AV1,
]

POSITION_OPTIONS: list[str] = [
    "center",
    "top-left",
    "top-right",
]

THEME_OPTIONS: list[str] = [
    "auto",
    "light",
    "dark",
]

MATERIAL_OPTIONS: list[str] = [
    "acrylic",
    "mica",
    "solid",
]

BITRATE_MIN = 4
BITRATE_MAX = 100
CORNER_RADIUS_MIN = 8
CORNER_RADIUS_MAX = 48
CORNER_STYLE_OPTIONS: list[str] = ["custom", "native"]
MAX_WIRELESS_HISTORY = 15
LAUNCHER_LAYOUT_VERSION = 2  # Bump when default compact launcher geometry tightens


def normalize_codec(value: str) -> str:
    """Normalize legacy or short codec strings to canonical option values."""
    if not isinstance(value, str):
        return CODEC_H265
    upper = value.upper()
    if "H.265" in upper or "H265" in upper or "HEVC" in upper:
        return CODEC_H265
    if "H.264" in upper or "H264" in upper or "AVC" in upper:
        return CODEC_H264
    if "AV1" in upper:
        return CODEC_AV1
    return CODEC_H265


def codec_to_cli(value: str) -> str:
    """Convert display/canonical codec value to scrcpy --video-codec flag."""
    upper = (value or "").upper()
    if "AV1" in upper:
        return "av1"
    if "H.264" in upper or "H264" in upper:
        return "h264"
    return "h265"


def normalize_resolution(value: str) -> str:
    """Normalize resolution string to a valid RESOLUTION_OPTIONS entry."""
    if isinstance(value, str) and value in RESOLUTION_OPTIONS:
        return value
    return "1080P (1920)"


def normalize_fps(value: str) -> str:
    """Normalize FPS string to a valid FPS_OPTIONS entry."""
    if isinstance(value, str) and value in FPS_OPTIONS:
        return value
    return "60 fps"


def normalize_bitrate(value: Any) -> int:
    """Clamp bitrate to [BITRATE_MIN, BITRATE_MAX]."""
    try:
        iv = int(value)
    except (TypeError, ValueError):
        return 16
    return max(BITRATE_MIN, min(BITRATE_MAX, iv))


def normalize_corner_radius(value: Any) -> int:
    """Clamp rounded-corner radius to [CORNER_RADIUS_MIN, CORNER_RADIUS_MAX]."""
    try:
        iv = int(value)
    except (TypeError, ValueError):
        return 24
    return max(CORNER_RADIUS_MIN, min(CORNER_RADIUS_MAX, iv))


def normalize_corner_style(value: Any) -> str:
    """Normalize rounded-corner rendering mode ('custom' or 'native')."""
    if isinstance(value, str) and value.lower() in CORNER_STYLE_OPTIONS:
        return value.lower()
    return "custom"


def normalize_position(value: str) -> str:
    """Normalize window position key."""
    if isinstance(value, str) and value in POSITION_OPTIONS:
        return value
    return "center"


def normalize_theme(value: str) -> str:
    """Normalize theme mode key."""
    if isinstance(value, str) and value.lower() in THEME_OPTIONS:
        return value.lower()
    return "auto"


def normalize_material(value: str) -> str:
    """Normalize window backdrop material ('acrylic', 'mica', 'solid')."""
    if isinstance(value, str) and value.lower() in MATERIAL_OPTIONS:
        return value.lower()
    return "acrylic"


def normalize_optional_int(value: Any, *, min_val: int | None = None, max_val: int | None = None) -> int | None:
    """Safely parse an optional integer field (returning None if absent or invalid)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        iv = int(value)
    except (TypeError, ValueError):
        return None
    if min_val is not None and iv < min_val:
        return None
    if max_val is not None and iv > max_val:
        return None
    return iv


def normalize_language(value: str) -> str:
    """Normalize language code to 'zh' or 'en'."""
    if isinstance(value, str) and value.lower().startswith("en"):
        return "en"
    return "zh"


def normalize_wireless_address(raw: str) -> str:
    """Normalize an IP or IP:Port string; defaults to port 5555 when omitted."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return ""
    if ":" in cleaned:
        return cleaned
    return f"{cleaned}:5555"


def extract_ip_from_address(address: str) -> str:
    """Extract the host/IP portion from 'IP:Port' or 'IP'."""
    cleaned = (address or "").strip()
    if ":" in cleaned:
        return cleaned.rsplit(":", 1)[0]
    return cleaned


@dataclass
class AppConfig:
    """Launcher configuration state with backward-compatible field names."""

    # Stream parameters (original keys)
    resolution: str = "1080P (1920)"
    fps: str = "60 fps"
    bitrate: int = 16
    codec: str = CODEC_H265

    # Mirroring behavior (original + newly persisted keys)
    stay_awake: bool = True
    auto_exit_on_close: bool = False
    screen_off: bool = False
    borderless: bool = True  # Default enabled per requirement
    rounded_corners: bool = True
    corner_radius: int = 24
    corner_style: str = "custom"
    smooth_bezel: bool = True
    window_glow: bool = False
    window_position: str = "center"
    show_log_on_start: bool = True
    print_fps: bool = False
    smooth_video_pacing: bool = False
    altsnap_enabled: bool = True

    # Wireless & history
    last_ip: str = ""
    last_device_serial: str = ""
    wireless_history: list[dict[str, str]] = field(default_factory=list)

    # Remembered mirror window geometry (physical client-area px matching scrcpy CLI flags)
    remember_window_geometry: bool = True
    mirror_window_x: int | None = None
    mirror_window_y: int | None = None
    mirror_window_width: int | None = None
    mirror_window_height: int | None = None

    # Remembered launcher window geometry (Qt logical px)
    launcher_layout_version: int = LAUNCHER_LAYOUT_VERSION
    launcher_window_x: int | None = None
    launcher_window_y: int | None = None
    launcher_window_width: int | None = None
    launcher_window_height: int | None = None

    # UI preferences
    language: str = "zh"
    theme_mode: str = "auto"
    window_material: str = "acrylic"
    log_auto_scroll: bool = True
    show_tutorial: bool = True
    user_has_custom_settings: bool = False

    def has_saved_mirror_geometry(self) -> bool:
        """Return True if any remembered mirror window position or size is stored."""
        return any(
            v is not None
            for v in (
                self.mirror_window_x,
                self.mirror_window_y,
                self.mirror_window_width,
                self.mirror_window_height,
            )
        )

    def clear_mirror_geometry(self) -> None:
        """Clear all remembered mirror window coordinates and dimensions."""
        self.mirror_window_x = None
        self.mirror_window_y = None
        self.mirror_window_width = None
        self.mirror_window_height = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize configuration to a JSON-compatible dictionary."""
        return {
            "resolution": self.resolution,
            "fps": self.fps,
            "bitrate": self.bitrate,
            "codec": self.codec,
            "stay_awake": self.stay_awake,
            "auto_exit_on_close": self.auto_exit_on_close,
            "screen_off": self.screen_off,
            "borderless": self.borderless,
            "rounded_corners": self.rounded_corners,
            "corner_radius": self.corner_radius,
            "corner_style": self.corner_style,
            "smooth_bezel": self.smooth_bezel,
            "window_glow": self.window_glow,
            "window_position": self.window_position,
            "show_log_on_start": self.show_log_on_start,
            "print_fps": self.print_fps,
            "smooth_video_pacing": self.smooth_video_pacing,
            "altsnap_enabled": self.altsnap_enabled,
            "last_ip": self.last_ip,
            "last_device_serial": self.last_device_serial,
            "wireless_history": self.wireless_history,
            "remember_window_geometry": self.remember_window_geometry,
            "mirror_window_x": self.mirror_window_x,
            "mirror_window_y": self.mirror_window_y,
            "mirror_window_width": self.mirror_window_width,
            "mirror_window_height": self.mirror_window_height,
            "launcher_layout_version": self.launcher_layout_version,
            "launcher_window_x": self.launcher_window_x,
            "launcher_window_y": self.launcher_window_y,
            "launcher_window_width": self.launcher_window_width,
            "launcher_window_height": self.launcher_window_height,
            "language": self.language,
            "theme_mode": self.theme_mode,
            "window_material": self.window_material,
            "log_auto_scroll": self.log_auto_scroll,
            "show_tutorial": self.show_tutorial,
            "user_has_custom_settings": self.user_has_custom_settings,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        """Create AppConfig from raw JSON data, preserving backward compatibility.

        NOTE: Legacy config.json files lacked the `borderless` key because the old
        CustomTkinter version never persisted it. Missing `borderless` therefore
        defaults cleanly to True.
        """
        if not isinstance(data, dict):
            return cls()

        last_ip = str(data.get("last_ip", "") or "").strip()

        raw_history = data.get("wireless_history", [])
        history: list[dict[str, str]] = []
        if isinstance(raw_history, list):
            seen: set[str] = set()
            for item in raw_history:
                if isinstance(item, dict) and item.get("address"):
                    addr = normalize_wireless_address(str(item["address"]))
                    if addr and addr not in seen:
                        seen.add(addr)
                        history.append(
                            {
                                "address": addr,
                                "name": str(item.get("name", "") or "").strip(),
                                "last_connected": str(item.get("last_connected", "") or "").strip(),
                            }
                        )
                elif isinstance(item, str) and item.strip():
                    addr = normalize_wireless_address(item)
                    if addr and addr not in seen:
                        seen.add(addr)
                        history.append({"address": addr, "name": "", "last_connected": ""})

        # Seed history from legacy last_ip if no history was stored yet
        if last_ip and not history:
            history.append(
                {
                    "address": normalize_wireless_address(last_ip),
                    "name": "",
                    "last_connected": "",
                }
            )

        raw_layout_ver = normalize_optional_int(data.get("launcher_layout_version"), min_val=0, max_val=999) or 1
        if raw_layout_ver < LAUNCHER_LAYOUT_VERSION:
            # One-time migration from legacy taller layout (e.g. 780x580 / 840x620) to compact 780x530
            launcher_w = None
            launcher_h = None
        else:
            launcher_w = normalize_optional_int(data.get("launcher_window_width"), min_val=640, max_val=8000)
            launcher_h = normalize_optional_int(data.get("launcher_window_height"), min_val=480, max_val=6000)

        return cls(
            resolution=normalize_resolution(data.get("resolution", "1080P (1920)")),
            fps=normalize_fps(data.get("fps", "60 fps")),
            bitrate=normalize_bitrate(data.get("bitrate", 16)),
            codec=normalize_codec(data.get("codec", CODEC_H265)),
            stay_awake=bool(data.get("stay_awake", True)),
            auto_exit_on_close=bool(data.get("auto_exit_on_close", False)),
            screen_off=bool(data.get("screen_off", False)),
            borderless=bool(data.get("borderless", True)),
            rounded_corners=bool(data.get("rounded_corners", True)),
            corner_radius=normalize_corner_radius(data.get("corner_radius", 24)),
            corner_style=normalize_corner_style(data.get("corner_style", "custom")),
            smooth_bezel=bool(data.get("smooth_bezel", True)),
            window_glow=bool(data.get("window_glow", False)),
            window_position=normalize_position(data.get("window_position", "center")),
            show_log_on_start=bool(data.get("show_log_on_start", True)),
            print_fps=bool(data.get("print_fps", False)),
            smooth_video_pacing=bool(data.get("smooth_video_pacing", False)),
            altsnap_enabled=bool(data.get("altsnap_enabled", True)),
            last_ip=last_ip,
            last_device_serial=str(data.get("last_device_serial", "") or "").strip(),
            wireless_history=history[:MAX_WIRELESS_HISTORY],
            remember_window_geometry=bool(data.get("remember_window_geometry", True)),
            mirror_window_x=normalize_optional_int(data.get("mirror_window_x"), min_val=-16000, max_val=32000),
            mirror_window_y=normalize_optional_int(data.get("mirror_window_y"), min_val=-16000, max_val=32000),
            mirror_window_width=normalize_optional_int(data.get("mirror_window_width"), min_val=160, max_val=16000),
            mirror_window_height=normalize_optional_int(data.get("mirror_window_height"), min_val=160, max_val=16000),
            launcher_layout_version=LAUNCHER_LAYOUT_VERSION,
            launcher_window_x=normalize_optional_int(data.get("launcher_window_x"), min_val=-16000, max_val=32000),
            launcher_window_y=normalize_optional_int(data.get("launcher_window_y"), min_val=-16000, max_val=32000),
            launcher_window_width=launcher_w,
            launcher_window_height=launcher_h,
            language=normalize_language(data.get("language", "zh")),
            theme_mode=normalize_theme(data.get("theme_mode", "auto")),
            window_material=normalize_material(data.get("window_material", "acrylic")),
            log_auto_scroll=bool(data.get("log_auto_scroll", True)),
            show_tutorial=bool(data.get("show_tutorial", True)),
            user_has_custom_settings=bool(data.get("user_has_custom_settings", False)),
        )


class ConfigManager:
    """Loads and atomically persists AppConfig to config.json."""

    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path

    def load(self) -> AppConfig:
        """Load config.json or return defaults if absent/unreadable."""
        if not self.config_path.is_file():
            return AppConfig()
        try:
            with self.config_path.open("r", encoding="utf-8") as fh:
                raw = json.load(fh)
            return AppConfig.from_dict(raw)
        except Exception:
            return AppConfig()

    def save(self, config: AppConfig) -> bool:
        """Persist configuration atomically to avoid corruption."""
        tmp_path = self.config_path.with_suffix(".json.tmp")
        try:
            payload = json.dumps(config.to_dict(), indent=2, ensure_ascii=False)
            with tmp_path.open("w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp_path, self.config_path)
            return True
        except Exception:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except Exception:
                pass
            return False

    @staticmethod
    def record_wireless_connection(
        config: AppConfig,
        address: str,
        device_name: str = "",
    ) -> None:
        """Add or refresh a wireless device record and sync last_ip."""
        normalized = normalize_wireless_address(address)
        if not normalized:
            return

        config.last_ip = extract_ip_from_address(normalized)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

        existing_name = ""
        filtered: list[dict[str, str]] = []
        for item in config.wireless_history:
            if item.get("address") == normalized:
                existing_name = item.get("name", "")
            else:
                filtered.append(item)

        final_name = device_name.strip() or existing_name
        filtered.insert(
            0,
            {
                "address": normalized,
                "name": final_name,
                "last_connected": timestamp,
            },
        )
        config.wireless_history = filtered[:MAX_WIRELESS_HISTORY]

    @staticmethod
    def remove_wireless_record(config: AppConfig, address: str) -> None:
        """Delete a saved wireless history entry and clear last_ip if matching."""
        normalized = normalize_wireless_address(address)
        config.wireless_history = [
            item for item in config.wireless_history if item.get("address") != normalized
        ]
        if config.last_ip and normalize_wireless_address(config.last_ip) == normalized:
            config.last_ip = (
                extract_ip_from_address(config.wireless_history[0]["address"])
                if config.wireless_history
                else ""
            )
