"""PC hardware detection, device-based smart recommendation, and scene presets."""

from __future__ import annotations

import os
import platform
from dataclasses import dataclass

from core.config import CODEC_H264, CODEC_H265, normalize_codec

try:
    import psutil

    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False


@dataclass(frozen=True)
class PCInfo:
    """Detected host PC hardware summary."""

    ram_gb: int
    cpu_cores: int
    os_name: str
    psutil_available: bool


@dataclass(frozen=True)
class StreamPreset:
    """Named streaming preset profile."""

    key: str
    resolution: str
    fps: str
    bitrate: int
    codec: str


# Quick scene presets (aligned with README & user specifications)
SCENE_PRESETS: dict[str, StreamPreset] = {
    "ultra_quality": StreamPreset(
        key="ultra_quality",
        resolution="Native",
        fps="60 fps",
        bitrate=60,
        codec=CODEC_H265,
    ),
    "gaming": StreamPreset(
        key="gaming",
        resolution="1080P (1920)",
        fps="120 fps",
        bitrate=25,
        codec=CODEC_H264,
    ),
    "low_latency": StreamPreset(
        key="low_latency",
        resolution="720P (1280)",
        fps="60 fps",
        bitrate=8,
        codec=CODEC_H264,
    ),
}


@dataclass(frozen=True)
class SmartRecommendation:
    """Hardware-tailored streaming recommendation."""

    resolution: str
    fps: str
    bitrate: int
    codec: str
    device_model: str
    pc_ram: int
    screen_size: tuple[int, int] | None


class HardwareAdvisor:
    """Evaluates host PC and target Android device capabilities."""

    @staticmethod
    def get_pc_ram_gb() -> int:
        """Return total system RAM in whole GB (rounded cleanly, fallback 8)."""
        if not PSUTIL_AVAILABLE:
            return 8
        try:
            ram_bytes = psutil.virtual_memory().total
            return max(1, int(round(ram_bytes / (1024**3))))
        except Exception:
            return 8

    @classmethod
    def get_pc_info(cls) -> PCInfo:
        """Collect concise host PC hardware info for display & advisory."""
        ram_gb = cls.get_pc_ram_gb()
        cpu_cores = os.cpu_count() or 4
        os_ver = f"{platform.system()} {platform.release()}"
        if platform.system() == "Windows":
            try:
                build = sys_build_number()
                if build >= 22000:
                    os_ver = f"Windows 11 (Build {build})"
                elif build > 0:
                    os_ver = f"Windows 10 (Build {build})"
            except Exception:
                pass
        return PCInfo(
            ram_gb=ram_gb,
            cpu_cores=cpu_cores,
            os_name=os_ver,
            psutil_available=PSUTIL_AVAILABLE,
        )

    @classmethod
    def generate_recommendation(
        cls,
        screen_size: tuple[int, int] | None,
        device_model: str = "Unknown",
        pc_ram: int | None = None,
    ) -> SmartRecommendation:
        """Generate optimal stream parameters from PC RAM and device screen size.

        - High-spec (max screen dimension > 2500 and PC RAM >= 16 GB):
          2K (2560) / 60 fps / 20 Mbps / H.265
        - Standard:
          1080P (1920) / 60 fps / 10 Mbps / H.264
        """
        ram = pc_ram if pc_ram is not None else cls.get_pc_ram_gb()
        max_dim = max(screen_size) if screen_size else 0

        if max_dim > 2500 and ram >= 16:
            resolution = "2K (2560)"
            bitrate = 20
            codec = CODEC_H265
        else:
            resolution = "1080P (1920)"
            bitrate = 10
            codec = CODEC_H264

        return SmartRecommendation(
            resolution=resolution,
            fps="60 fps",
            bitrate=bitrate,
            codec=codec,
            device_model=device_model or "Unknown",
            pc_ram=ram,
            screen_size=screen_size,
        )

    @staticmethod
    def detect_active_preset(
        resolution: str,
        fps: str,
        bitrate: int,
        codec: str,
        smart_rec: SmartRecommendation | None = None,
    ) -> str:
        """Identify which preset matches current parameters, or 'custom'."""
        norm_codec = normalize_codec(codec)
        if smart_rec is not None and (
            resolution == smart_rec.resolution
            and fps == smart_rec.fps
            and bitrate == smart_rec.bitrate
            and norm_codec == normalize_codec(smart_rec.codec)
        ):
            return "smart"

        for key, profile in SCENE_PRESETS.items():
            if (
                resolution == profile.resolution
                and fps == profile.fps
                and bitrate == profile.bitrate
                and norm_codec == normalize_codec(profile.codec)
            ):
                return key
        return "custom"


def sys_build_number() -> int:
    """Return Windows build number (0 on non-Windows)."""
    import sys

    if sys.platform != "win32":
        return 0
    winver = getattr(sys, "getwindowsversion", None)
    if winver is None:
        return 0
    return int(winver().build)
