# -*- mode: python ; coding: utf-8 -*-
# ESO Log Tail GUI: onedir, windowed. Build with: pyinstaller esolog-tail.spec

import os
import re
import sys

# The app's own modules, for what the spec reads of them: the picture
# readers a build leaves out, and the version on Windows and macOS
sys.path.insert(0, os.path.join(SPECPATH, 'src'))
from gui.picture_readers import left_out

_icon = ['icon.ico'] if os.path.exists('icon.ico') else []

a = Analysis(
    ['src/esolog_gui.py'],
    pathex=['src'],
    binaries=[],
    # Bundled data: ability icons (scripts/extract_ability_icons.py), the
    # ESO-Hub link maps (scripts/generate_esohub_links.py), poison names,
    # armor weights and weapon types (scripts/generate_poison_names.py,
    # scripts/generate_armor_weights.py, scripts/generate_weapon_types.py)
    # food and drink buff ids (scripts/generate_food_buffs.py), the sets'
    # penetration and crit bonuses (scripts/generate_set_offense.py), the
    # trials' and arenas' art (scripts/extract_instance_art.py) and the walls
    # and grey pictures of the game's maps (scripts/extract_map_outlines.py).
    # CI has each built bundle read every table (src/self_check.py, issue
    # #237): a table added here needs an entry in its TABLES, which a unit
    # test asks for.
    # The changelog is bundled for the Recent changes window
    # (src/change_history.py, issue #290), which reads it beside data/
    datas=([('icon.ico', '.')] if os.path.exists('icon.ico') else [])
          + [('CHANGELOG.md', '.')]
          + [(d, d) for d in ('data/icons/abilities', 'data/esohub', 'data/items',
                              'data/buffs', 'data/skills', 'data/sets',
                              'data/art/instances', 'data/maps') if os.path.isdir(d)],
    hiddenimports=[
        'app_config',
        'app_startup',
        'banner_capture',
        'desktop_duplication',
        'engine_events',
        'esolog_tail',
        'fight_history',
        'game_window',
        'gear_set_data',
        'gear_set_database',
        'gui',
        'gui.banner_burst',
        'gui.engine_worker',
        'gui.fight_render',
        'gui.main_window',
        'gui.settings_dialog',
        'log_archiver',
        'log_freshness',
        'log_open',
        'recycle_bin',
        'self_check',
        'split_retention',
        'version',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Build-time-only libraries
        'pandas', 'numpy', 'openpyxl', 'PIL',
        'tkinter',
        # Unused Qt modules (keep the bundle lean)
        'PySide6.Qt3DAnimation', 'PySide6.Qt3DCore', 'PySide6.Qt3DExtras',
        'PySide6.Qt3DInput', 'PySide6.Qt3DLogic', 'PySide6.Qt3DRender',
        'PySide6.QtBluetooth', 'PySide6.QtCharts', 'PySide6.QtConcurrent',
        'PySide6.QtDataVisualization', 'PySide6.QtDesigner', 'PySide6.QtHelp',
        'PySide6.QtLocation', 'PySide6.QtMultimedia',
        # QtNetwork: the update check uses urllib. Left in, its hook bundles
        # whichever OpenSSL DLLs are on the build machine's PATH.
        'PySide6.QtMultimediaWidgets', 'PySide6.QtNetwork', 'PySide6.QtNetworkAuth',
        'PySide6.QtNfc', 'PySide6.QtOpenGL', 'PySide6.QtOpenGLWidgets',
        'PySide6.QtPdf', 'PySide6.QtPdfWidgets', 'PySide6.QtPositioning',
        'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuick3D',
        'PySide6.QtQuickControls2', 'PySide6.QtQuickWidgets',
        'PySide6.QtRemoteObjects', 'PySide6.QtScxml', 'PySide6.QtSensors',
        'PySide6.QtSerialBus', 'PySide6.QtSerialPort', 'PySide6.QtSpatialAudio',
        'PySide6.QtSql', 'PySide6.QtStateMachine', 'PySide6.QtSvg',
        'PySide6.QtSvgWidgets', 'PySide6.QtTest', 'PySide6.QtTextToSpeech',
        'PySide6.QtUiTools', 'PySide6.QtWebChannel', 'PySide6.QtWebEngineCore',
        'PySide6.QtWebEngineQuick', 'PySide6.QtWebEngineWidgets',
        'PySide6.QtWebSockets', 'PySide6.QtXml',
    ],
    noarchive=False,
    optimize=0,
)
# The bundled data's game version and each table's date
# (scripts/stamp_data_version.py), for the staleness check and About. A
# build without it would ship a check that can never say the game is newer,
# so its absence stops the build
if not os.path.exists('data/version.json'):
    raise SystemExit('data/version.json is missing: run scripts/stamp_data_version.py')
