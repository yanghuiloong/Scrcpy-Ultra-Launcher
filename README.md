<p align="center">
  <img src="assets/icon.png" alt="Scrcpy Ultra Launcher" width="128">
</p>

<h1 align="center">Scrcpy Ultra Launcher</h1>

<p align="center">
  <strong>为 Scrcpy 打造的现代化 Fluent Design 图形界面启动器</strong><br>
  <em>A Modern PySide6 + Fluent Design GUI Launcher for Scrcpy</em>
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://github.com/Genymobile/scrcpy"><img src="https://img.shields.io/badge/Scrcpy-v2.0%2B-4CAF50?logo=android&logoColor=white" alt="Scrcpy"></a>
  <a href="https://qfluentwidgets.com/"><img src="https://img.shields.io/badge/GUI-PySide6%20%2B%20Fluent-0078D4?logo=qt&logoColor=white" alt="PySide6 Fluent"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue" alt="License"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/4K%20%7C%20165FPS%20%7C%20H.265%20%7C%20AV1-Supported-success" alt="4K 165FPS H.265 AV1">
</p>

---

## 📖 简介

**Scrcpy Ultra Launcher** 是一个为 [Scrcpy](https://github.com/Genymobile/scrcpy) 量身打造的现代化桌面控制中心，基于 **PySide6 + PySide6-Fluent-Widgets** 构建，融合 Apple 极简卡片质感与 Windows 11 Fluent Design 交互体验。

通过全异步无卡顿线程架构、场景快捷预设、一键无线 TCP/IP 向导以及默认开启的无边框悬浮体验，让您告别繁琐命令行，一键享受 **原生/4K/3K/2K 分辨率**、**165Hz/144Hz/120Hz 高刷** 与 **H.265 高码率** 的极清低延迟投屏。

> **⚠️ 声明 / Disclaimer**
>
> 本项目**并非** Scrcpy 官方项目。它仅仅是一个**图形界面启动器 (GUI Wrapper)**，核心投屏功能完全依赖于 [Genymobile/scrcpy](https://github.com/Genymobile/scrcpy)。
>
> *This project is a GUI wrapper, NOT scrcpy itself. All mirroring features are powered by Genymobile/scrcpy.*

---

## ✨ 功能特性

| 功能 | 描述 |
|------|------|
| 🎨 **Bento 磨砂控制中心** | 无侧边栏紧凑小窗（`780×580` 零滚动）+ 顶部 Apple 分段胶囊导航，支持 **浅色 / 深色 / 跟随系统** 与 **通透毛玻璃 / 柔和磨砂 / 极简纯色** 实时无卡顿切换 |
| ⚡ **全异步流畅体验** | ADB 热插拔监听、设备扫描、无线配对与 Scrcpy 日志流全部运行在独立 `QThread`，主线程零卡顿 |
| 🎛️ **场景快捷预设** | 内置「智能推荐」「极致画质 H.265 (60M)」「高刷游戏」「低延迟流畅」一键联动，并支持自由微调 |
| 🪟 **G2 连续曲率圆角** | 默认开启 `--window-borderless` 与 Apple G2 连续曲率圆角（8–48px 实时调节 + ~2px 无光晕抗锯齿微边 + 全屏自动还原），支持鼠标拖拽四边/四角等比缩放，并联动 `tools/AltSnap.exe` 实现 `Alt + 左键` 自由拖动 |
| 🔌 **热插拔与断联自愈** | 后台二进制 `adb track-devices` 热插拔 + Windows USB PnP 检测，支持长时间仅充电/息屏休眠后自动唤醒与一键深度重置 ADB |
| 📡 **无线连接与历史** | 一键 USB → IP 识别 → TCP/IP 5555 向导 + 手动 `IP:Port` 连接 + 历史设备一键重连/断开管理 |
| 🧠 **硬件智能推荐** | 根据本机内存与手机物理分辨率自动推荐最佳方案（高配 `2K/60fps/20M/H.265`，通用 `1080P/60fps/10M/H.264`） |
| 📝 **监控与实时日志** | 实时显示会话时长、FPS 指标、分级着色等宽日志、退出码智能诊断（含 OPPO/ColorOS 指南）、复制与清空 |
| 🌍 **中英双语** | 支持 中文 / English 全页面实时切换 |

### 支持的参数选项

- **分辨率**: Native (原生) / 4K (3840) / 3K (3200) / 2K (2560) / 1080P (1920) / 720P (1280)
- **帧率**: 30 / 60 / 90 / 120 / 144 / 165 fps
- **编码**: H.265 (高画质推荐) / H.264 (低延迟兼容) / AV1 (需手机芯片硬件编码支持)
- **码率**: 4–100 Mbps 滑块宽幅可调
- **行为与窗口**: 无边框模式（默认开启）、启动即熄屏、保持常亮、AltSnap 拖拽辅助、投屏时切换日志/纯净隐藏模式、实时 FPS 打印、投屏关闭自动退出、窗口位置（居中/左上/右上）

> 💡 **画质与流畅度推荐（防卡顿提示）**：
> 目前移动端绝大多数主流芯片（包括高通骁龙 8 全系、苹果 A 系列）仅配备了 AV1 硬件**解码**能力，而**缺少 AV1 硬件编码模块**。若在不支持 AV1 硬编的手机上开启 AV1，会触发手机 CPU 软编导致操作严重掉帧卡顿。日常使用**强烈推荐选择 `H.265` + `60~80 Mbps` 码率**，可直接调用芯片硬件 ASIC 极速流水线，享受微秒级延迟与近无损画质！

---

## 📦 安装部署

本项目保持 `internal/` 目录 **100% 纯净**，支持将官方 Scrcpy 压缩包直接解压至 `internal/` 目录运行，无需重命名核心文件。

### 快速安装

1. 下载 [Scrcpy 官方原版](https://github.com/Genymobile/scrcpy/releases) (v2.0+) 压缩包并解压
2. 将解压出的全部官方文件放入本项目的 `internal/` 文件夹中（原版 `scrcpy.exe` 无需重命名）
3. 运行根目录的 `scrcpy.exe`（或在开发环境中通过虚拟环境运行 `.\.venv\Scripts\python.exe main.py`）

### 目录结构

```text
Scrcpy-Ultra-Launcher/
├── scrcpy.exe           ← 本启动器单文件程序 (PyInstaller 打包产物)
├── config.json          ← 用户配置文件 (自动生成并向后兼容)
├── main.py              ← 源码启动入口
├── core/                ← 业务逻辑层（路径/配置/ADB/Scrcpy/硬件推荐/AltSnap/多语言）
├── ui/                  ← PySide6 + Fluent Design 界面层（主题/组件/四大页面/主窗口）
├── icon.ico             ← 程序图标
├── assets/              ← 静态资源 (Logo 等)
├── tools/               ← 外部辅助工具 (AltSnap.exe 等，不存在时自动静默降级)
└── internal/            ← ★ 100% 官方 Scrcpy 原版解压目录 (仅只读调用，覆盖即可无痛升级)
    ├── scrcpy.exe
    ├── scrcpy-server
    ├── adb.exe
    ├── *.dll
    └── ...
```

---

## 🔄 Scrcpy 官方版本升级

> **本启动器对 `internal/` 仅做只读调用，绝不写入任何自定义文件，支持无痛覆盖升级！**

当 Scrcpy 官方发布新版本时，您只需：

1. 下载最新版 [Scrcpy Release](https://github.com/Genymobile/scrcpy/releases)
2. 解压并直接**覆盖** `internal/` 目录中的所有文件
3. 保留根目录的启动器 `scrcpy.exe` 和 `config.json` **不动**
4. 重启启动器，可在「偏好设置 → 核心引擎状态」中查看自动识别到的新版 Scrcpy 版本号

---

## 🛠️ 开发与打包构建（推荐虚拟环境隔离）

### 环境要求

- Python 3.10+（推荐 Python 3.11）
- Windows 10 / 11

### 1. 创建独立虚拟环境并安装依赖

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. 开发环境运行

```powershell
# 确保 internal/ 目录中已有官方原版 scrcpy.exe 与 adb.exe
.\.venv\Scripts\python.exe main.py
```

### 3. 使用优化后的 Spec 单文件打包

`scrcpy.spec` 已自动打包 `icon.ico` 与 `assets/`、保留 `QtSvg`/`QtXml` 矢量图标支持，并排除了未使用的重型 Qt 模块（如 `QtWebEngine`、`Qt3D`、`QtMultimedia`、`QtQuick`、`QtSql`、`QtCharts` 等）：

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm scrcpy.spec
```

打包完成后，将 `dist\scrcpy.exe` 复制到项目根目录即可与同级 `internal/`、`tools/`、`config.json` 配合运行。

---

## 🎯 场景参数参考

| 场景预设 | 分辨率 | 帧率 | 码率 | 编码 |
|----------|--------|------|------|------|
| **智能推荐（高配）** | 2K (2560) | 60 fps | 20 Mbps | H.265 |
| **智能推荐（通用）** | 1080P (1920) | 60 fps | 10 Mbps | H.264 |
| **极致画质** | Native | 60 fps | 60 Mbps | H.265 |
| **高刷游戏** | 1080P (1920) | 120 fps | 25 Mbps | H.264 |
| **低延迟流畅** | 720P (1280) | 60 fps | 8 Mbps | H.264 |

---

## 🤝 致谢

- **[Genymobile/scrcpy](https://github.com/Genymobile/scrcpy)** — 强大的 Android 投屏核心引擎
- **[PySide6-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)** — 优雅的 Fluent Design Qt 组件库
- **[AltSnap](https://github.com/RamonUnch/AltSnap)** — 轻量级无边框窗口拖拽辅助工具
- **[psutil](https://github.com/giampaolo/psutil)** — 跨平台系统硬件与进程检测库

---

## 📄 许可证

本项目基于 [MIT License](LICENSE) 开源。
