"""Bilingual (Chinese / English) localization dictionary and helper."""

from __future__ import annotations

from typing import Any

TRANSLATIONS: dict[str, dict[str, str]] = {
    # App & Top Capsule Navigation
    "app_title": {"zh": "Scrcpy Ultra", "en": "Scrcpy Ultra"},
    "app_subtitle": {
        "zh": "现代化高清低延迟 Android 投屏控制中心",
        "en": "Modern High-DPI Android Mirroring Studio",
    },
    "nav_home": {"zh": "投屏", "en": "Mirror"},
    "nav_wireless": {"zh": "无线", "en": "Wireless"},
    "nav_monitor": {"zh": "日志", "en": "Logs"},
    "nav_settings": {"zh": "设置", "en": "Settings"},
    "nav_guide": {"zh": "使用向导", "en": "Quick Guide"},
    # Common actions
    "btn_refresh": {"zh": "刷新设备", "en": "Refresh"},
    "btn_reset_adb": {"zh": "重置 ADB", "en": "Reset ADB"},
    "btn_wireless": {"zh": "无线连接", "en": "Wireless"},
    "btn_connect": {"zh": "连接", "en": "Connect"},
    "btn_reconnect": {"zh": "重连", "en": "Reconnect"},
    "btn_disconnect": {"zh": "断开", "en": "Disconnect"},
    "btn_disconnect_all": {"zh": "全部断开", "en": "Disconnect All"},
    "btn_delete": {"zh": "删除", "en": "Remove"},
    "btn_copy": {"zh": "复制日志", "en": "Copy Logs"},
    "btn_clear": {"zh": "清空", "en": "Clear"},
    "btn_close": {"zh": "关闭", "en": "Close"},
    "btn_cancel": {"zh": "取消", "en": "Cancel"},
    "btn_confirm": {"zh": "确认", "en": "Confirm"},
    "btn_guide": {"zh": "查看向导", "en": "Open Guide"},
    # Home Page - Header & Device Card
    "home_title": {"zh": "投屏配置", "en": "Mirroring Studio"},
    "home_subtitle": {
        "zh": "选择设备与画质规格，一键开启高帧率高清投屏",
        "en": "Select a device and stream profile for crisp, low-latency mirroring",
    },
    "device_card_title": {"zh": "目标设备", "en": "Target Device"},
    "device_scanning": {"zh": "正在扫描设备...", "en": "Scanning devices..."},
    "device_none_title": {"zh": "未检测到已连接的 Android 设备", "en": "No Android Device Connected"},
    "device_none_desc": {
        "zh": "请通过 USB 数据线连接手机并开启「USB 调试」，或前往「无线连接」通过 Wi-Fi 配对。",
        "en": "Connect your phone via USB with USB Debugging enabled, or pair over Wi-Fi in Wireless.",
    },
    "device_status_ready": {"zh": "已就绪", "en": "Ready"},
    "device_status_scanning": {"zh": "扫描中", "en": "Scanning"},
    "device_status_none": {"zh": "未连接", "en": "Disconnected"},
    "device_status_issue": {"zh": "需处理", "en": "Attention"},
    "device_badge_usb": {"zh": "USB 有线", "en": "USB"},
    "device_badge_wifi": {"zh": "Wi-Fi 无线", "en": "Wi-Fi"},
    "device_badge_unauthorized": {"zh": "未授权", "en": "Unauthorized"},
    "device_badge_offline": {"zh": "离线", "en": "Offline"},
    "device_wireless_suffix": {"zh": "无线", "en": "Wireless"},
    "device_unauth_banner": {
        "zh": "检测到 {count} 台设备未授权，请在手机屏幕上勾选「始终允许此电脑调试」并点击允许。",
        "en": "{count} device(s) unauthorized. Tap 'Always allow from this computer' on your phone.",
    },
    "device_offline_banner": {
        "zh": "检测到 {count} 台设备处于离线状态，请点亮并解锁手机屏幕或重新插拔数据线。",
        "en": "{count} device(s) offline. Wake & unlock your phone or reconnect the USB cable.",
    },
    "device_usb_no_adb_banner": {
        "zh": "检测到 Windows 已连接 USB 设备（{names}），但未发现 ADB 调试通道。长时间仅充电/息屏后手机可能已回退为「仅充电」模式：请点亮解锁设备，下拉通知栏将 USB 切回「文件传输 (MTP)」，或重新插拔数据线。",
        "en": "Windows detects USB device ({names}), but no ADB interface is exposed. After idle charging, Android may revert to Charging-Only: unlock your device, switch USB mode to 'File Transfer (MTP)', or replug.",
    },
    "device_usb_adb_hung_banner": {
        "zh": "检测到 Windows 已挂载 ADB USB 接口（{names}）但未响应（常见于 Windows「USB 选择性暂停」休眠或设备息屏休眠）。请点亮解锁设备后点击「重置 ADB」，或重新插拔一次；建议在 Windows 电源设置中禁用「USB 选择性暂停」。",
        "en": "Windows sees an ADB USB interface ({names}) that isn't responding (often due to Windows USB Selective Suspend or device sleep). Wake & unlock the device and click 'Reset ADB', or replug.",
    },
    "device_usb_generic_name": {"zh": "Android USB 设备", "en": "Android USB Device"},
    # Home Page - Presets
    "preset_card_title": {"zh": "快捷场景", "en": "Quick Presets"},
    "preset_smart": {"zh": "智能推荐", "en": "Smart"},
    "preset_ultra": {"zh": "极致画质", "en": "Ultra H.265"},
    "preset_gaming": {"zh": "高刷游戏", "en": "High-FPS"},
    "preset_low_latency": {"zh": "低延迟", "en": "Low Latency"},
    "preset_custom_badge": {"zh": "自定义参数", "en": "Custom"},
    "auto_config_badge": {
        "zh": "已根据 [{model} · {ram}GB RAM] 智能优化",
        "en": "Optimized for [{model} · {ram}GB RAM]",
    },
    "preset_applied_toast": {"zh": "已切换至「{name}」方案", "en": "Applied '{name}' preset"},
    # Home Page - Video & Encoding Card
    "video_card_title": {"zh": "画面与编码", "en": "Video & Encoding"},
    "lbl_resolution": {"zh": "最大分辨率", "en": "Max Resolution"},
    "lbl_resolution_desc": {
        "zh": "Native 保持手机原生分辨率，或限制长边以降低延迟",
        "en": "Keep native resolution or cap the longest edge for lower latency",
    },
    "lbl_resolution_tooltip": {
        "zh": "限制投屏视频最大边长（-m 参数），仅做等比降采样、不会超分放大超过设备原生分辨率的画面；修改后在下次启动投屏时生效。",
        "en": "Caps the video's longest edge (-m). Downscales only — never upscales past the device's native resolution. Applies on next launch.",
    },
    "lbl_fps": {"zh": "帧率上限", "en": "Max Frame Rate"},
    "lbl_codec": {"zh": "视频编码格式", "en": "Video Codec"},
    "codec_h265_title": {"zh": "H.265 (推荐)", "en": "H.265 (Rec.)"},
    "codec_h265_sub": {"zh": "高画质 · 芯片硬编", "en": "High quality · HW"},
    "codec_h264_title": {"zh": "H.264", "en": "H.264"},
    "codec_h264_sub": {"zh": "极低延迟 · 高兼容", "en": "Ultra-low latency"},
    "codec_av1_title": {"zh": "AV1", "en": "AV1"},
    "codec_av1_sub": {"zh": "需芯片硬编支持", "en": "Needs HW encoder"},
    "av1_warning_title": {"zh": "AV1 硬件编码防卡顿提醒", "en": "AV1 Hardware Encoding Notice"},
    "av1_warning_text": {
        "zh": "绝大多数主流手机芯片（如骁龙 8 全系）仅具备 AV1 硬件解码而缺少硬件编码模块。开启 AV1 可能触发 CPU 软编导致严重掉帧；日常使用强烈推荐「H.265 + 60~80 Mbps」。",
        "en": "Most mobile SoCs only support AV1 hardware decoding, not encoding. Using AV1 may fall back to CPU software encoding and cause severe lag. 'H.265 + 60–80 Mbps' is strongly recommended.",
    },
    "lbl_bitrate": {"zh": "传输码率", "en": "Video Bitrate"},
    "lbl_bitrate_desc": {
        "zh": "常规推荐 10–25 Mbps，极致画质 H.265 推荐 60–80 Mbps",
        "en": "10–25 Mbps for everyday use; 60–80 Mbps for near-lossless H.265",
    },
    "lbl_position": {"zh": "窗口位置", "en": "Position"},
    "pos_center": {"zh": "居中", "en": "Center"},
    "pos_top_left": {"zh": "左上", "en": "Top-L"},
    "pos_top_right": {"zh": "右上", "en": "Top-R"},
    # Home Page - Behavior & Window Card
    "behavior_card_title": {"zh": "核心控制", "en": "Core Controls"},
    "sw_borderless": {"zh": "无边框模式", "en": "Borderless Mode"},
    "sw_borderless_desc": {
        "zh": "隐藏边框，边缘缩放 · Alt+左键拖动",
        "en": "Edge resize · Alt+drag window",
    },
    "borderless_tip": {
        "zh": "无边框模式支持四边/四角直接拖拽等比缩放，按住 Alt + 鼠标左键 可自由拖动窗口（快捷键为左 Ctrl）。",
        "en": "Drag edges/corners to resize proportionally, or hold Alt + Left-click to move (shortcuts use Left Ctrl).",
    },
    "sw_rounded_corners": {"zh": "G2 窗口圆角", "en": "G2 Corners"},
    "corner_borderless_only": {"zh": "仅无边框生效", "en": "Borderless only"},
    "sw_rounded_corners_desc": {
        "zh": "Apple 连续曲率圆角，全屏自动还原",
        "en": "Apple G2 continuous corners; auto-squares fullscreen",
    },
    "lbl_corner_radius": {"zh": "圆角半径", "en": "Radius"},
    "lbl_corner_style": {"zh": "圆角模式", "en": "Style"},
    "corner_style_custom": {"zh": "自定义", "en": "Custom"},
    "corner_style_native": {"zh": "Win11 原生", "en": "Win11 Native"},
    "sw_smooth_bezel": {"zh": "抗锯齿超窄微边", "en": "Ultra-Slim AA Edge"},
    "sw_smooth_bezel_desc": {
        "zh": "~2px 无光晕微边，消除锯齿",
        "en": "~2px halo-free AA edge",
    },
    "sw_window_glow": {"zh": "悬浮光晕", "en": "Floating Glow"},
    "sw_window_glow_desc": {
        "zh": "四周柔光微影，营造悬浮质感",
        "en": "Soft halo & floating shadow",
    },
    "sw_screen_off": {"zh": "启动即熄屏", "en": "Turn Screen Off"},
    "sw_screen_off_desc": {
        "zh": "限无密码/已解锁（设密码易黑屏）",
        "en": "No-PIN/unlocked (PIN blanks)",
    },
    "sw_screen_off_tooltip": {
        "zh": (
            "说明：若设备设有锁屏密码，锁屏输入密码界面受 Android 系统安全保护（FLAG_SECURE）限制，"
            "电脑投屏画面会自动变黑；此时若同时开启「启动即熄屏」，会导致手机与电脑双双黑屏。\n"
            "建议：仅适用于无锁屏密码或投屏前已解锁的设备；有密码设备建议保持关闭，解锁后再按 LCtrl + O 手动熄屏。\n"
            "救场：如不慎遇到双黑屏，按 LCtrl + Shift + O 可立即重新点亮手机屏幕（或直接按手机实体电源键）。"
        ),
        "en": (
            "Note: On devices with a lock screen PIN/password, Android's FLAG_SECURE blanks the mirrored window "
            "during unlock; enabling Turn Screen Off can leave both phone and PC screens black.\n"
            "Recommended: Use only on no-PIN or already-unlocked devices. For PIN-locked devices, keep this off "
            "and press LCtrl + O after unlocking.\n"
            "Recovery: Press LCtrl + Shift + O (or the phone's Power button) anytime to turn the screen back on."
        ),
    },
    "screen_off_warning_title": {
        "zh": "启动即熄屏 · 双黑屏防坑提示",
        "en": "Turn Screen Off · Black-Screen Notice",
    },
    "screen_off_warning": {
        "zh": (
            "有锁屏密码的设备在锁屏输入密码时会触发系统黑屏保护，开启此项易致手机与电脑双双黑屏。"
            "仅建议无密码或已解锁设备使用；有密码设备建议关闭并在解锁后按 LCtrl+O 熄屏。"
            "遇双黑屏可按 LCtrl+Shift+O 立即亮屏。"
        ),
        "en": (
            "PIN-locked devices blank the unlock UI under Android security, so enabling this can cause both screens "
            "to go black. Best for unlocked/no-PIN devices, or keep off and press LCtrl+O after unlocking. "
            "Press LCtrl+Shift+O anytime to wake the screen."
        ),
    },
    "sw_stay_awake": {"zh": "保持常亮", "en": "Stay Awake"},
    "sw_stay_awake_desc": {
        "zh": "防休眠断流，推荐保持开启",
        "en": "Prevent sleep disconnects",
    },
    "sw_altsnap": {"zh": "AltSnap 拖拽辅助", "en": "AltSnap Drag Assist"},
    "sw_altsnap_desc": {
        "zh": "静默联动 Alt+左键拖动移动",
        "en": "Silent Alt + Left-click move",
    },
    "sw_altsnap_missing": {
        "zh": "未检测到 tools/AltSnap.exe（已静默降级）",
        "en": "tools/AltSnap.exe missing (gracefully degraded)",
    },
    "sw_show_log": {"zh": "投屏时切换至实时监控", "en": "Switch to Live Monitor on Start"},
    "sw_show_log_desc": {
        "zh": "关闭后自动隐藏主窗口（纯净模式），结束恢复",
        "en": "Off = Pure Mode (hide launcher while mirroring)",
    },
    "sw_print_fps": {"zh": "开启实时 FPS 性能统计", "en": "Print Live FPS Telemetry"},
    "sw_print_fps_desc": {
        "zh": "传入 --print-fps，在日志页实时监控渲染帧率",
        "en": "Pass --print-fps to monitor live rendering FPS",
    },
    "sw_smooth_pacing": {"zh": "观影防抖缓冲", "en": "Smooth Video Pacing"},
    "sw_smooth_pacing_desc": {
        "zh": "改善视频与弹幕抖动（约增 40–50ms 缓冲）",
        "en": "Smoother video & danmaku (~40–50ms buffer)",
    },
    "sw_smooth_pacing_tooltip": {
        "zh": (
            "开启后自动附加 --video-buffer=40 --audio-buffer=50 并启用 SDL_RENDER_VSYNC=1，"
            "按硬件时间戳均匀步进呈现帧，明显改善 144Hz 等高刷屏观看视频与滚动弹幕的卡顿感。\n"
            "注意：会略微增加约 40–50ms 缓冲延迟，低延迟游戏场景建议保持关闭。"
        ),
        "en": (
            "Adds --video-buffer=40 --audio-buffer=50 with SDL_RENDER_VSYNC=1 to pace frames "
            "evenly on high-refresh monitors (e.g. 144Hz) for video and scrolling danmaku.\n"
            "Note: Adds ~40–50ms buffering latency; keep off for lowest-latency gaming."
        ),
    },
    "sw_auto_exit": {"zh": "投屏关闭后退出启动器", "en": "Exit Launcher When Mirror Closes"},
    "sw_auto_exit_desc": {
        "zh": "关闭投屏窗口后自动保存设置并彻底退出程序",
        "en": "Save settings & quit when mirror closes",
    },
    "sw_remember_geo": {"zh": "记忆窗口大小与位置", "en": "Remember Window"},
    "sw_remember_geo_desc": {
        "zh": "记住上次投屏尺寸与坐标",
        "en": "Recall last size & pos",
    },
    "btn_reset_window_geo": {"zh": "重置", "en": "Reset"},
    "window_geo_saved_compact": {
        "zh": "已记忆 {w}×{h}",
        "en": "Saved {w}×{h}",
    },
    "window_geo_saved_status": {
        "zh": "已记忆：{w}×{h}（坐标 {x}, {y}）",
        "en": "Saved: {w}×{h} at ({x}, {y})",
    },
    "window_geo_saved_size_only": {
        "zh": "已记忆尺寸：{w}×{h}（位置按预设）",
        "en": "Saved size: {w}×{h} (preset position)",
    },
    "window_geo_default_status": {
        "zh": "当前为默认窗口大小与居中位置",
        "en": "Currently using default size & centered position",
    },
    "home_reset_geo_tooltip": {
        "zh": "{status} — 点击一键恢复默认窗口大小与居中位置",
        "en": "{status} — click to reset mirror window to default",
    },
    "toast_window_geo_reset": {
        "zh": "已恢复默认投屏窗口大小与位置",
        "en": "Mirror window size & position reset to default",
    },
    # Home Page - Sticky Bottom Bar
    "btn_start_mirror": {"zh": "开始投屏", "en": "Start Mirroring"},
    "btn_stop_mirror": {"zh": "停止投屏", "en": "Stop Mirroring"},
    "status_mirroring_badge": {"zh": "投屏运行中", "en": "Mirroring Active"},
    "status_ready_badge": {"zh": "准备就绪", "en": "Ready to Stream"},
    "status_no_device_badge": {"zh": "等待设备接入", "en": "Waiting for Device"},
    "shortcut_hint_short": {
        "zh": "LCtrl+F 全屏 · LCtrl+O 熄屏 · LCtrl+H 桌面",
        "en": "LCtrl+F Fullscreen · LCtrl+O Screen Off · LCtrl+H Home",
    },
    # Wireless Page
    "wireless_title": {"zh": "无线连接", "en": "Wireless Connection"},
    "wireless_subtitle": {
        "zh": "通过 USB 一键开启 TCP/IP 5555，或直接输入局域网 IP:Port 快速配对",
        "en": "Enable TCP/IP 5555 from USB in one click, or connect directly via IP:Port",
    },
    "wizard_card_title": {"zh": "一键无线投屏向导", "en": "One-Click Wireless Wizard"},
    "wizard_step_1": {"zh": "识别 IP", "en": "Detect IP"},
    "wizard_step_2": {"zh": "开启 5555", "en": "TCP/IP 5555"},
    "wizard_step_3": {"zh": "连接拔线", "en": "Connect"},
    "wizard_usb_found": {
        "zh": "已检测到 USB 设备：{device}，确保手机与电脑在同一 Wi-Fi 后即可一键开启。",
        "en": "USB device ready: {device}. Ensure phone and PC share the same Wi-Fi network.",
    },
    "wizard_usb_none": {
        "zh": "当前未检测到 USB 设备。首次使用无线投屏请先插线，或直接在下方输入手机 IP 连接。",
        "en": "No USB device detected. Plug in via USB for first-time setup, or enter IP manually below.",
    },
    "wizard_btn_start": {"zh": "一键开启无线连接", "en": "Start One-Click Wireless"},
    "wizard_btn_running": {"zh": "正在配置无线连接...", "en": "Configuring Wireless..."},
    "wizard_success_title": {"zh": "无线连接成功", "en": "Wireless Connected"},
    "wizard_success_msg": {
        "zh": "已成功连接到 {target}，现在可以拔掉 USB 数据线并直接开始投屏！",
        "en": "Connected to {target}. You can unplug the USB cable now and start mirroring!",
    },
    "manual_card_title": {"zh": "手动 IP / 端口快速连接", "en": "Manual Quick Connect"},
    "manual_ip_placeholder": {
        "zh": "输入手机 IP 或 IP:端口（如 192.168.1.100 或 192.168.1.100:5555）",
        "en": "Enter IP or IP:Port (e.g. 192.168.1.100 or 192.168.1.100:5555)",
    },
    "manual_ip_tip": {
        "zh": "提示：可在「手机设置 → 关于手机 → 状态信息」查看 WLAN IP；未填端口时默认使用 5555。",
        "en": "Tip: Find WLAN IP in Settings → About Phone → Status. Defaults to port 5555 if omitted.",
    },
    "manual_ip_empty": {"zh": "请输入有效的手机 IP 地址", "en": "Please enter a valid device IP address"},
    "connected_wifi_title": {"zh": "当前已连接的无线设备", "en": "Active Wireless Connections"},
    "connected_wifi_empty": {
        "zh": "当前没有在线的无线 ADB 设备",
        "en": "No active wireless ADB devices right now",
    },
    "history_card_title": {"zh": "历史无线设备", "en": "Wireless History"},
    "history_empty": {
        "zh": "暂无历史无线记录，连接成功后会自动保存以便下次一键重连",
        "en": "No saved wireless devices yet. Connected endpoints appear here for one-click reconnect.",
    },
    "history_last_seen": {"zh": "上次连接：{time}", "en": "Last connected: {time}"},
    "confirm_disconnect_title": {"zh": "确认断开", "en": "Confirm Disconnect"},
    "confirm_disconnect_msg": {
        "zh": "确定要断开无线设备 {device} 吗？",
        "en": "Disconnect wireless device {device}?",
    },
    "confirm_disconnect_all_msg": {
        "zh": "确定要断开全部 {count} 台已连接的无线设备吗？",
        "en": "Disconnect all {count} active wireless devices?",
    },
    # Monitor & Logs Page
    "monitor_title": {"zh": "实时监控与日志", "en": "Live Monitor & Logs"},
    "monitor_subtitle": {
        "zh": "实时查看 Scrcpy 运行状态、帧率输出与诊断信息",
        "en": "Inspect live scrcpy stream telemetry, console output, and exit diagnostics",
    },
    "metric_status": {"zh": "投屏状态", "en": "Session Status"},
    "metric_fps": {"zh": "实时帧率", "en": "Live FPS"},
    "metric_profile": {"zh": "当前推流规格", "en": "Active Profile"},
    "status_idle": {"zh": "空闲等待", "en": "Idle"},
    "status_running": {"zh": "运行中", "en": "Running"},
    "fps_disabled_hint": {"zh": "未开启 --print-fps", "en": "--print-fps off"},
    "fps_ready_idle_hint": {"zh": "已开启 --print-fps · 等待推流", "en": "--print-fps on · Idle"},
    "fps_waiting_hint": {"zh": "等待帧率上报", "en": "Waiting for frames"},
    "fps_monitoring_hint": {"zh": "实时监控中 (--print-fps)", "en": "Live (--print-fps)"},
    "fps_static_hint": {"zh": "画面静止（无新帧刷新）", "en": "Static screen (idle)"},
    "fps_static_footer": {"zh": "静止 (0 FPS)", "en": "Static (0 FPS)"},
    "log_console_title": {"zh": "控制台输出", "en": "Console Output"},
    "log_auto_scroll": {"zh": "自动滚动", "en": "Auto-scroll"},
    "log_copied_toast": {"zh": "已复制全部日志到剪贴板", "en": "Logs copied to clipboard"},
    "log_cleared_toast": {"zh": "已清空控制台日志", "en": "Console logs cleared"},
    "btn_back_home": {"zh": "调整参数", "en": "Adjust Params"},
    # Settings Page
    "settings_title": {"zh": "偏好设置", "en": "Preferences"},
    "settings_subtitle": {
        "zh": "自定义外观主题、语言偏好，并查看核心引擎与硬件环境状态",
        "en": "Customize appearance, language, and inspect read-only engine & hardware status",
    },
    "appearance_card_title": {"zh": "外观与材质", "en": "Appearance & Material"},
    "lbl_theme_mode": {"zh": "主题外观", "en": "Theme"},
    "lbl_theme_desc": {
        "zh": "浅色、深色或跟随系统，实时切换",
        "en": "Light, Dark, or Follow System instantly",
    },
    "theme_light": {"zh": "浅色", "en": "Light"},
    "theme_dark": {"zh": "深色", "en": "Dark"},
    "theme_auto": {"zh": "跟随系统", "en": "System"},
    "lbl_window_material": {"zh": "窗口材质", "en": "Window Material"},
    "lbl_window_material_desc": {
        "zh": "通透毛玻璃（推荐）、柔和磨砂或极简纯色",
        "en": "Frosted glass, soft frost / Mica, or solid flat",
    },
    "material_acrylic": {"zh": "通透毛玻璃", "en": "Frosted Glass"},
    "material_mica": {"zh": "柔和磨砂", "en": "Soft Frost"},
    "material_mica_win11": {"zh": "云母 Mica", "en": "Mica"},
    "material_solid": {"zh": "极简纯色", "en": "Solid"},
    "runtime_card_title": {"zh": "运行与监控行为", "en": "Runtime & Monitoring"},
    "lbl_language": {"zh": "界面语言", "en": "Interface Language"},
    "lbl_language_desc": {
        "zh": "所有页面、提示与设备标签实时切换",
        "en": "Live bilingual switch across all pages, hints, and device labels",
    },
    "engine_card_title": {"zh": "核心引擎状态（只读检测）", "en": "Core Engine Status (Read-Only)"},
    "engine_upgrade_note": {
        "zh": "internal/ 目录保持 100% 纯净，仅存放官方原版 scrcpy-win64 解压文件。升级官方 Scrcpy 时，直接覆盖 internal/ 内所有文件即可无痛完成升级。",
        "en": "The internal/ directory stays 100% pure for official scrcpy-win64 files only. To upgrade scrcpy, simply overwrite internal/ with the new official release.",
    },
    "engine_scrcpy_ok": {"zh": "已就绪 · {version}", "en": "Ready · {version}"},
    "engine_scrcpy_missing": {"zh": "未找到 scrcpy.exe", "en": "scrcpy.exe Not Found"},
    "engine_adb_ok": {"zh": "可用", "en": "Available"},
    "engine_adb_missing": {"zh": "未找到", "en": "Not Found"},
    "engine_altsnap_ok": {"zh": "已就绪", "en": "Available"},
    "engine_altsnap_missing": {"zh": "未安装（可选）", "en": "Missing (Optional)"},
    "engine_btn_rescan": {"zh": "重新检测", "en": "Re-detect"},
    "lbl_internal_path": {"zh": "官方引擎目录", "en": "Official Engine Path"},
    "lbl_scrcpy_core": {"zh": "Scrcpy 核心", "en": "Scrcpy Core"},
    "lbl_adb_core": {"zh": "ADB 调试桥", "en": "ADB Binary"},
    "lbl_altsnap_core": {"zh": "AltSnap 辅助", "en": "AltSnap Assist"},
    "about_card_title": {"zh": "硬件信息与关于", "en": "Hardware & About"},
    "lbl_pc_hardware": {"zh": "本机硬件环境", "en": "Host PC Hardware"},
    "pc_hardware_val": {
        "zh": "{os}  ·  {cores} 核 CPU  ·  {ram} GB 内存",
        "en": "{os}  ·  {cores} CPU Cores  ·  {ram} GB RAM",
    },
    "about_desc": {
        "zh": "Scrcpy Ultra Launcher 是为 Genymobile/scrcpy 打造的现代化桌面图形启动器，基于 PySide6 与 Fluent Design 构建。",
        "en": "Scrcpy Ultra Launcher is a modern desktop GUI wrapper for Genymobile/scrcpy, built with PySide6 and Fluent Design.",
    },
    "about_disclaimer": {
        "zh": "免责声明：本项目并非 Scrcpy 官方项目，仅作为图形界面启动器存在，全部核心投屏能力由开源项目 Genymobile/scrcpy 提供。致谢 Genymobile/scrcpy、AltSnap 与 PySide6-Fluent-Widgets。",
        "en": "Disclaimer: This project is NOT affiliated with Genymobile. It is a GUI wrapper only; all core mirroring capabilities are powered by Genymobile/scrcpy. Credits: Genymobile/scrcpy, AltSnap, and PySide6-Fluent-Widgets.",
    },
    # Tutorial Dialog
    "tutorial_window_title": {"zh": "Scrcpy Ultra 使用向导", "en": "Scrcpy Ultra Quick Guide"},
    "tutorial_header": {"zh": "欢迎使用 Scrcpy Ultra", "en": "Welcome to Scrcpy Ultra"},
    "tutorial_dont_show": {"zh": "下次启动不再自动显示", "en": "Don't show automatically on startup"},
    "tutorial_skip": {"zh": "跳过", "en": "Skip"},
    "tutorial_prev": {"zh": "上一页", "en": "Previous"},
    "tutorial_next": {"zh": "下一页", "en": "Next"},
    "tutorial_finish": {"zh": "开始使用", "en": "Get Started"},
    "tutorial_page_indicator": {"zh": "{current} / {total}", "en": "{current} / {total}"},
    # Runtime Logs & Notifications
    "log_hotplug_started": {"zh": "[INFO] 设备热插拔监听已启动", "en": "[INFO] Device hotplug monitor started"},
    "log_hotplug_triggered": {
        "zh": "[INFO] 检测到设备状态变化，正在自动刷新...",
        "en": "[INFO] Device state change detected, refreshing...",
    },
    "log_refreshing": {"zh": "[INFO] 正在刷新设备列表...", "en": "[INFO] Refreshing device list..."},
    "log_resetting_adb": {
        "zh": "[INFO] 正在深度重置 ADB 服务（kill-server / start-server）并重新枚举 USB...",
        "en": "[INFO] Resetting ADB daemon (kill-server / start-server) and rescanning USB...",
    },
    "log_adb_recovered": {
        "zh": "[INFO] 已通过自动唤醒/重置 ADB 成功恢复设备连接！",
        "en": "[INFO] Device connection recovered automatically after ADB reset!",
    },
    "toast_adb_recovered": {
        "zh": "已自动重置 ADB 并恢复设备连接",
        "en": "ADB reset succeeded — device reconnected",
    },
    "log_found_devices": {"zh": "[INFO] 检测到 {count} 台就绪设备", "en": "[INFO] Found {count} ready device(s)"},
    "log_no_device": {"zh": "[WARN] 未检测到可用设备", "en": "[WARN] No ready devices found"},
    "log_device_offline": {
        "zh": "[WARN] 检测到离线设备 ({devices})，请点亮并解锁手机屏幕。",
        "en": "[WARN] Offline device(s) detected ({devices}). Please wake and unlock the screen.",
    },
    "log_device_unauth": {
        "zh": "[WARN] 检测到未授权设备 ({devices})，请在手机端点击「始终允许此电脑调试」。",
        "en": "[WARN] Unauthorized device(s) detected ({devices}). Please allow USB debugging on phone.",
    },
    "log_adb_not_found": {
        "zh": "[ERROR] 未找到 ADB 程序，请检查 internal/adb.exe 或系统 PATH。",
        "en": "[ERROR] ADB binary not found. Please check internal/adb.exe or system PATH.",
    },
    "log_adb_timeout": {"zh": "[ERROR] ADB 命令执行超时。", "en": "[ERROR] ADB command timed out."},
    "log_scan_failed": {"zh": "[ERROR] 扫描设备失败: {e}", "en": "[ERROR] Failed to scan devices: {e}"},
    "log_auto_select": {
        "zh": "[INFO] 已自动选中无线设备: {name}",
        "en": "[INFO] Auto-selected wireless device: {name}",
    },
    "log_using_saved_params": {
        "zh": "[INFO] 已加载上次保存的自定义投屏参数",
        "en": "[INFO] Loaded previously saved custom streaming parameters",
    },
    "log_autoconfig_summary": {
        "zh": "[AutoConfig] 设备: {model} | 屏幕: {screen} | PC 内存: {ram}GB",
        "en": "[AutoConfig] Device: {model} | Screen: {screen} | PC RAM: {ram}GB",
    },
    "log_autoconfig_recommend": {
        "zh": "[AutoConfig] 智能推荐: {res} | {fps} | {bitrate}M | {codec}",
        "en": "[AutoConfig] Recommended: {res} | {fps} | {bitrate}M | {codec}",
    },
    "log_altsnap_started": {
        "zh": "[INFO] AltSnap 已静默启动（按住 Alt + 左键可拖动无边框窗口）",
        "en": "[INFO] AltSnap started silently (Hold Alt + Left-click to drag borderless window)",
    },
    "log_altsnap_running": {
        "zh": "[INFO] 检测到 AltSnap 已在运行",
        "en": "[INFO] AltSnap is already running",
    },
    "log_altsnap_stopped": {
        "zh": "[INFO] 已停止由启动器拉起的 AltSnap 辅助进程",
        "en": "[INFO] Stopped launcher-managed AltSnap helper",
    },
    "log_altsnap_missing": {
        "zh": "[INFO] 未检测到 tools/AltSnap.exe，跳过窗口拖拽辅助",
        "en": "[INFO] tools/AltSnap.exe not found, skipping drag helper",
    },
    "log_wireless_detecting_ip": {
        "zh": "[INFO] 正在通过 USB 设备 {device} 获取局域网 IP...",
        "en": "[INFO] Detecting WLAN IP via USB device {device}...",
    },
    "log_wireless_ip_found": {
        "zh": "[INFO] 已识别手机 IP: {ip}",
        "en": "[INFO] Detected device IP: {ip}",
    },
    "log_wireless_ip_failed": {
        "zh": "[WARN] 无法自动识别 WLAN IP，请在下方手动输入手机 IP。",
        "en": "[WARN] Could not auto-detect WLAN IP. Please enter the phone IP manually.",
    },
    "log_wireless_tcpip": {
        "zh": "[INFO] 正在对 {device} 开启 TCP/IP 5555 模式...",
        "en": "[INFO] Enabling TCP/IP 5555 mode on {device}...",
    },
    "log_wireless_wait": {
        "zh": "[INFO] 等待 2 秒让设备重启无线 ADB...",
        "en": "[INFO] Waiting 2 seconds for ADB daemon restart...",
    },
    "log_wireless_connecting": {
        "zh": "[INFO] 正在连接无线设备 {target}...",
        "en": "[INFO] Connecting to wireless target {target}...",
    },
    "log_wireless_connected": {
        "zh": "[INFO] 已成功连接到 {target}",
        "en": "[INFO] Successfully connected to {target}",
    },
    "log_wireless_failed": {
        "zh": "[WARN] 无线连接失败: {output}",
        "en": "[WARN] Wireless connection failed: {output}",
    },
    "log_wireless_disconnected": {
        "zh": "[INFO] 已断开无线设备: {device}",
        "en": "[INFO] Disconnected wireless device: {device}",
    },
    "log_wireless_disconnected_all": {
        "zh": "[INFO] 已断开所有无线设备",
        "en": "[INFO] Disconnected all wireless devices",
    },
    "log_no_valid_device": {
        "zh": "[ERROR] 当前未选择有效设备，无法启动投屏。",
        "en": "[ERROR] No valid device selected to start mirroring.",
    },
    "log_scrcpy_not_found": {
        "zh": "[ERROR] 未找到官方 scrcpy 核心程序: {path}",
        "en": "[ERROR] Official scrcpy core executable not found: {path}",
    },
    "log_scrcpy_launched": {"zh": "[INFO] Scrcpy 投屏已启动！", "en": "[INFO] Scrcpy mirroring started!"},
    "log_rounder_attached": {
        "zh": "[INFO] 已为无边框投屏窗口启用圆角与自由缩放（半径 {radius}px，抗锯齿微边框: {bezel}）",
        "en": "[INFO] Rounded corners & 8-way resize active on borderless mirror window (radius {radius}px, slim bezel: {bezel})",
    },
    "log_rounder_attached_native": {
        "zh": "[INFO] 已为无边框投屏窗口启用 Win11 原生抗锯齿圆角与自由缩放",
        "en": "[INFO] Win11 native rounded corners & 8-way resize active on borderless mirror window",
    },
    "log_borderless_resizer_attached": {
        "zh": "[INFO] 已为无边框投屏窗口启用四边/四角自由等比缩放",
        "en": "[INFO] 8-way proportional edge/corner resize active on borderless mirror window",
    },
    "log_scrcpy_stopping": {
        "zh": "[INFO] 正在停止当前投屏会话...",
        "en": "[INFO] Stopping active mirroring session...",
    },
    "log_handshake_auto_retry": {
        "zh": "[INFO] 检测到连接握手错位，正在清理残留隧道并自动重连...",
        "en": "[INFO] Stream handshake mismatch detected; cleaning stale tunnel and auto-reconnecting...",
    },
    "log_scrcpy_pure_mode": {
        "zh": "[INFO] 纯净模式：主窗口已自动隐藏，关闭投屏窗口后将自动恢复。",
        "en": "[INFO] Pure Mode: Launcher hidden; it will restore once the mirror window closes.",
    },
    "log_scrcpy_exited_ok": {
        "zh": "[INFO] 投屏已正常结束。",
        "en": "[INFO] Mirroring session exited normally.",
    },
    "log_scrcpy_exited_err": {
        "zh": "[WARN] 投屏异常结束，退出代码: {code}",
        "en": "[WARN] Mirroring exited abnormally with code: {code}",
    },
    "log_launch_failed": {
        "zh": "[ERROR] Scrcpy 启动失败: {e}",
        "en": "[ERROR] Failed to launch scrcpy: {e}",
    },
    "toast_scrcpy_missing": {
        "zh": "未在 internal/ 目录找到官方 scrcpy.exe，请先解压官方 Scrcpy 压缩包。",
        "en": "Official scrcpy.exe not found in internal/. Please extract the official scrcpy release.",
    },
    "toast_no_device": {
        "zh": "请先连接并选择一台可用设备",
        "en": "Please connect and select an available device first",
    },
    "toast_mirror_ended_err": {
        "zh": "投屏异常退出（代码 {code}），请查看监控日志中的排查建议。",
        "en": "Mirroring exited abnormally (code {code}). Check Monitor & Logs for diagnostics.",
    },
    "toast_engine_refreshed": {
        "zh": "核心引擎状态已刷新",
        "en": "Core engine status refreshed",
    },
    "diag_code_1": {
        "zh": (
            "[!] 诊断（退出代码 1）：启动失败或当前设备不支持所选编码器/参数。\n"
            "    建议尝试将视频编码切换为 H.264，或降低分辨率（如 1080P）后重新连接。"
        ),
        "en": (
            "[!] Diagnostic (Exit Code 1): Startup failed or encoder/parameter unsupported.\n"
            "    Try switching Video Codec to H.264 or lowering resolution (e.g. 1080P)."
        ),
    },
    "diag_code_1_h264": {
        "zh": (
            "[!] 诊断（退出代码 1）：H.264 投屏启动失败或当前分辨率/帧率参数不被设备支持。\n"
            "    建议尝试降低最大分辨率（如 1080P）或帧率上限（如 60 fps），并检查手机端 USB 调试权限。"
        ),
        "en": (
            "[!] Diagnostic (Exit Code 1): H.264 mirroring failed to start or resolution/FPS unsupported.\n"
            "    Try lowering Max Resolution (e.g. 1080P) or Max FPS (e.g. 60 fps), and verify USB Debugging permissions."
        ),
    },
    "diag_code_1_handshake": {
        "zh": (
            "[!] 诊断（退出代码 1）：ADB 隧道 / 流握手错位（通常由快速重启或残留连接引起）。\n"
            "    建议重新点击「开始投屏」，或短暂重新插拔 USB 数据线后再试。"
        ),
        "en": (
            "[!] Diagnostic (Exit Code 1): ADB tunnel / stream handshake mismatch (typically caused by rapid restart or stale socket).\n"
            "    Try clicking 'Start Mirroring' again or briefly replugging the USB cable."
        ),
    },
    "diag_code_2": {
        "zh": (
            "============================================================\n"
            "[!] 诊断（退出代码 2）：设备连接意外断开 / 离线 (offline)。\n"
            "    常见原因与排查方案：\n"
            "    1. 【保持常亮】：建议开启「保持常亮（防休眠断开）」，防止息屏后系统中止后台推流。\n"
            "    2. 【OPPO / ColorOS / vivo 必备设置】：\n"
            "       • 开发者选项中开启「禁止权限监控」和「停用 adb 授权超时功能」；\n"
            "       • 将默认 USB 配置改为「文件传输 (MTP)」而非仅充电；\n"
            "       • 电池耗电管理中允许后台运行，避免系统杀进程。\n"
            "    3. 【降低负载】：高规格（Native + 120fps + H.265）可能触发温控，建议先用 1080P + 60fps + H.264 验证稳定性。\n"
            "    4. 【线材与接口】：尽量直连主板后置 USB 接口，避免松动扩展坞。\n"
            "============================================================"
        ),
        "en": (
            "============================================================\n"
            "[!] Diagnostic (Exit Code 2): Device unexpectedly disconnected / offline.\n"
            "    Troubleshooting checklist:\n"
            "    1. [Stay Awake]: Enable 'Stay Awake' to prevent sleep-induced stream drops.\n"
            "    2. [OPPO / ColorOS / vivo]:\n"
            "       • Enable 'Disable permission monitoring' & 'Disable adb authorization timeout' in Developer Options;\n"
            "       • Switch USB mode from Charging Only to File Transfer (MTP);\n"
            "       • Allow background activity in Battery settings.\n"
            "    3. [Reduce Load]: High specs (Native + 120fps + H.265) can trigger thermal throttling. Test 1080P + 60fps + H.264 first.\n"
            "    4. [Cable & Port]: Prefer rear motherboard USB ports over loose hubs.\n"
            "============================================================"
        ),
    },
}

