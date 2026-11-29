# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller single-file build specification for Scrcpy Ultra Launcher.

Output: dist/scrcpy.exe (copy to project root alongside internal/, tools/, config.json)
NOTE:
- Keeps PySide6.QtSvg, PySide6.QtSvgWidgets, and PySide6.QtXml so FluentIcon renders cleanly.
- Excludes heavy unused Qt modules (QtWebEngine, Qt3D, QtMultimedia, QtQuick/Qml, QtSql, QtCharts, etc.)
  to keep single-file size lean and startup fast.
- Never bundles internal/ or tools/ inside the EXE so official scrcpy remains 100% upgradeable by overwrite.
"""

EXCLUDED_MODULES = [
    # Legacy GUI stack
    'tkinter',
    '_tkinter',
    'customtkinter',
    # Heavy unused Qt6 modules (QtSvg / QtSvgWidgets / QtXml are intentionally retained!)
    'PySide6.QtWebEngine',
    'PySide6.QtWebEngineCore',
    'PySide6.QtWebEngineWidgets',
    'PySide6.QtWebEngineQuick',
    'PySide6.QtWebChannel',
    'PySide6.QtWebSockets',
    'PySide6.Qt3DCore',
    'PySide6.Qt3DRender',
    'PySide6.Qt3DInput',
    'PySide6.Qt3DLogic',
    'PySide6.Qt3DAnimation',
    'PySide6.Qt3DExtras',
    'PySide6.QtMultimedia',
    'PySide6.QtMultimediaWidgets',
    'PySide6.QtSpatialAudio',
    'PySide6.QtQuick',
    'PySide6.QtQuickWidgets',
    'PySide6.QtQuickControls2',
    'PySide6.QtQuick3D',
    'PySide6.QtQml',
    'PySide6.QtSql',
    'PySide6.QtCharts',
    'PySide6.QtDataVisualization',
    'PySide6.QtGraphs',
    'PySide6.QtGraphsWidgets',
    'PySide6.QtPdf',
    'PySide6.QtPdfWidgets',
    'PySide6.QtSensors',
    'PySide6.QtPositioning',
    'PySide6.QtLocation',
    'PySide6.QtBluetooth',
    'PySide6.QtNfc',
    'PySide6.QtRemoteObjects',
    'PySide6.QtTextToSpeech',
    'PySide6.QtScxml',
    'PySide6.QtStateMachine',
    'PySide6.QtVirtualKeyboard',
    'PySide6.QtDesigner',
    'PySide6.QtHelp',
    'PySide6.QtTest',
    'PySide6.QtSerialPort',
    'PySide6.QtSerialBus',
    'PySide6.QtNetworkAuth',
    'PySide6.QtHttpServer',
    'PySide6.QtConcurrent',
    # Unused dev/test libraries
    'matplotlib',
    'pytest',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('icon.ico', '.'),
        ('assets', 'assets'),
    ],
    hiddenimports=[
        'PySide6.QtSvg',
        'PySide6.QtSvgWidgets',
        'PySide6.QtXml',
        'qfluentwidgets',
        'qframelesswindow',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDED_MODULES,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='scrcpy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
)
