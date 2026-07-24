# auto_theme_switch.py
# author: ModiLogist
#
# Mod Organizer 2 plugin: automatically switches MO2's stylesheet
# to match Windows' current Light/Dark mode setting.
#
# INSTALL:
#   1. Put this file directly in MO2's "plugins" folder
#      (the same folder that contains other .py plugins, NOT "stylesheets").
#   2. Put your two QSS files somewhere and update LIGHT_QSS_PATH / DARK_QSS_PATH
#      below, or drop them in MO2's "stylesheets" folder and reference them there.
#   3. Restart MO2. It should appear under Settings > Plugins as "Auto Theme Switch".


# --------- EDIT THESE PATHS ----------

# Set the path to the desired stylesheets folder. 
# If empty (""), it defaults to MO2's own "stylesheets" folder.
QSS_FOLDER = ""
# Set LIGHT_MODE_QSS and DARK_MODE_QSS to your preferred QSS files. 
# If either QSS file is set to None it loads MO2's default light look. (equivalent to picking "None" in Settings > Theme > Style dropdown).
LIGHT_MODE_QSS = None
DARK_MODE_QSS = "vs15 Dark.qss"
# Set the interval (in milliseconds) at which to check for theme changes. 
POLL_INTERVAL_MS = 60000  # check every 60 seconds
# Logging: if you want to debug, set DEBUG_LOG_PATH to a valid path or an empty string ("").
# If set to empty string, it defaults to MO2's logging folder (e.g. C:\Modding\MO2\logs\auto_theme_switch_debug.log).
# If you don't want logging, set it to None (DEBUG_LOG_PATH = None) [Default].
DEBUG_LOG_PATH = ""


# ---- DO NOT EDIT BELOW THIS LINE ----
import os.path
import datetime
import winreg
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QStyleFactory

import mobase


class AutoThemeSwitch(mobase.IPlugin):
    def __init__(self):
        super().__init__()
        self._organizer = None
        self._timer = None
        self._app = None
        self._mainDir = None
        self._last_mode_light = None
        self._stylesheet_dir = None
        self._debug_log_path = None
        self._default_style_name = None

    def _debug_log(self, msg: str, is_first : bool = False):
        if self._debug_log_path is None:
            return
        try:
            with open(self._debug_log_path, "a" if not is_first else "w", encoding="utf-8") as f:
                f.write(f"{datetime.datetime.now()} {msg}\n")
        except OSError:
            pass


    @staticmethod
    def _windows_is_light_mode() -> bool:
        """Returns True if Windows apps are set to Light mode, False for Dark."""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return bool(value)
        except FileNotFoundError:
            # Key/value missing (older Windows) -> default to light
            return True


    def init(self, organizer: mobase.IOrganizer) -> bool:        
        self._app = QApplication.instance()
        if isinstance(self._app, QApplication):            
            self._organizer = organizer        
            organizer.onUserInterfaceInitialized(self._on_ui_initialized)
            self._mainDir = self._app.applicationDirPath()
            self._default_style_name = self._app.style().objectName()
            self._stylesheet_dir = QSS_FOLDER if QSS_FOLDER is not None and len(QSS_FOLDER) > 0 else os.path.join(self._mainDir, "stylesheets")
            self._debug_log_path = None if DEBUG_LOG_PATH is None else DEBUG_LOG_PATH if len(DEBUG_LOG_PATH) > 0 else os.path.join(self._mainDir, "logs", "auto_theme_switch_debug.log")
            self._debug_log("init() finished successfully: plugin starting up", is_first=True)
            self._debug_log(f"stylesheet_dir={self._stylesheet_dir}, is_default_path={QSS_FOLDER == ''}")
            self._debug_log(f"debug_log_path={self._debug_log_path}, debug_log_enabled={DEBUG_LOG_PATH is not None}, is_default_path={DEBUG_LOG_PATH == ''}")
            self._debug_log(f"light_qss={LIGHT_MODE_QSS}, dark_qss={DARK_MODE_QSS}, poll_interval_ms={POLL_INTERVAL_MS}")
        return isinstance(self._app, QApplication)

    def _on_ui_initialized(self, main_window):
        self._debug_log("UI initialized - starting theme polling now")
        self._timer = QTimer()
        self._timer.setInterval(POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._check_and_apply)
        self._timer.start()
        self._check_and_apply()

    def _check_and_apply(self):
        is_light = self._windows_is_light_mode()
        self._debug_log(f"poll -> is_light={is_light}, last={self._last_mode_light}")

        if is_light == self._last_mode_light:
            return  # no change since last check

        self._last_mode_light = is_light
        qss_filename = LIGHT_MODE_QSS if is_light else DARK_MODE_QSS
        qss_path = None if (qss_filename is None or self._stylesheet_dir is None) else os.path.join(self._stylesheet_dir, qss_filename)

        if isinstance(self._app, QApplication):
            if qss_path is None:
                # No custom theme for this mode - restore the original base style
                # and clear the stylesheet override.
                self._debug_log(f"restoring default style '{self._default_style_name}', clearing stylesheet")
                if self._default_style_name:
                    self._app.setStyle(QStyleFactory.create(self._default_style_name))
                self._app.setStyleSheet("")
            else:
                # Best-effort match to MO2's own updateStyle(): switch to a base
                # QStyle (Fusion is the common choice for custom dark Qt themes,
                # though we can't replicate MO2's own ProxyStyle wrapper or its
                # exact base-style-detection logic since that's private C++ code)
                # then load the stylesheet via the file:/// form, so Qt resolves
                # any relative url(...) icon references itself, relative to the
                # .qss file's own folder.
                self._debug_log(f"switching to Fusion base style + stylesheet from {qss_path}")
                self._app.setStyle(QStyleFactory.create("Fusion"))
                qss_url = "file:///" + qss_path.replace("\\", "/")
                self._app.setStyleSheet(qss_url)
        else:
            self._debug_log("WARNING: no QApplication instance found")

    def name(self) -> str:
        return "Auto Theme Switch"

    def author(self) -> str:
        return "ModiLogist"

    def description(self) -> str:
        return "Automatically switches MO2's theme to match Windows Light/Dark mode."

    def version(self) -> mobase.VersionInfo:
        return mobase.VersionInfo(1, 0, 0, mobase.ReleaseType.FINAL)

    def isActive(self) -> bool:
        return True

    def settings(self) -> list:
        return []


def createPlugin() -> mobase.IPlugin:
    return AutoThemeSwitch()