TUTORIAL_PAGES: dict[str, list[dict[str, str]]] = {
    "zh": [
        {
            "title": "连接模式概览",
            "content": (
                "1. 有线模式 (USB)：\n"
                "无需网络，延迟最低，画质最高。使用数据线连接电脑并开启 USB 调试即可即插即用。\n\n"
                "2. 无线模式 (Wi-Fi)：\n"
                "需手机与电脑处于同一局域网 Wi-Fi 下。摆脱线缆束缚，支持历史设备一键重连。"
            ),
        },
        {
            "title": "手机端准备工作",
            "content": (
                "开启 USB 调试步骤：\n"
                "1. 手机设置 → 关于手机 → 连续点击 7 次【版本号】开启开发者模式。\n"
                "2. 返回设置 → 开发者选项 → 开启【USB 调试】。\n"
                "3. 连接电脑弹出授权框时，勾选【始终允许】并点击【允许】。\n\n"
                "OPPO / ColorOS / vivo 特别提示：\n"
                "请在开发者选项开启【禁止权限监控】与【停用 adb 授权超时功能】，将默认 USB 改为【文件传输】，并保持本软件【保持常亮】开启。"
            ),
        },
        {
            "title": "一键无线投屏",
            "content": (
                "首次配对推荐先插一次 USB 线：\n"
                "1. 插上 USB 线，确认主页已识别到手机。\n"
                "2. 切换至左侧【无线连接】页，点击【一键开启无线连接】。\n"
                "3. 自动识别 IP 并开启 TCP/IP 5555 成功后，拔掉数据线即可无线投屏。\n\n"
                "提示：如果已知手机局域网 IP（或 Android 11+ 无线调试端口），也可直接手动输入 IP:Port 连接。"
            ),
        },
        {
            "title": "快捷键与无边框拖拽",
            "content": (
                "为避免与 AltSnap 拖拽冲突，投屏修饰键已统一设为左侧 Ctrl (LCtrl)：\n\n"
                "• LCtrl + F ：切换全屏模式\n"
                "• LCtrl + O ：关闭手机屏幕（有锁屏密码建议解锁后再按，避免双黑屏）\n"
                "• LCtrl + Shift + O ：立即重新点亮手机屏幕（遇双黑屏时快速救场）\n"
                "• LCtrl + P ：点亮 / 休眠电源键\n"
                "• LCtrl + H ：返回手机桌面 (Home)\n"
                "• 拖拽四边 / 四角 ：无边框模式下自由等比缩放投屏窗口\n"
                "• Alt + 鼠标左键 ：自由拖动无边框投屏窗口\n\n"
                "默认已开启无边框模式与 AltSnap 窗口拖拽辅助，享受极简桌面悬浮体验。"
            ),
        },
    ],
    "en": [
        {
            "title": "Connection Modes",
            "content": (
                "1. Wired Mode (USB):\n"
                "Lowest latency and highest bitrate without Wi-Fi dependency. Just plug in with USB Debugging enabled.\n\n"
                "2. Wireless Mode (Wi-Fi):\n"
                "Requires phone and PC on the same Wi-Fi network. Cable-free convenience with saved one-click reconnect history."
            ),
        },
        {
            "title": "Phone Preparation",
            "content": (
                "How to enable USB Debugging:\n"
                "1. Open Settings → About Phone → tap [Build Number] 7 times to unlock Developer Options.\n"
                "2. Go to Developer Options → enable [USB Debugging].\n"
                "3. When connected to PC, check [Always allow] and tap [Allow].\n\n"
                "OPPO / ColorOS / vivo Tip:\n"
                "Enable [Disable permission monitoring] and [Disable adb authorization timeout], set USB mode to [File Transfer], and keep [Stay Awake] enabled."
            ),
        },
        {
            "title": "One-Click Wireless Setup",
            "content": (
                "First-time setup with USB:\n"
                "1. Connect your phone via USB so the launcher detects it.\n"
                "2. Open the [Wireless] tab and click [Start One-Click Wireless].\n"
                "3. Once TCP/IP 5555 connects, unplug the USB cable and stream over Wi-Fi!\n\n"
                "Tip: You can also enter an IP or custom IP:Port directly in the Manual Quick Connect card."
            ),
        },
        {
            "title": "Shortcuts & Borderless Drag",
            "content": (
                "Shortcut modifier is bound to Left Ctrl (LCtrl) to avoid conflicts with AltSnap:\n\n"
                "• LCtrl + F : Toggle Fullscreen\n"
                "• LCtrl + O : Turn phone screen off (recommended after unlocking PIN-locked devices)\n"
                "• LCtrl + Shift + O : Turn phone screen back on (quick recovery from dual black screen)\n"
                "• LCtrl + P : Power / Wake screen\n"
                "• LCtrl + H : Navigate Home\n"
                "• Drag edges / corners : Proportionally resize the borderless mirror window\n"
                "• Alt + Left-click : Freely drag the borderless mirror window\n\n"
                "Borderless Mode and AltSnap Drag Assist are enabled by default for a sleek floating desktop experience."
            ),
        },
    ],
}


class I18n:
    """Lightweight translation lookup holder."""

    def __init__(self, language: str = "zh") -> None:
        self._lang = "en" if language == "en" else "zh"

    @property
    def lang(self) -> str:
        return self._lang

    def set_language(self, language: str) -> None:
        self._lang = "en" if language == "en" else "zh"

    def t(self, key: str, **kwargs: Any) -> str:
        entry = TRANSLATIONS.get(key)
        if not entry:
            return key
        text = entry.get(self._lang) or entry.get("zh") or key
        if kwargs:
            try:
                return text.format(**kwargs)
            except Exception:
                return text
        return text

    def tutorial_pages(self) -> list[dict[str, str]]:
        return TUTORIAL_PAGES.get(self._lang, TUTORIAL_PAGES["zh"])