a.datas += [('data/version.json', 'data/version.json', 'DATA')]
# Where the game's zones and maps lie in its world (src/map_world.py,
# scripts/extract_map_world.py), for an addon's markers on the Fight replay.
# The one file of data/client the app reads: the rest there is the scripts'
a.datas += [('data/client/map_world.json', 'data/client/map_world.json', 'DATA')]
# The picture readers the app does not use (src/gui/picture_readers.py, issue
# #390). PyInstaller collects every reader of the Qt on this machine, and
# the excludes above do not stop it: they name modules, not plugins. The
# built app asks its Qt what it reads and lists the plugin folders Qt
# loads from (src/self_check.py), so a reader that gets past this line
# fails the build
a.binaries = [entry for entry in a.binaries if not left_out(entry[0])]
pyz = PYZ(a.pure)

# The version details of esolog-gui.exe, which Windows shows in the file's
# properties. Every release up to 0.88.0 had none: the company, the product
# and the version of a signed program all read as empty (measured
# 2027-01-01 on the installed 0.88.0). The company is the name its signature
# carries (AppPublisher in installer/esolog-gui.iss is the same), and the
# copyright is the LICENSE's own line. CI reads them back from the built file
# (scripts/check_version_details.ps1). PyInstaller's module for them loads on
# Windows only
_version_details = None
if sys.platform == 'win32':
    from PyInstaller.utils.win32 import versioninfo
    from version import __version__, __version_info__

    with open(os.path.join(SPECPATH, 'LICENSE'), encoding='utf-8') as _license:
        _copyright = re.search(r'^Copyright .+$', _license.read(), re.MULTILINE).group()
    _version_details = versioninfo.VSVersionInfo(
        ffi=versioninfo.FixedFileInfo(filevers=(*__version_info__, 0),
                                      prodvers=(*__version_info__, 0)),
        kids=[
            # US English in Unicode, as Windows writes the pair: once as text
            # and once as two numbers
            versioninfo.StringFileInfo([versioninfo.StringTable('040904B0', [
                versioninfo.StringStruct('CompanyName', 'FlatMap IT Pty Ltd'),
                versioninfo.StringStruct('FileDescription', 'ESO Log Tail'),
                versioninfo.StringStruct('FileVersion', __version__),
                versioninfo.StringStruct('InternalName', 'esolog-gui'),
                versioninfo.StringStruct('LegalCopyright', _copyright),
                versioninfo.StringStruct('OriginalFilename', 'esolog-gui.exe'),
                versioninfo.StringStruct('ProductName', 'ESO Log Tail'),
                versioninfo.StringStruct('ProductVersion', __version__),
            ])]),
            versioninfo.VarFileInfo([versioninfo.VarStruct('Translation', [0x0409, 1200])]),
        ])

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='esolog-gui',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    # UPX is off: it was only ever applied on a machine that happened to have
    # it installed (CI does not), and packed DLLs draw antivirus false alarms
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,
    version=_version_details,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='esolog-gui',
)

# macOS (issue #32): the app bundle, dist/ESO Log Tail.app. No signing
# identity is named: PyInstaller gives the bundle an ad-hoc signature, and a
# release is signed afterwards, in a job of its own.
if sys.platform == 'darwin':
    from version import __version__ as _version

    # macOS shows this when it asks the user whether the app may read a
    # folder. One sentence for every place a log can be: the game writes in
    # Documents, and a log opened for review can be anywhere
    _why_files = ('ESO Log Tail reads the Encounter.log the game writes, '
                  'and the logs you open for review.')
    app = BUNDLE(
        coll,
        name='ESO Log Tail.app',
        icon='icon.icns' if os.path.exists('icon.icns') else None,
        bundle_identifier='com.brainsnorkel.esolog-tail',
        version=_version,
        info_plist={
            'CFBundleDisplayName': 'ESO Log Tail',
            'CFBundleVersion': _version,
            'NSHighResolutionCapable': True,
            # The oldest macOS CI starts the app on (the smoke-macos job in
            # .github/workflows/build-installers.yml). The stamp check reads
            # it from here: scripts/check_macos_stamps.py
            'LSMinimumSystemVersion': '15.0',
            'LSApplicationCategoryType': 'public.app-category.utilities',
            'NSDocumentsFolderUsageDescription': _why_files,
            'NSDesktopFolderUsageDescription': _why_files,
            'NSDownloadsFolderUsageDescription': _why_files,
            'NSRemovableVolumesUsageDescription': _why_files,
            'NSNetworkVolumesUsageDescription': _why_files,
            'NSFileProviderDomainUsageDescription': _why_files,
        },
    )
