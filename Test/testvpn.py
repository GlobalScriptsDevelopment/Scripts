from __future__ import annotations

import atexit
import base64
import copy
import io
import json
import math
import os
import random
import re
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

if sys.platform.startswith("win"):
    import ctypes
    import winreg
else:
    ctypes = None
    winreg = None

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QObject,
    QParallelAnimationGroup,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QThread,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontDatabase,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QScrollBar,
    QStackedWidget,
    QStyle,
    QStyleOptionSlider,
    QVBoxLayout,
    QWidget,
)

APP_VERSION = "v1.5"

# Корректный базовый каталог как для .py, так и для собранного .exe (PyInstaller / Nuitka)
if getattr(sys, "frozen", False):
    SCRIPT_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", SCRIPT_DIR))
else:
    SCRIPT_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = SCRIPT_DIR

POINTER_PATH = SCRIPT_DIR / "install_pointer.json"
DEFAULT_INSTALL_DIR = SCRIPT_DIR / "ProxyVPN_Instrument"

LOCAL_SOCKS_PORT = 10808
LOCAL_HTTP_PORT = 10809
XRAY_RELEASE_ZIP_URL = "https://github.com/XTLS/Xray-core/releases/latest/download/Xray-windows-64.zip"

DEFAULT_GITHUB_PROXY_URLS = [
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt",
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
]

DEFAULT_GITHUB_VPN_URLS = [
    "https://raw.githubusercontent.com/barry-far/V2ray-Configs/main/Sub1.txt",
    "https://raw.githubusercontent.com/Epodonios/v2ray-configs/main/Sub1.txt",
    "https://raw.githubusercontent.com/yebekhe/TVC/main/subscriptions/xray/normal/vless",
]

DEFAULT_SOCIALS = [
    ("Telegram", "TG", "#2AABEE"),
    ("Twitter (X)", "X", "#9A9AA8"),
    ("YouTube", "YT", "#FF3B30"),
    ("Instagram", "IG", "#E1306C"),
    ("WhatsApp", "WA", "#25D366"),
    ("Max", "MX", "#7B61FF"),
    ("Discord", "DC", "#5865F2"),
    ("TikTok", "TT", "#FE2C55"),
    ("Twitch", "TW", "#9146FF"),
    ("Spotify", "SP", "#1DB954"),
]

STARTER_PROXIES = [
    ("Netherlands SOCKS5", "185.220.101.14:1080", "28 ms"),
    ("Germany HTTP/S", "91.108.56.130:8080", "36 ms"),
    ("Finland HTTP/S", "95.216.19.44:8080", "41 ms"),
    ("Switzerland SOCKS5", "179.43.162.8:1080", "49 ms"),
    ("Tokyo Fast Relay", "45.76.210.92:1080", "112 ms"),
]

STARTER_VPNS = [
    ("Нажмите «↻ Проверить ещё раз»", "Или импортируйте конфиг Happ / VLESS", "DEMO", ""),
]

ACCENT_PRESETS = [
    ("auto", "Авто", None),
    ("#D71921", "Nothing Red", "#D71921"),
    ("#38CAFF", "Ice Blue", "#38CAFF"),
    ("#30D158", "Matrix Green", "#30D158"),
    ("#8E5CFF", "Hyper Violet", "#8E5CFF"),
    ("#FF9F0A", "Solar Amber", "#FF9F0A"),
]


def load_app_icon() -> QIcon:
    """Загружает icon.ico / icon.png рядом со скриптом или внутри .exe, либо рисует иконку Nothing OS."""
    for base in (RESOURCE_DIR, SCRIPT_DIR):
        for fname in ("icon.ico", "icon.png", "app_icon.ico", "app_icon.png"):
            candidate = base / fname
            if candidate.exists():
                icon = QIcon(str(candidate))
                if not icon.isNull():
                    return icon

    pix = QPixmap(128, 128)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    bg = QPainterPath()
    bg.addRoundedRect(QRectF(6, 6, 116, 116), 30, 30)
    p.fillPath(bg, QColor("#0E0E12"))
    p.setPen(QPen(QColor(255, 255, 255, 45), 2.5))
    p.drawPath(bg)

    p.setPen(Qt.PenStyle.NoPen)
    for row in range(3):
        for col in range(3):
            cx = 36 + col * 28
            cy = 36 + row * 28
            if row == 1 and col == 1:
                p.setBrush(QColor("#D71921"))
                p.drawRoundedRect(QRectF(cx - 10, cy - 10, 20, 20), 5, 5)
            else:
                p.setBrush(QColor("#FFFFFF"))
                p.drawEllipse(QPointF(cx, cy), 6.5, 6.5)

    p.end()
    return QIcon(pix)


def open_path_in_os(target: Path) -> None:
    """Открывает папку или текстовый файл средствами операционной системы."""
    try:
        if not target.exists():
            if target.suffix:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
            else:
                target.mkdir(parents=True, exist_ok=True)

        if sys.platform.startswith("win"):
            os.startfile(str(target))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
    except Exception:
        pass


class AppPaths:
    """Управляет выбранным путём установки и структурой папок Proxy / VPN."""

    def __init__(self):
        self._install_dir: Path = self._read_pointer() or DEFAULT_INSTALL_DIR

    def _read_pointer(self) -> Path | None:
        try:
            if POINTER_PATH.exists():
                data = json.loads(POINTER_PATH.read_text(encoding="utf-8"))
                raw = data.get("install_dir", "").strip()
                if raw:
                    return Path(raw)
        except Exception:
            pass
        return None

    def set_install_dir(self, path: Path) -> None:
        self._install_dir = path

    def save_pointer(self) -> None:
        POINTER_PATH.write_text(
            json.dumps({"install_dir": str(self._install_dir)}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def clear_pointer(self) -> None:
        try:
            if POINTER_PATH.exists():
                POINTER_PATH.unlink()
        except Exception:
            pass
        self._install_dir = DEFAULT_INSTALL_DIR

    @property
    def install_dir(self) -> Path:
        return self._install_dir

    @property
    def manifest_path(self) -> Path:
        return self._install_dir / "manifest.json"

    @property
    def config_path(self) -> Path:
        return self._install_dir / "theme_config.json"

    @property
    def apps_list_path(self) -> Path:
        return self._install_dir / "apps_list.txt"

    @property
    def github_sources_path(self) -> Path:
        return self._install_dir / "github_sources.txt"

    @property
    def proxy_dir(self) -> Path:
        return self._install_dir / "Proxy"

    @property
    def vpn_dir(self) -> Path:
        return self._install_dir / "VPN"

    @property
    def xray_dir(self) -> Path:
        return self.vpn_dir / "bin"

    @property
    def xray_exe_path(self) -> Path:
        name = "xray.exe" if sys.platform.startswith("win") else "xray"
        return self.xray_dir / name

    @property
    def xray_log_path(self) -> Path:
        return self.vpn_dir / "xray.log"

    @property
    def active_xray_config_path(self) -> Path:
        return self.vpn_dir / "active_xray_config.json"

    @property
    def proxy_list_path(self) -> Path:
        return self.proxy_dir / "proxy_list.txt"

    @property
    def custom_proxies_path(self) -> Path:
        return self.proxy_dir / "custom_proxies.txt"

    @property
    def vpn_list_path(self) -> Path:
        return self.vpn_dir / "vpn_list.txt"

    @property
    def custom_vpns_path(self) -> Path:
        return self.vpn_dir / "custom_vpns.json"

    def is_installed(self) -> bool:
        p = self._read_pointer()
        if p is not None:
            self._install_dir = p
        return self.manifest_path.exists()

    def ensure_structure(self, config_data: dict | None = None) -> None:
        """Создаёт выбранный каталог, папки Proxy и VPN, а также все списки."""
        self.install_dir.mkdir(parents=True, exist_ok=True)
        self.proxy_dir.mkdir(parents=True, exist_ok=True)
        self.vpn_dir.mkdir(parents=True, exist_ok=True)
        self.xray_dir.mkdir(parents=True, exist_ok=True)

        if not self.apps_list_path.exists():
            lines = [
                "# Список приложений Proxy - VPN instrument",
                "# Формат: [ON/OFF] Название | Код",
            ]
            for name, code, _ in DEFAULT_SOCIALS:
                lines.append(f"[ON] {name} | {code}")
            self.apps_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        if not self.github_sources_path.exists():
            self.save_github_sources(DEFAULT_GITHUB_PROXY_URLS, DEFAULT_GITHUB_VPN_URLS)

        if not self.proxy_list_path.exists():
            lines = ["# Список Proxy (обновляется с GitHub кнопкой 'Проверить ещё раз')"]
            for name, addr, ping in STARTER_PROXIES:
                lines.append(f"{name} | {addr} | {ping}")
            self.proxy_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        if not self.custom_proxies_path.exists():
            self.custom_proxies_path.write_text(
                "# Пользовательские Proxy (добавленные вручную или из Happ)\n",
                encoding="utf-8",
            )

        if not self.vpn_list_path.exists():
            self.vpn_list_path.write_text(
                "# Список VPN (обновляется с GitHub кнопкой 'Проверить ещё раз')\n",
                encoding="utf-8",
            )

        if not self.custom_vpns_path.exists():
            self.custom_vpns_path.write_text("[]", encoding="utf-8")

        manifest = {
            "app": "Proxy - VPN instrument",
            "version": APP_VERSION,
            "install_dir": str(self.install_dir),
            "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "folders": ["Proxy", "VPN", "VPN/bin"],
            "files": [
                "apps_list.txt",
                "github_sources.txt",
                "Proxy/proxy_list.txt",
                "Proxy/custom_proxies.txt",
                "VPN/vpn_list.txt",
                "VPN/custom_vpns.json",
            ],
        }
        self.manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        if config_data is not None or not self.config_path.exists():
            payload = config_data or {
                "theme": "dark",
                "accent": "auto",
                "dots_enabled": True,
                "cursor_radius": 108,
                "xray_custom_path": "",
                "auto_heal": True,
            }
            self.config_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        self.save_pointer()

    def load_github_sources(self) -> tuple[list[str], list[str]]:
        proxy_urls: list[str] = []
        vpn_urls: list[str] = []
        if not self.github_sources_path.exists():
            return list(DEFAULT_GITHUB_PROXY_URLS), list(DEFAULT_GITHUB_VPN_URLS)

        section = ""
        try:
            for raw_line in self.github_sources_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                upper = line.upper()
                if upper == "[PROXY]":
                    section = "proxy"
                    continue
                if upper == "[VPN]":
                    section = "vpn"
                    continue
                if line.startswith(("http://", "https://")):
                    if section == "proxy":
                        proxy_urls.append(line)
                    elif section == "vpn":
                        vpn_urls.append(line)
        except Exception:
            pass

        return (
            proxy_urls or list(DEFAULT_GITHUB_PROXY_URLS),
            vpn_urls or list(DEFAULT_GITHUB_VPN_URLS),
        )

    def save_github_sources(self, proxy_urls: list[str], vpn_urls: list[str]) -> None:
        lines = [
            "# Raw-ссылки GitHub для автоматической загрузки списков Proxy и VPN",
            "# Можно указать свой репозиторий GitHub (raw.githubusercontent.com)",
            "",
            "[PROXY]",
            *proxy_urls,
            "",
            "[VPN]",
            *vpn_urls,
            "",
        ]
        self.install_dir.mkdir(parents=True, exist_ok=True)
        self.github_sources_path.write_text("\n".join(lines), encoding="utf-8")

    def save_apps_state(self, states: list[tuple[str, str, bool]]) -> None:
        if not self.install_dir.exists():
            return
        lines = [
            "# Список приложений Proxy - VPN instrument",
            "# Формат: [ON/OFF] Название | Код",
        ]
        for name, code, enabled in states:
            flag = "ON" if enabled else "OFF"
            lines.append(f"[{flag}] {name} | {code}")
        try:
            self.apps_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except Exception:
            pass

    def load_apps_state(self) -> dict[str, bool]:
        result: dict[str, bool] = {}
        if not self.apps_list_path.exists():
            return result
        try:
            for raw in self.apps_list_path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                m = re.match(r"^\[(ON|OFF)\]\s+(.+?)\s*\|\s*(.+)$", line, re.IGNORECASE)
                if m:
                    flag, name, _ = m.groups()
                    result[name.strip()] = flag.upper() == "ON"
        except Exception:
            pass
        return result

    def safe_uninstall(self) -> None:
        """Безопасно удаляет только файлы и папки приложения, не затрагивая чужие данные."""
        target = self.install_dir
        if target.exists():
            for file_path in (
                self.manifest_path,
                self.config_path,
                self.apps_list_path,
                self.github_sources_path,
            ):
                try:
                    if file_path.exists():
                        file_path.unlink()
                except Exception:
                    pass

            for sub_dir in (self.proxy_dir, self.vpn_dir):
                try:
                    if sub_dir.exists():
                        shutil.rmtree(sub_dir, ignore_errors=True)
                except Exception:
                    pass

            try:
                if target.exists() and not any(target.iterdir()):
                    target.rmdir()
            except Exception:
                pass

        self.clear_pointer()


PATHS = AppPaths()


def get_soft_font(size: int = 11, bold: bool = True) -> QFont:
    """Мягкий жирный шрифт в стиле iOS / SF Pro Rounded."""
    preferred = [
        "SF Pro Rounded",
        "Nunito",
        "Quicksand",
        "Segoe UI Variable Display",
        "Segoe UI",
    ]
    available = set(QFontDatabase.families())
    chosen = "Segoe UI"
    for family in preferred:
        if family in available:
            chosen = family
            break

    font = QFont(chosen, size)
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.DemiBold)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def lerp_color(c1: QColor, c2: QColor, t: float) -> QColor:
    """Плавная линейная интерполяция двух цветов с альфа-каналом."""
    t = max(0.0, min(1.0, t))
    r = int(round(c1.red() + (c2.red() - c1.red()) * t))
    g = int(round(c1.green() + (c2.green() - c1.green()) * t))
    b = int(round(c1.blue() + (c2.blue() - c1.blue()) * t))
    a = int(round(c1.alpha() + (c2.alpha() - c1.alpha()) * t))
    return QColor(r, g, b, a)


THEME_PALETTES: dict[str, dict[str, QColor | float]] = {
    "dark": {
        "window_bg": QColor(11, 11, 13, 252),
        "window_border": QColor(255, 255, 255, 38),
        "card_bg": QColor(20, 20, 25, 224),
        "card_border": QColor(255, 255, 255, 28),
        "btn_bg": QColor(26, 26, 33, 238),
        "btn_hover": QColor(38, 38, 47, 248),
        "btn_active": QColor(44, 28, 32, 248),
        "btn_border": QColor(255, 255, 255, 24),
        "btn_hover_border": QColor(255, 255, 255, 82),
        "text_primary": QColor(255, 255, 255, 255),
        "text_secondary": QColor(148, 148, 162, 255),
        "divider": QColor(255, 255, 255, 30),
        "dot_idle": QColor(255, 255, 255, 42),
        "dot_active": QColor(246, 246, 252, 225),
        "dot_center": QColor(215, 25, 33, 242),
        "accent": QColor(215, 25, 33, 255),
        "accent_green": QColor(48, 209, 88, 255),
        "badge_bg": QColor(255, 255, 255, 18),
        "badge_text": QColor(196, 196, 208, 255),
        "toast_bg": QColor(17, 17, 21, 246),
        "toast_border": QColor(255, 255, 255, 46),
        "scroll_dot": QColor(255, 255, 255, 30),
        "scroll_handle": QColor(255, 255, 255, 62),
        "scroll_hover": QColor(215, 25, 33, 215),
        "input_bg": QColor(24, 24, 30, 245),
        "water_strength": 0.0,
    },
    "light": {
        "window_bg": QColor(242, 243, 247, 252),
        "window_border": QColor(20, 20, 28, 34),
        "card_bg": QColor(255, 255, 255, 232),
        "card_border": QColor(18, 18, 26, 24),
        "btn_bg": QColor(244, 245, 249, 246),
        "btn_hover": QColor(234, 236, 244, 252),
        "btn_active": QColor(253, 237, 240, 252),
        "btn_border": QColor(20, 20, 28, 22),
        "btn_hover_border": QColor(20, 20, 28, 68),
        "text_primary": QColor(18, 18, 22, 255),
        "text_secondary": QColor(108, 110, 124, 255),
        "divider": QColor(18, 18, 26, 26),
        "dot_idle": QColor(24, 24, 36, 48),
        "dot_active": QColor(28, 28, 38, 205),
        "dot_center": QColor(215, 25, 33, 235),
        "accent": QColor(215, 25, 33, 255),
        "accent_green": QColor(26, 174, 70, 255),
        "badge_bg": QColor(18, 18, 28, 15),
        "badge_text": QColor(74, 76, 90, 255),
        "toast_bg": QColor(252, 252, 255, 248),
        "toast_border": QColor(18, 18, 26, 36),
        "scroll_dot": QColor(20, 20, 28, 34),
        "scroll_handle": QColor(20, 20, 28, 60),
        "scroll_hover": QColor(215, 25, 33, 210),
        "input_bg": QColor(238, 240, 245, 250),
        "water_strength": 0.0,
    },
    "glass": {
        "window_bg": QColor(10, 28, 44, 172),
        "window_border": QColor(185, 238, 255, 130),
        "card_bg": QColor(24, 62, 92, 112),
        "card_border": QColor(200, 244, 255, 92),
        "btn_bg": QColor(255, 255, 255, 26),
        "btn_hover": QColor(180, 236, 255, 58),
        "btn_active": QColor(64, 200, 255, 76),
        "btn_border": QColor(210, 246, 255, 54),
        "btn_hover_border": QColor(230, 252, 255, 150),
        "text_primary": QColor(246, 253, 255, 255),
        "text_secondary": QColor(184, 226, 244, 240),
        "divider": QColor(195, 242, 255, 76),
        "dot_idle": QColor(190, 240, 255, 72),
        "dot_active": QColor(230, 252, 255, 240),
        "dot_center": QColor(72, 218, 255, 245),
        "accent": QColor(56, 202, 255, 255),
        "accent_green": QColor(62, 235, 165, 255),
        "badge_bg": QColor(255, 255, 255, 34),
        "badge_text": QColor(230, 249, 255, 255),
        "toast_bg": QColor(12, 38, 60, 208),
        "toast_border": QColor(185, 240, 255, 135),
        "scroll_dot": QColor(190, 240, 255, 55),
        "scroll_handle": QColor(195, 244, 255, 108),
        "scroll_hover": QColor(88, 224, 255, 235),
        "input_bg": QColor(16, 48, 72, 175),
        "water_strength": 1.0,
    },
}


class ThemeManager(QObject):
    """Управляет 3 темами, акцентом, точечным фоном, путём Xray и опцией Auto-Heal."""

    themeChanged = Signal()

    def __init__(self):
        super().__init__()
        self._theme_name = "dark"
        self._accent_key = "auto"
        self._dots_enabled = True
        self._cursor_radius = 108.0
        self._xray_custom_path = ""
        self._auto_heal = True
        self._load_config()

        self._current = self._build_target_palette(self._theme_name, self._accent_key)
        self._start_snapshot = self._clone_palette(self._current)
        self._target_palette = self._clone_palette(self._current)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(460)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.valueChanged.connect(self._on_anim_step)

    def _load_config(self) -> None:
        try:
            if PATHS.config_path.exists():
                data = json.loads(PATHS.config_path.read_text(encoding="utf-8"))
                saved_theme = data.get("theme", "dark")
                if saved_theme in THEME_PALETTES:
                    self._theme_name = saved_theme
                saved_accent = data.get("accent", "auto")
                if isinstance(saved_accent, str):
                    self._accent_key = saved_accent
                self._dots_enabled = bool(data.get("dots_enabled", True))
                self._cursor_radius = float(data.get("cursor_radius", 108.0))
                self._xray_custom_path = str(data.get("xray_custom_path", "")).strip()
                self._auto_heal = bool(data.get("auto_heal", True))
        except Exception:
            pass

    def export_config(self) -> dict:
        return {
            "theme": self._theme_name,
            "accent": self._accent_key,
            "dots_enabled": self._dots_enabled,
            "cursor_radius": self._cursor_radius,
            "xray_custom_path": self._xray_custom_path,
            "auto_heal": self._auto_heal,
        }

    def _save_config(self) -> None:
        try:
            if PATHS.install_dir.exists():
                PATHS.config_path.write_text(
                    json.dumps(self.export_config(), indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
        except Exception:
            pass

    @staticmethod
    def _clone_palette(pal: dict[str, QColor | float]) -> dict[str, QColor | float]:
        cloned: dict[str, QColor | float] = {}
        for k, v in pal.items():
            cloned[k] = QColor(v) if isinstance(v, QColor) else float(v)
        return cloned

    def _build_target_palette(self, theme_name: str, accent_key: str) -> dict[str, QColor | float]:
        pal = self._clone_palette(THEME_PALETTES[theme_name])
        if accent_key != "auto":
            c = QColor(accent_key)
            if c.isValid():
                pal["accent"] = QColor(c.red(), c.green(), c.blue(), 255)
                pal["dot_center"] = QColor(c.red(), c.green(), c.blue(), 240)
                pal["scroll_hover"] = QColor(c.red(), c.green(), c.blue(), 220)
        return pal

    @property
    def theme_name(self) -> str:
        return self._theme_name

    @property
    def accent_key(self) -> str:
        return self._accent_key

    @property
    def dots_enabled(self) -> bool:
        return self._dots_enabled

    @property
    def cursor_radius(self) -> float:
        return self._cursor_radius

    @property
    def xray_custom_path(self) -> str:
        return self._xray_custom_path

    @property
    def auto_heal(self) -> bool:
        return self._auto_heal

    def set_xray_custom_path(self, path_str: str) -> None:
        self._xray_custom_path = path_str.strip()
        self._save_config()

    def set_auto_heal(self, enabled: bool) -> None:
        self._auto_heal = bool(enabled)
        self._save_config()

    def color(self, key: str) -> QColor:
        val = self._current[key]
        return val if isinstance(val, QColor) else QColor("#FFFFFF")

    @property
    def water_strength(self) -> float:
        val = self._current["water_strength"]
        return float(val) if isinstance(val, (int, float)) else 0.0

    def _animate_to_palette(self, target: dict[str, QColor | float], animated: bool = True) -> None:
        if not animated:
            self._anim.stop()
            self._current = self._clone_palette(target)
            self.themeChanged.emit()
            return

        self._anim.stop()
        self._start_snapshot = self._clone_palette(self._current)
        self._target_palette = self._clone_palette(target)
        self._anim.start()

    def set_theme(self, name: str, animated: bool = True) -> None:
        if name not in THEME_PALETTES:
            return
        self._theme_name = name
        self._save_config()
        target = self._build_target_palette(self._theme_name, self._accent_key)
        self._animate_to_palette(target, animated=animated)

    def set_accent(self, accent_key: str, animated: bool = True) -> None:
        self._accent_key = accent_key
        self._save_config()
        target = self._build_target_palette(self._theme_name, self._accent_key)
        self._animate_to_palette(target, animated=animated)

    def set_dots_enabled(self, enabled: bool) -> None:
        self._dots_enabled = enabled
        self._save_config()
        self.themeChanged.emit()

    def set_cursor_radius(self, radius: float) -> None:
        self._cursor_radius = float(radius)
        self._save_config()
        self.themeChanged.emit()

    def _on_anim_step(self, value: float) -> None:
        t = float(value)
        for key, target_val in self._target_palette.items():
            start_val = self._start_snapshot[key]
            if isinstance(target_val, QColor) and isinstance(start_val, QColor):
                self._current[key] = lerp_color(start_val, target_val, t)
            else:
                self._current[key] = float(start_val) + (float(target_val) - float(start_val)) * t
        self.themeChanged.emit()


THEME = ThemeManager()


# =====================================================================
# КОНТРОЛЛЕР СИСТЕМНОГО PROXY WINDOWS + АВТОПОЧИНКА СЕТИ
# =====================================================================


class WindowsProxyController:
    """Управляет системным прокси Windows с автоочисткой зависших локальных портов и сбросом DNS."""

    REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    BYPASS_LIST = "localhost;127.*;10.*;172.16.*;192.168.*;<local>"

    def __init__(self):
        self._active = False
        self._backup: tuple[int, str, str] | None = None

    @staticmethod
    def _notify_wininet() -> None:
        if ctypes is None:
            return
        try:
            wininet = ctypes.windll.wininet
            wininet.InternetSetOptionW(0, 39, 0, 0)  # INTERNET_OPTION_SETTINGS_CHANGED
            wininet.InternetSetOptionW(0, 37, 0, 0)  # INTERNET_OPTION_REFRESH
        except Exception:
            pass

    @staticmethod
    def _is_our_local_proxy(server: str) -> bool:
        s = (server or "").strip().lower()
        return (
            f"127.0.0.1:{LOCAL_HTTP_PORT}" in s
            or f"127.0.0.1:{LOCAL_SOCKS_PORT}" in s
            or f"localhost:{LOCAL_HTTP_PORT}" in s
            or f"localhost:{LOCAL_SOCKS_PORT}" in s
        )

    @staticmethod
    def _is_local_port_open(port: int, timeout: float = 0.25) -> bool:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=timeout):
                return True
        except Exception:
            return False

    def get_current_registry_state(self) -> tuple[int, str]:
        if winreg is None:
            return 0, ""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.REG_PATH, 0, winreg.KEY_READ) as key:
                try:
                    enabled = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
                except OSError:
                    enabled = 0
                try:
                    server = str(winreg.QueryValueEx(key, "ProxyServer")[0])
                except OSError:
                    server = ""
                return enabled, server
        except Exception:
            return 0, ""

    def cleanup_stale_proxy(self) -> bool:
        """Если после аварийного выхода в реестре остался мёртвый 127.0.0.1:10809 — сбрасывает его."""
        enabled, server = self.get_current_registry_state()
        if enabled == 1 and self._is_our_local_proxy(server):
            port = LOCAL_SOCKS_PORT if str(LOCAL_SOCKS_PORT) in server else LOCAL_HTTP_PORT
            if not self._is_local_port_open(port, timeout=0.25):
                self.force_reset()
                return True
        return False

    def force_reset(self) -> None:
        """Принудительно отключает системный прокси Windows."""
        if winreg is None:
            self._active = False
            self._backup = None
            return
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, "")
            self._notify_wininet()
        except Exception:
            pass
        finally:
            self._active = False
            self._backup = None

    def repair_network_stack(self) -> tuple[bool, str]:
        """Сбрасывает системный прокси и очищает DNS-кэш Windows."""
        self.force_reset()
        dns_ok = False
        if sys.platform.startswith("win"):
            try:
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                res = subprocess.run(
                    ["ipconfig", "/flushdns"],
                    capture_output=True,
                    timeout=4.0,
                    creationflags=flags,
                )
                dns_ok = res.returncode == 0
            except Exception:
                dns_ok = False
        if dns_ok:
            return True, "Системный прокси сброшен, кэш DNS очищен"
        return True, "Системный прокси Windows принудительно сброшен"

    def _backup_current(self) -> None:
        if winreg is None or self._backup is not None:
            return
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.REG_PATH, 0, winreg.KEY_READ) as key:
                try:
                    enabled = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
                except OSError:
                    enabled = 0
                try:
                    server = str(winreg.QueryValueEx(key, "ProxyServer")[0])
                except OSError:
                    server = ""
                try:
                    override = str(winreg.QueryValueEx(key, "ProxyOverride")[0])
                except OSError:
                    override = self.BYPASS_LIST

                if self._is_our_local_proxy(server):
                    self._backup = (0, "", self.BYPASS_LIST)
                else:
                    self._backup = (enabled, server, override)
        except Exception:
            self._backup = (0, "", self.BYPASS_LIST)

    def enable(self, address: str, is_socks: bool = False) -> tuple[bool, str]:
        if winreg is None:
            return False, "Системный прокси Windows доступен только на Windows"

        clean = address.strip()
        if "://" in clean:
            clean = clean.split("://", 1)[1]
        if "@" in clean:
            clean = clean.rsplit("@", 1)[1]
        clean = clean.split("/", 1)[0].strip()

        if not re.match(r"^[a-zA-Z0-9\.\-]+:\d{2,5}$", clean):
            return False, f"Неверный формат адреса прокси: {address}"

        proxy_val = f"socks={clean}" if is_socks else clean
        self._backup_current()

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, proxy_val)
                winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, self.BYPASS_LIST)
            self._notify_wininet()
            self._active = True
            return True, proxy_val
        except Exception as exc:
            return False, str(exc)

    def disable(self) -> None:
        if winreg is None:
            self._active = False
            return
        if not self._active and self._backup is None:
            self.cleanup_stale_proxy()
            return
        try:
            enabled, server, override = self._backup if self._backup is not None else (0, "", self.BYPASS_LIST)
            if self._is_our_local_proxy(server):
                enabled, server = 0, ""
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, int(enabled))
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, str(server))
                winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, str(override))
            self._notify_wininet()
        except Exception:
            pass
        finally:
            self._active = False
            self._backup = None


WIN_PROXY = WindowsProxyController()

# ================= НАЧАЛО ЧАСТИ 2 ИЗ 3 =================
# ПАРСЕР HAPP / VLESS / VMESS / TROJAN / SS / JSON + GITHUB SYNC
# =====================================================================


def _fetch_text_url(url: str, timeout: float = 6.5) -> str | None:
    """Загружает текст по URL; при сбое системного прокси автоматически повторяет запрос напрямую."""
    headers = {"User-Agent": f"Happ/1.0 ProxyVPNInstrument/{APP_VERSION}"}
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers=headers)

    for use_direct in (False, True):
        try:
            if use_direct:
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({}),
                    urllib.request.HTTPSHandler(context=ctx),
                )
                with opener.open(req, timeout=timeout) as resp:
                    return resp.read(768 * 1024).decode("utf-8", errors="ignore")
            else:
                with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                    return resp.read(768 * 1024).decode("utf-8", errors="ignore")
        except Exception:
            continue
    return None


def _maybe_decode_base64(text: str) -> str:
    stripped = text.strip()
    if "://" in stripped or "|" in stripped or stripped.startswith("{"):
        return text
    compact = re.sub(r"\s+", "", stripped)
    if len(compact) < 16:
        return text
    try:
        pad = "=" * ((4 - len(compact) % 4) % 4)
        decoded = base64.b64decode(compact + pad).decode("utf-8", errors="ignore")
        if "://" in decoded or "|" in decoded or decoded.strip().startswith("{"):
            return decoded
    except Exception:
        pass
    return text


def _tcp_ping(host: str, port: int, timeout: float = 0.7) -> int | None:
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            ms = int(round((time.perf_counter() - start) * 1000))
            return max(1, ms)
    except Exception:
        return None


def _socks5_handshake_ping(host: str, port: int, timeout: float = 2.5) -> tuple[bool, int, str]:
    """Проверяет работоспособность SOCKS5-прокси через реальное рукопожатие протокола."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(b"\x05\x01\x00")
            resp = sock.recv(2)
            if len(resp) >= 2 and resp[0] == 5 and resp[1] in (0, 2):
                ms = max(1, int(round((time.perf_counter() - start) * 1000)))
                return True, ms, "SOCKS5 OK"
            return False, 0, "Узел не ответил по протоколу SOCKS5"
    except Exception as exc:
        return False, 0, f"SOCKS5 недоступен: {exc}"


def _parse_proxy_line(line: str, default_proto: str = "SOCKS5") -> tuple[str, str, str, str, int] | None:
    s = line.strip()
    if not s or s.startswith("#"):
        return None

    if "|" in s and "://" not in s:
        parts = [p.strip() for p in s.split("|")]
        if len(parts) >= 2:
            name = parts[0] or "Proxy Node"
            addr = parts[1]
            badge = parts[2] if len(parts) >= 3 and parts[2] else "TCP"
            m = re.search(r"([a-zA-Z0-9\.\-]+):(\d{2,5})", addr)
            if m:
                return name, f"{m.group(1)}:{m.group(2)}", badge, m.group(1), int(m.group(2))
            return name, addr, badge, "", 0

    proto = default_proto
    m_proto = re.match(r"^(socks5h?|socks4|socks|https?)://(.+)$", s, re.IGNORECASE)
    if m_proto:
        proto = m_proto.group(1).upper().replace("SOCKS5H", "SOCKS5")
        if proto == "SOCKS":
            proto = "SOCKS5"
        s = m_proto.group(2)

    remark = ""
    if "#" in s:
        s, remark = s.split("#", 1)
        remark = urllib.parse.unquote(remark).strip()

    if "@" in s:
        s = s.rsplit("@", 1)[-1]
    s = s.split("/", 1)[0].strip()

    m_hp = re.match(r"^([a-zA-Z0-9\.\-]+):(\d{2,5})$", s)
    if not m_hp:
        return None

    host, port = m_hp.group(1), int(m_hp.group(2))
    if not (1 <= port <= 65535):
        return None

    label = remark[:32] if remark else f"{proto} • {host}"
    return label, f"{host}:{port}", proto, host, port


def _parse_vpn_line(line: str) -> tuple[str, str, str, str, int, str] | None:
    """Возвращает (name, subtitle, badge, host, port, raw_uri_or_json)."""
    s = line.strip()
    if not s or s.startswith("#"):
        return None

    if " | " in s and not s.startswith(
        ("vless://", "vmess://", "trojan://", "ss://", "hysteria2://", "hy2://", "tuic://")
    ):
        parts = [p.strip() for p in s.split(" | ")]
        if len(parts) >= 2:
            name = parts[0] or "VPN Server"
            proto = parts[1] or "Tunnel"
            badge = parts[2] if len(parts) >= 3 and parts[2] else "VPN"
            raw_uri = parts[3] if len(parts) >= 4 else ""
            m = re.search(r"([a-zA-Z0-9\.\-]+):(\d{2,5})", proto)
            host, port = (m.group(1), int(m.group(2))) if m else ("", 0)
            return name, proto, badge, host, port, raw_uri

    low = s.lower()
    if low.startswith("vmess://"):
        payload = s[8:].strip()
        try:
            pad = "=" * ((4 - len(payload) % 4) % 4)
            data = json.loads(base64.b64decode(payload + pad).decode("utf-8", errors="ignore"))
            host = str(data.get("add", "")).strip()
            port = int(data.get("port", 443) or 443)
            remark = str(data.get("ps", "")).strip() or f"VMess • {host}"
            net = str(data.get("net", "tcp")).upper()
            return remark[:34], f"VMESS • {net} • {host}:{port}", "Happ/VM", host, port, s
        except Exception:
            return None

    for scheme in ("vless", "trojan", "ss", "hysteria2", "hy2", "tuic"):
        if low.startswith(f"{scheme}://"):
            try:
                parsed = urllib.parse.urlsplit(s)
                host = parsed.hostname or ""
                port = parsed.port or 443

                if scheme == "ss" and not host:
                    body = s[5:].split("#", 1)[0].strip()
                    pad = "=" * ((4 - len(body) % 4) % 4)
                    dec = base64.b64decode(body + pad).decode("utf-8", errors="ignore")
                    if "@" in dec:
                        hp = dec.rsplit("@", 1)[1]
                        if ":" in hp:
                            host, p_str = hp.rsplit(":", 1)
                            port = int(re.sub(r"\D", "", p_str) or 443)

                remark = urllib.parse.unquote(parsed.fragment or "").strip()
                remark = re.sub(r"\s+", " ", remark).strip()
                if not remark:
                    remark = f"{scheme.upper()} • {host or 'Relay'}"
                if len(remark) > 34:
                    remark = remark[:33].rstrip() + "…"
                proto_label = scheme.upper().replace("HYSTERIA2", "HY2")
                sub = f"{proto_label} • {host}:{port}" if host else f"{proto_label} • Node"
                return remark, sub, "Happ", host, port, s
            except Exception:
                return None

    return None


def _extract_host_port_from_xray_json(obj: dict) -> tuple[str, str, int]:
    """Извлекает протокол, хост и порт из Xray JSON-конфига (например, из Happ)."""
    outbounds = obj.get("outbounds") if isinstance(obj.get("outbounds"), list) else [obj]
    for ob in outbounds:
        if not isinstance(ob, dict):
            continue
        proto = str(ob.get("protocol", "")).lower()
        if proto in ("freedom", "blackhole", "dns", ""):
            continue
        settings = ob.get("settings", {}) or {}
        if "vnext" in settings and settings["vnext"]:
            node = settings["vnext"][0]
            return proto.upper(), str(node.get("address", "")), int(node.get("port", 443) or 443)
        if "servers" in settings and settings["servers"]:
            node = settings["servers"][0]
            return proto.upper(), str(node.get("address", "")), int(node.get("port", 443) or 443)
    return "XRAY", "", 0


def parse_happ_payload(raw_text: str) -> tuple[list[tuple[str, str, str, str]], list[tuple[str, str, str]], str]:
    """
    Парсит вставленный текст из Happ:
    - happ://add/<url> или прямую https:// подписку
    - vless://, vmess://, trojan://, ss://, hysteria2://, tuic://
    - JSON-конфиг Xray/V2Ray (целый или один outbound)
    - прямые прокси socks5://, http://, host:port
    """
    text = raw_text.strip()
    if not text:
        return [], [], "Пустое поле ввода."

    if text.lower().startswith("happ://crypt"):
        return (
            [],
            [],
            "Ссылки happ://crypt зашифрованы приватным ключом Happ. "
            "Экспортируйте из Happ обычный URI (vless://...), JSON-конфиг или обычную ссылку подписки.",
        )

    if text.lower().startswith("happ://"):
        m_url = re.search(r"(https?://\S+)", text)
        if m_url:
            text = urllib.parse.unquote(m_url.group(1))
        else:
            return [], [], "Не удалось извлечь URL подписки из ссылки happ://."

    if text.startswith(("http://", "https://")) and "\n" not in text and " " not in text:
        fetched = _fetch_text_url(text, timeout=8.0)
        if not fetched:
            return [], [], "Не удалось скачать подписку по указанной ссылке."
        text = fetched.strip()

    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict) and ("outbounds" in obj or "protocol" in obj):
                proto, host, port = _extract_host_port_from_xray_json(obj)
                name = str(obj.get("remarks") or obj.get("name") or f"Happ JSON • {host or proto}")[:34]
                sub = f"{proto} JSON • {host}:{port}" if host else f"{proto} • Custom JSON"
                ms = _tcp_ping(host, port, timeout=0.8) if (host and port) else None
                badge = f"{ms} ms" if ms is not None else "JSON"
                compact_json = json.dumps(obj, ensure_ascii=False)
                return [(name, sub, badge, compact_json)], [], f"Импортирован JSON-конфиг ({proto})"
        except Exception as exc:
            return [], [], f"Ошибка разбора JSON: {exc}"

    decoded = _maybe_decode_base64(text)
    vpns: list[tuple[str, str, str, str]] = []
    proxies: list[tuple[str, str, str]] = []

    for line in decoded.splitlines():
        ln = line.strip()
        if not ln or ln.startswith("#"):
            continue
        parsed_vpn = _parse_vpn_line(ln)
        if parsed_vpn:
            name, sub, badge, host, port, raw_uri = parsed_vpn
            ms = _tcp_ping(host, port, timeout=0.6) if (host and port and len(vpns) < 8) else None
            vpns.append((name, sub, f"{ms} ms" if ms is not None else badge, raw_uri))
            continue

        parsed_px = _parse_proxy_line(ln)
        if parsed_px:
            name, addr, badge, host, port = parsed_px
            ms = _tcp_ping(host, port, timeout=0.6) if (host and port and len(proxies) < 8) else None
            proxies.append((name, addr, f"{ms} ms" if ms is not None else badge))

    if not vpns and not proxies:
        return [], [], "Не найдено поддерживаемых ссылок (vless/vmess/trojan/ss/JSON/proxy)."

    return vpns, proxies, f"Импортировано: {len(vpns)} VPN, {len(proxies)} Proxy"


def _build_stream_settings(network: str, security: str, host: str, q_get) -> dict:
    stream: dict = {"network": network or "tcp", "security": security or "none"}

    if security == "reality":
        stream["realitySettings"] = {
            "show": False,
            "fingerprint": q_get("fp", "chrome"),
            "serverName": q_get("sni", host),
            "publicKey": q_get("pbk", ""),
            "shortId": q_get("sid", ""),
            "spiderX": q_get("spx", "/"),
        }
    elif security == "tls":
        tls_cfg: dict = {
            "serverName": q_get("sni", host),
            "fingerprint": q_get("fp", "chrome"),
            "allowInsecure": q_get("allowInsecure", "0") in ("1", "true", "True"),
        }
        alpn = q_get("alpn", "")
        if alpn:
            tls_cfg["alpn"] = [x.strip() for x in alpn.split(",") if x.strip()]
        stream["tlsSettings"] = tls_cfg

    if network == "ws":
        ws_host = q_get("host", q_get("sni", host))
        stream["wsSettings"] = {
            "path": q_get("path", "/"),
            "headers": {"Host": ws_host} if ws_host else {},
        }
    elif network == "grpc":
        stream["grpcSettings"] = {
            "serviceName": q_get("serviceName", q_get("path", "")),
            "multiMode": q_get("mode", "") == "multi",
        }
    elif network == "httpupgrade":
        stream["httpupgradeSettings"] = {
            "path": q_get("path", "/"),
            "host": q_get("host", q_get("sni", host)),
        }
    elif network in ("xhttp", "splithttp"):
        stream["xhttpSettings"] = {
            "path": q_get("path", "/"),
            "host": q_get("host", q_get("sni", host)),
            "mode": q_get("mode", "auto"),
        }

    return stream


def build_xray_config(raw_source: str) -> tuple[dict | None, str]:
    """Генерирует валидный Xray-core JSON с безопасным обходом локальных адресов."""
    s = raw_source.strip()
    if not s:
        return None, "У выбранного узла нет конфигурации (импортируйте конфиг Happ или обновите список с GitHub)."

    local_inbounds = [
        {
            "tag": "socks-in",
            "port": LOCAL_SOCKS_PORT,
            "listen": "127.0.0.1",
            "protocol": "socks",
            "settings": {"auth": "noauth", "udp": True},
            "sniffing": {"enabled": True, "destOverride": ["http", "tls", "quic"]},
        },
        {
            "tag": "http-in",
            "port": LOCAL_HTTP_PORT,
            "listen": "127.0.0.1",
            "protocol": "http",
            "sniffing": {"enabled": True, "destOverride": ["http", "tls", "quic"]},
        },
    ]

    safe_routing = {
        "domainStrategy": "AsIs",
        "rules": [
            {
                "type": "field",
                "ip": ["127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "::1/128"],
                "outboundTag": "direct",
            }
        ],
    }

    if s.startswith("{"):
        try:
            data = copy.deepcopy(json.loads(s))
            if "outbounds" in data and isinstance(data["outbounds"], list):
                data["inbounds"] = local_inbounds
                data.setdefault("log", {"loglevel": "warning"})
                has_direct = any(isinstance(ob, dict) and ob.get("tag") == "direct" for ob in data["outbounds"])
                if not has_direct:
                    data["outbounds"].append({"tag": "direct", "protocol": "freedom"})
                data.setdefault("routing", safe_routing)
                return data, ""
            if "protocol" in data:
                return {
                    "log": {"loglevel": "warning"},
                    "inbounds": local_inbounds,
                    "outbounds": [
                        data,
                        {"tag": "direct", "protocol": "freedom"},
                        {"tag": "block", "protocol": "blackhole"},
                    ],
                    "routing": safe_routing,
                }, ""
            return None, "JSON не содержит секции outbounds или protocol."
        except Exception as exc:
            return None, f"Ошибка JSON-конфига: {exc}"

    low = s.lower()
    outbound: dict | None = None

    if low.startswith("vless://"):
        parsed = urllib.parse.urlsplit(s)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        q_get = lambda k, d="": (qs.get(k, [d])[0] or d).strip()
        uuid = urllib.parse.unquote(parsed.username or "")
        host = parsed.hostname or ""
        port = parsed.port or 443
        if not uuid or not host:
            return None, "Некорректная VLESS-ссылка (отсутствует UUID или хост)."

        user_obj: dict = {"id": uuid, "encryption": q_get("encryption", "none")}
        flow = q_get("flow", "")
        if flow:
            user_obj["flow"] = flow

        sec = q_get("security", "").lower()
        if not sec and q_get("pbk", ""):
            sec = "reality"
        elif not sec:
            sec = "none"

        outbound = {
            "tag": "proxy",
            "protocol": "vless",
            "settings": {"vnext": [{"address": host, "port": port, "users": [user_obj]}]},
            "streamSettings": _build_stream_settings(q_get("type", "tcp").lower(), sec, host, q_get),
        }

    elif low.startswith("vmess://"):
        try:
            payload = s[8:].strip()
            pad = "=" * ((4 - len(payload) % 4) % 4)
            v = json.loads(base64.b64decode(payload + pad).decode("utf-8", errors="ignore"))
            host = str(v.get("add", "")).strip()
            port = int(v.get("port", 443) or 443)
            uuid = str(v.get("id", "")).strip()
            aid = int(v.get("aid", 0) or 0)
            net = str(v.get("net", "tcp")).lower()
            sec = "tls" if str(v.get("tls", "")).lower() == "tls" else "none"
            q_map = {
                "sni": str(v.get("sni") or v.get("host") or host),
                "host": str(v.get("host") or host),
                "path": str(v.get("path") or "/"),
                "fp": str(v.get("fp") or "chrome"),
                "alpn": str(v.get("alpn") or ""),
            }
            outbound = {
                "tag": "proxy",
                "protocol": "vmess",
                "settings": {
                    "vnext": [
                        {
                            "address": host,
                            "port": port,
                            "users": [
                                {
                                    "id": uuid,
                                    "alterId": aid,
                                    "security": str(v.get("scy") or "auto"),
                                }
                            ],
                        }
                    ]
                },
                "streamSettings": _build_stream_settings(net, sec, host, lambda k, d="": q_map.get(k, d)),
            }
        except Exception as exc:
            return None, f"Ошибка декодирования VMess: {exc}"

    elif low.startswith("trojan://"):
        parsed = urllib.parse.urlsplit(s)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        q_get = lambda k, d="": (qs.get(k, [d])[0] or d).strip()
        pwd = urllib.parse.unquote(parsed.username or "")
        host = parsed.hostname or ""
        port = parsed.port or 443
        if not pwd or not host:
            return None, "Некорректная Trojan-ссылка."
        outbound = {
            "tag": "proxy",
            "protocol": "trojan",
            "settings": {"servers": [{"address": host, "port": port, "password": pwd}]},
            "streamSettings": _build_stream_settings(
                q_get("type", "tcp").lower(),
                q_get("security", "tls").lower(),
                host,
                q_get,
            ),
        }

    elif low.startswith("ss://"):
        try:
            body = s[5:].split("#", 1)[0].split("?", 1)[0].strip()
            if "@" in body:
                userinfo, hp = body.rsplit("@", 1)
                if ":" not in userinfo:
                    pad = "=" * ((4 - len(userinfo) % 4) % 4)
                    userinfo = base64.b64decode(userinfo + pad).decode("utf-8", errors="ignore")
            else:
                pad = "=" * ((4 - len(body) % 4) % 4)
                decoded = base64.b64decode(body + pad).decode("utf-8", errors="ignore")
                userinfo, hp = decoded.rsplit("@", 1)

            method, password = userinfo.split(":", 1)
            host, port_s = hp.rsplit(":", 1)
            port = int(re.sub(r"\D", "", port_s) or 443)
            outbound = {
                "tag": "proxy",
                "protocol": "shadowsocks",
                "settings": {
                    "servers": [
                        {
                            "address": host.strip().strip("[]"),
                            "port": port,
                            "method": method.strip(),
                            "password": password,
                        }
                    ]
                },
            }
        except Exception as exc:
            return None, f"Ошибка декодирования Shadowsocks: {exc}"

    else:
        return None, "Этот протокол (Hysteria2/TUIC) требует sing-box; для Xray используйте VLESS/VMess/Trojan/SS или JSON."

    config = {
        "log": {"loglevel": "warning"},
        "inbounds": local_inbounds,
        "outbounds": [
            outbound,
            {"tag": "direct", "protocol": "freedom"},
            {"tag": "block", "protocol": "blackhole"},
        ],
        "routing": safe_routing,
    }
    return config, ""


# =====================================================================
# ДВИЖОК XRAY-CORE (ЛОГ В ФАЙЛ БЕЗ ЗАВИСАНИЯ PIPE + ПРОВЕРКА ПОРТА)
# =====================================================================


class XrayCoreManager:
    """Управляет запуском, проверкой порта и остановкой ядра Xray-core без блокировки PIPE."""

    def __init__(self):
        self._proc: subprocess.Popen | None = None
        self._log_file = None

    @property
    def log_path(self) -> Path:
        return PATHS.xray_log_path

    def find_xray_binary(self) -> Path | None:
        candidates: list[Path] = []
        if THEME.xray_custom_path:
            candidates.append(Path(THEME.xray_custom_path))
        candidates.append(PATHS.xray_exe_path)
        candidates.append(SCRIPT_DIR / ("xray.exe" if sys.platform.startswith("win") else "xray"))
        candidates.append(RESOURCE_DIR / ("xray.exe" if sys.platform.startswith("win") else "xray"))

        for c in candidates:
            if c.exists() and c.is_file():
                return c

        which_bin = shutil.which("xray")
        if which_bin:
            return Path(which_bin)
        return None

    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def is_port_ready(self, timeout: float = 0.25) -> bool:
        try:
            with socket.create_connection(("127.0.0.1", LOCAL_HTTP_PORT), timeout=timeout):
                return True
        except Exception:
            return False

    def read_last_log_error(self) -> str:
        try:
            if self.log_path.exists():
                lines = [
                    ln.strip()
                    for ln in self.log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
                    if ln.strip()
                ]
                if lines:
                    return lines[-1][:130]
        except Exception:
            pass
        return "процесс Xray завершился неожиданно"

    def _wait_for_local_port(self, timeout_sec: float = 3.2) -> bool:
        deadline = time.perf_counter() + timeout_sec
        while time.perf_counter() < deadline:
            if self._proc is None or self._proc.poll() is not None:
                return False
            if self.is_port_ready(timeout=0.15):
                return True
            time.sleep(0.1)
        return False

    def start(self, raw_config: str) -> tuple[bool, str]:
        self.stop()

        xray_bin = self.find_xray_binary()
        if xray_bin is None:
            return False, "NO_XRAY"

        cfg, err = build_xray_config(raw_config)
        if cfg is None:
            return False, err

        try:
            PATHS.vpn_dir.mkdir(parents=True, exist_ok=True)
            PATHS.active_xray_config_path.write_text(
                json.dumps(cfg, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            self._log_file = self.log_path.open("w", encoding="utf-8", errors="ignore")
        except Exception as exc:
            return False, f"Не удалось подготовить файлы Xray: {exc}"

        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0
        try:
            self._proc = subprocess.Popen(
                [str(xray_bin), "run", "-c", str(PATHS.active_xray_config_path)],
                cwd=str(xray_bin.parent),
                stdout=self._log_file,
                stderr=subprocess.STDOUT,
                creationflags=creation_flags,
            )
        except Exception as exc:
            self.stop()
            return False, f"Ошибка запуска xray.exe: {exc}"

        if not self._wait_for_local_port(timeout_sec=3.2):
            reason = self.read_last_log_error()
            self.stop()
            return False, f"Xray не поднял туннель: {reason}"

        ok_proxy, proxy_msg = WIN_PROXY.enable(f"127.0.0.1:{LOCAL_HTTP_PORT}", is_socks=False)
        if not ok_proxy:
            self.stop()
            return False, f"Не удалось включить системный прокси: {proxy_msg}"

        return True, f"Локальный туннель 127.0.0.1:{LOCAL_HTTP_PORT} активен"

    def stop(self) -> None:
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=1.5)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None

        if self._log_file is not None:
            try:
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None


XRAY_MANAGER = XrayCoreManager()


class XrayDownloadWorker(QThread):
    """Скачивает официальный Xray-core (64-bit) с GitHub Releases в VPN/bin/ в обход сломанного прокси."""

    progressChanged = Signal(int, str)
    downloadFinished = Signal(bool, str)

    def run(self) -> None:
        if not sys.platform.startswith("win"):
            self.downloadFinished.emit(False, "Автозагрузка Xray настроена под Windows 64-bit.")
            return

        ctx = ssl.create_default_context()
        req = urllib.request.Request(
            XRAY_RELEASE_ZIP_URL,
            headers={"User-Agent": f"ProxyVPNInstrument/{APP_VERSION}"},
        )

        last_err = ""
        for use_direct in (True, False):
            try:
                self.progressChanged.emit(5, "Подключение к GitHub Releases (XTLS/Xray-core)...")
                buf = io.BytesIO()
                opener = (
                    urllib.request.build_opener(
                        urllib.request.ProxyHandler({}),
                        urllib.request.HTTPSHandler(context=ctx),
                    )
                    if use_direct
                    else urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
                )
                with opener.open(req, timeout=25.0) as resp:
                    total = int(resp.headers.get("Content-Length") or 0)
                    downloaded = 0
                    while True:
                        if self.isInterruptionRequested():
                            self.downloadFinished.emit(False, "Загрузка отменена.")
                            return
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        buf.write(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            pct = min(90, int((downloaded / total) * 85) + 5)
                            self.progressChanged.emit(pct, f"Скачивание Xray-core: {downloaded / 1048576:.1f} МБ...")

                self.progressChanged.emit(92, "Распаковка xray.exe, geoip.dat и geosite.dat...")
                PATHS.xray_dir.mkdir(parents=True, exist_ok=True)
                extracted_exe = False
                with zipfile.ZipFile(buf) as zf:
                    for member in zf.namelist():
                        base_name = Path(member).name.lower()
                        if base_name in ("xray.exe", "geoip.dat", "geosite.dat"):
                            target = PATHS.xray_dir / Path(member).name
                            with zf.open(member) as src, target.open("wb") as dst:
                                shutil.copyfileobj(src, dst)
                            if base_name == "xray.exe":
                                extracted_exe = True

                if not extracted_exe:
                    self.downloadFinished.emit(False, "В архиве не найден xray.exe.")
                    return

                self.progressChanged.emit(100, "Xray-core готов к работе")
                self.downloadFinished.emit(True, str(PATHS.xray_exe_path))
                return
            except Exception as exc:
                last_err = str(exc)
                continue

        self.downloadFinished.emit(False, f"Ошибка скачивания Xray-core: {last_err}")


class TunnelHealthWorker(QThread):
    """
    Проверяет реальную проходимость трафика и внешний IP через:
    - mode == 'vpn'    : через локальный Xray HTTP-туннель 127.0.0.1:10809
    - mode == 'proxy'  : через выбранный прямой HTTP или SOCKS5 прокси
    - mode == 'direct' : напрямую без системного прокси (проверка базового интернета)
    Сигнал: (mode, ok, ip_or_status, latency_ms, error_text, silent)
    """

    healthResult = Signal(str, bool, str, int, str, bool)

    def __init__(
        self,
        mode: str,
        proxy_addr: str = "",
        is_socks: bool = False,
        silent: bool = False,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self._mode = mode
        self._proxy_addr = proxy_addr.strip()
        self._is_socks = is_socks
        self._silent = silent

    def _http_probe(self, proxy_url: str | None, timeout: float = 5.5) -> tuple[bool, str, int, str]:
        ctx = ssl.create_default_context()
        handlers = [urllib.request.HTTPSHandler(context=ctx)]
        if proxy_url:
            handlers.insert(0, urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
        else:
            handlers.insert(0, urllib.request.ProxyHandler({}))
        opener = urllib.request.build_opener(*handlers)

        endpoints = [
            ("https://api.ipify.org", True),
            ("https://icanhazip.com", True),
            ("http://cp.cloudflare.com/generate_204", False),
        ]

        last_err = "таймаут ответа сервера"
        for url, expect_ip in endpoints:
            if self.isInterruptionRequested():
                return False, "", 0, "Отменено"
            t0 = time.perf_counter()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": f"ProxyVPNInstrument/{APP_VERSION}"})
                with opener.open(req, timeout=timeout) as resp:
                    ms = max(1, int(round((time.perf_counter() - t0) * 1000)))
                    if expect_ip:
                        ip_text = resp.read(128).decode("utf-8", errors="ignore").strip().splitlines()[0].strip()
                        if re.match(r"^[0-9a-fA-F\.:]{4,45}$", ip_text):
                            return True, ip_text, ms, ""
                    return True, "Онлайн", ms, ""
            except Exception as exc:
                last_err = str(exc)[:95]
                continue

        return False, "", 0, last_err

    def run(self) -> None:
        if self._mode == "vpn":
            if not XRAY_MANAGER.is_running() or not XRAY_MANAGER.is_port_ready(timeout=0.35):
                self.healthResult.emit("vpn", False, "", 0, "Локальный порт Xray 10809 не отвечает", self._silent)
                return
            ok, ip_str, ms, err = self._http_probe(f"http://127.0.0.1:{LOCAL_HTTP_PORT}", timeout=5.5)
            self.healthResult.emit("vpn", ok, ip_str, ms, err, self._silent)
            return

        if self._mode == "proxy":
            clean = self._proxy_addr
            if "://" in clean:
                clean = clean.split("://", 1)[1]
            if "@" in clean:
                clean = clean.rsplit("@", 1)[1]
            clean = clean.split("/", 1)[0].strip()

            if self._is_socks:
                m = re.match(r"^([a-zA-Z0-9\.\-]+):(\d{2,5})$", clean)
                if not m:
                    self.healthResult.emit("proxy", False, "", 0, "Неверный адрес SOCKS5", self._silent)
                    return
                ok, ms, msg = _socks5_handshake_ping(m.group(1), int(m.group(2)), timeout=3.0)
                self.healthResult.emit("proxy", ok, msg if ok else "", ms, "" if ok else msg, self._silent)
                return

            ok, ip_str, ms, err = self._http_probe(f"http://{clean}", timeout=5.0)
            self.healthResult.emit("proxy", ok, ip_str, ms, err, self._silent)
            return

        ok, ip_str, ms, err = self._http_probe(None, timeout=4.5)
        self.healthResult.emit("direct", ok, ip_str, ms, err, self._silent)


# =====================================================================
# ЗАГРУЗКА ЛОКАЛЬНЫХ СПИСКОВ И ФОНОВЫЙ GITHUB SYNC (БЕЗ concurrent.futures)
# =====================================================================


def load_local_proxies() -> list[tuple[str, str, str]]:
    items: list[tuple[str, str, str]] = []
    seen: set[str] = set()

    for path in (PATHS.custom_proxies_path, PATHS.proxy_list_path):
        if not path.exists():
            continue
        try:
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                parsed = _parse_proxy_line(line)
                if parsed and parsed[1] not in seen:
                    seen.add(parsed[1])
                    items.append((parsed[0], parsed[1], parsed[2]))
        except Exception:
            pass

    return items or list(STARTER_PROXIES)


def load_custom_vpns() -> list[tuple[str, str, str, str]]:
    items: list[tuple[str, str, str, str]] = []
    if not PATHS.custom_vpns_path.exists():
        return items
    try:
        data = json.loads(PATHS.custom_vpns_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for entry in data:
                if isinstance(entry, dict) and entry.get("raw"):
                    items.append(
                        (
                            str(entry.get("name", "Happ VPN")),
                            str(entry.get("subtitle", "Custom")),
                            str(entry.get("ping", "Happ")),
                            str(entry.get("raw", "")),
                        )
                    )
    except Exception:
        pass
    return items


def save_custom_vpns(entries: list[tuple[str, str, str, str]]) -> None:
    try:
        PATHS.vpn_dir.mkdir(parents=True, exist_ok=True)
        existing = load_custom_vpns()
        merged = list(entries)
        merged_raws = {m[3] for m in merged}
        for item in existing:
            if item[3] not in merged_raws:
                merged.append(item)
                merged_raws.add(item[3])

        payload = [
            {"name": n, "subtitle": sub, "ping": ping, "raw": raw}
            for n, sub, ping, raw in merged[:100]
        ]
        PATHS.custom_vpns_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def load_local_vpns() -> list[tuple[str, str, str, str]]:
    """Возвращает список (name, subtitle, ping, raw_uri_or_json)."""
    items: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()

    for n, sub, ping, raw in load_custom_vpns():
        key = raw or f"{n}|{sub}"
        if key not in seen:
            seen.add(key)
            items.append((n, sub, ping, raw))

    if PATHS.vpn_dir.exists():
        for txt_file in sorted(PATHS.vpn_dir.glob("*.txt")):
            try:
                text = _maybe_decode_base64(txt_file.read_text(encoding="utf-8", errors="ignore"))
                for line in text.splitlines():
                    parsed = _parse_vpn_line(line)
                    if parsed:
                        key = parsed[5] or f"{parsed[0]}|{parsed[1]}"
                        if key not in seen:
                            seen.add(key)
                            items.append((parsed[0], parsed[1], parsed[2], parsed[5]))
            except Exception:
                pass

    return items or list(STARTER_VPNS)


class GitHubSyncWorker(QThread):
    """Фоновый загрузчик списков Proxy и VPN с GitHub (чистый threading, совместимо с Python 3.15)."""

    syncFinished = Signal(list, list, bool, bool, str)

    def __init__(self, proxy_urls: list[str], vpn_urls: list[str], parent: QObject | None = None):
        super().__init__(parent)
        self._proxy_urls = proxy_urls
        self._vpn_urls = vpn_urls

    def _ping_and_rank_proxies(
        self,
        candidates: list[tuple[str, str, str, str, int]],
        max_out: int = 16,
    ) -> list[tuple[str, str, str]]:
        if not candidates:
            return []

        probe_slice = candidates[:24]
        results: list[tuple[int, str, str, str]] = []
        lock = threading.Lock()
        sem = threading.Semaphore(12)

        def check_one(item: tuple[str, str, str, str, int]) -> None:
            name, sub, fallback_badge, host, port = item
            try:
                ms = _tcp_ping(host, port, timeout=0.65) if (host and port > 0) else None
                res = (ms, name, sub, f"{ms} ms") if ms is not None else (9999, name, sub, fallback_badge)
                with lock:
                    results.append(res)
            finally:
                sem.release()

        threads: list[threading.Thread] = []
        for item in probe_slice:
            if self.isInterruptionRequested():
                break
            sem.acquire()
            t = threading.Thread(target=check_one, args=(item,), daemon=True)
            t.start()
            threads.append(t)

        for t in threads:
            t.join(timeout=1.5)

        results.sort(key=lambda x: x[0])
        return [(name, sub, badge) for _, name, sub, badge in results[:max_out]]

    def _ping_and_rank_vpns(
        self,
        candidates: list[tuple[str, str, str, str, int, str]],
        max_out: int = 16,
    ) -> list[tuple[str, str, str, str]]:
        if not candidates:
            return []

        probe_slice = candidates[:24]
        results: list[tuple[int, str, str, str, str]] = []
        lock = threading.Lock()
        sem = threading.Semaphore(12)

        def check_one(item: tuple[str, str, str, str, int, str]) -> None:
            name, sub, fallback_badge, host, port, raw_uri = item
            try:
                ms = _tcp_ping(host, port, timeout=0.65) if (host and port > 0) else None
                res = (
                    (ms, name, sub, f"{ms} ms", raw_uri)
                    if ms is not None
                    else (9999, name, sub, fallback_badge, raw_uri)
                )
                with lock:
                    results.append(res)
            finally:
                sem.release()

        threads: list[threading.Thread] = []
        for item in probe_slice:
            if self.isInterruptionRequested():
                break
            sem.acquire()
            t = threading.Thread(target=check_one, args=(item,), daemon=True)
            t.start()
            threads.append(t)

        for t in threads:
            t.join(timeout=1.5)

        results.sort(key=lambda x: x[0])
        return [(name, sub, badge, raw_uri) for _, name, sub, badge, raw_uri in results[:max_out]]

    def run(self) -> None:
        github_proxy_ok = False
        github_vpn_ok = False
        proxy_source_name = ""
        vpn_source_name = ""

        # 1. Proxy с GitHub
        fetched_proxies: list[tuple[str, str, str, str, int]] = []
        seen_proxy_addr: set[str] = set()

        for url in self._proxy_urls:
            if self.isInterruptionRequested():
                return
            text = _fetch_text_url(url, timeout=6.0)
            if not text:
                continue
            default_proto = "HTTP" if "http" in url.lower() else "SOCKS5"
            raw_lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
            if len(raw_lines) > 40:
                raw_lines = random.sample(raw_lines[:350], min(40, len(raw_lines[:350])))

            for ln in raw_lines:
                parsed = _parse_proxy_line(ln, default_proto=default_proto)
                if parsed and parsed[1] not in seen_proxy_addr:
                    seen_proxy_addr.add(parsed[1])
                    fetched_proxies.append(parsed)
                    if len(fetched_proxies) >= 24:
                        break
            if fetched_proxies:
                github_proxy_ok = True
                proxy_source_name = url.split("/")[-1]
                break

        if github_proxy_ok:
            ranked_proxies = self._ping_and_rank_proxies(fetched_proxies, max_out=15)
            try:
                PATHS.proxy_dir.mkdir(parents=True, exist_ok=True)
                lines = [
                    f"# Обновлено с GitHub ({time.strftime('%Y-%m-%d %H:%M:%S')}) • {proxy_source_name}",
                ]
                for name, addr, ping in ranked_proxies:
                    lines.append(f"{name} | {addr} | {ping}")
                PATHS.proxy_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            except Exception:
                pass
        final_proxies = load_local_proxies()

        # 2. VPN с GitHub (сохраняем исходные URI для Xray)
        fetched_vpns: list[tuple[str, str, str, str, int, str]] = []
        seen_vpn_key: set[str] = set()

        for url in self._vpn_urls:
            if self.isInterruptionRequested():
                return
            text = _fetch_text_url(url, timeout=6.5)
            if not text:
                continue
            decoded = _maybe_decode_base64(text)
            raw_lines = [ln.strip() for ln in decoded.splitlines() if ln.strip() and not ln.strip().startswith("#")]
            if len(raw_lines) > 40:
                raw_lines = random.sample(raw_lines[:250], min(40, len(raw_lines[:250])))

            for ln in raw_lines:
                parsed = _parse_vpn_line(ln)
                if parsed:
                    key = parsed[5] or f"{parsed[0]}|{parsed[1]}"
                    if key not in seen_vpn_key:
                        seen_vpn_key.add(key)
                        fetched_vpns.append(parsed)
                        if len(fetched_vpns) >= 24:
                            break
            if fetched_vpns:
                github_vpn_ok = True
                vpn_source_name = url.split("/")[-1]
                break

        if github_vpn_ok:
            ranked_vpns = self._ping_and_rank_vpns(fetched_vpns, max_out=15)
            try:
                PATHS.vpn_dir.mkdir(parents=True, exist_ok=True)
                lines = [
                    f"# Обновлено с GitHub ({time.strftime('%Y-%m-%d %H:%M:%S')}) • {vpn_source_name}",
                ]
                for name, proto, ping, raw_uri in ranked_vpns:
                    lines.append(f"{name} | {proto} | {ping} | {raw_uri}")
                PATHS.vpn_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            except Exception:
                pass
        final_vpns = load_local_vpns()

        if github_proxy_ok and github_vpn_ok:
            summary = f"GitHub OK • {len(final_proxies)} Proxy • {len(final_vpns)} VPN"
        elif github_proxy_ok or github_vpn_ok:
            summary = f"Частично с GitHub • {len(final_proxies)} Proxy • {len(final_vpns)} VPN"
        else:
            summary = f"Локальные файлы • {len(final_proxies)} Proxy • {len(final_vpns)} VPN"

        self.syncFinished.emit(final_proxies, final_vpns, github_proxy_ok, github_vpn_ok, summary)


# =====================================================================
# UI КОМПОНЕНТЫ (NOTHING OS + LIQUID GLASS + ELASTIC PHYSICS)
# =====================================================================


def draw_water_caustics(painter: QPainter, rect: QRectF, elapsed: float, strength: float, corner_radius: float) -> None:
    """Рисует мягкие переливы и блики стеклянной водяной темы."""
    if strength <= 0.01:
        return

    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect, corner_radius, corner_radius)
    painter.setClipPath(clip)

    w, h = rect.width(), rect.height()
    cx1 = rect.left() + w * (0.22 + 0.14 * math.sin(elapsed * 0.55))
    cy1 = rect.top() + h * (0.20 + 0.12 * math.cos(elapsed * 0.45))
    r1 = max(w, h) * 0.52
    g1 = QRadialGradient(cx1, cy1, r1)
    g1.setColorAt(0.0, QColor(90, 224, 255, int(62 * strength)))
    g1.setColorAt(0.55, QColor(36, 152, 218, int(26 * strength)))
    g1.setColorAt(1.0, QColor(12, 48, 80, 0))
    painter.fillRect(rect, g1)

    cx2 = rect.left() + w * (0.78 + 0.12 * math.cos(elapsed * 0.48))
    cy2 = rect.top() + h * (0.76 + 0.12 * math.sin(elapsed * 0.60))
    r2 = max(w, h) * 0.48
    g2 = QRadialGradient(cx2, cy2, r2)
    g2.setColorAt(0.0, QColor(140, 245, 255, int(52 * strength)))
    g2.setColorAt(0.6, QColor(34, 130, 190, int(20 * strength)))
    g2.setColorAt(1.0, QColor(10, 32, 54, 0))
    painter.fillRect(rect, g2)

    sheen = QLinearGradient(rect.topLeft(), QPointF(rect.left() + w * 0.4, rect.top() + h * 0.55))
    sheen.setColorAt(0.0, QColor(255, 255, 255, int(56 * strength)))
    sheen.setColorAt(0.32, QColor(210, 248, 255, int(18 * strength)))
    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillRect(rect, sheen)

    painter.restore()


class NothingScrollBar(QScrollBar):
    """Стилизованная прокрутка с точечной дорожкой и капсульным ползунком."""

    def __init__(self, orientation: Qt.Orientation = Qt.Orientation.Vertical, parent: QWidget | None = None):
        super().__init__(orientation, parent)
        self._hover_ratio = 0.0
        self.setFixedWidth(12)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(220)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover_val)

        THEME.themeChanged.connect(self.update)

    def _on_hover_val(self, val: float) -> None:
        self._hover_ratio = float(val)
        self.update()

    def enterEvent(self, event) -> None:
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_ratio)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_ratio)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        if self.maximum() <= self.minimum():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        slider_rect = self.style().subControlRect(
            QStyle.ComplexControl.CC_ScrollBar,
            opt,
            QStyle.SubControl.SC_ScrollBarSlider,
            self,
        )

        cx = self.width() / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(THEME.color("scroll_dot"))
        y = 8.0
        while y < self.height() - 6.0:
            painter.drawEllipse(QPointF(cx, y), 1.15, 1.15)
            y += 7.5

        if slider_rect.isValid():
            bar_w = 4.6 + self._hover_ratio * 2.8
            bar_h = max(28.0, float(slider_rect.height()) - 6.0)
            bar_y = max(3.0, min(self.height() - bar_h - 3.0, float(slider_rect.top()) + 3.0))
            capsule = QRectF(cx - bar_w / 2.0, bar_y, bar_w, bar_h)

            handle_col = lerp_color(THEME.color("scroll_handle"), THEME.color("scroll_hover"), self._hover_ratio)
            painter.setBrush(handle_col)
            painter.drawRoundedRect(capsule, bar_w / 2.0, bar_w / 2.0)

            mid_y = capsule.center().y()
            dot_col = QColor(255, 255, 255, int(130 + 100 * self._hover_ratio))
            painter.setBrush(dot_col)
            painter.drawEllipse(QPointF(cx, mid_y), 1.3, 1.3)

        painter.end()


class SmoothScrollArea(QScrollArea):
    """Область прокрутки без прозрачных артефактов на Windows и с плавной инерцией."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self._sb = NothingScrollBar(Qt.Orientation.Vertical, self)
        self.setVerticalScrollBar(self._sb)

        self.setAutoFillBackground(False)
        self.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.viewport().setAutoFillBackground(False)
        self.viewport().setStyleSheet("background: transparent;")

        self._target_scroll = 0
        self._scroll_anim = QPropertyAnimation(self._sb, b"value", self)
        self._scroll_anim.setDuration(240)
        self._scroll_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            super().wheelEvent(event)
            return

        if self._scroll_anim.state() != QPropertyAnimation.State.Running:
            self._target_scroll = self._sb.value()

        step = int(-delta * 0.65)
        self._target_scroll = max(self._sb.minimum(), min(self._sb.maximum(), self._target_scroll + step))

        self._scroll_anim.stop()
        self._scroll_anim.setStartValue(self._sb.value())
        self._scroll_anim.setEndValue(self._target_scroll)
        self._scroll_anim.start()
        event.accept()


class TransparentContainer(QWidget):
    """Контейнер для QScrollArea, который не перетирает фон родительского окна."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAutoFillBackground(False)
        self.setStyleSheet("background: transparent;")


class PillBadge(QWidget):
    """Компактный бейдж с плавным перекрашиванием при смене темы."""

    def __init__(self, text: str, accent_style: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self._text = text
        self._accent_style = accent_style
        self.setFixedHeight(26)
        self.setAutoFillBackground(False)
        self._update_width()
        THEME.themeChanged.connect(self.update)

    def _update_width(self) -> None:
        self.setFixedWidth(max(46, len(self._text) * 8 + 22))

    def setText(self, text: str) -> None:
        self._text = text
        self._update_width()
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.8, 0.8, self.width() - 1.6, self.height() - 1.6)

        if self._accent_style:
            acc = THEME.color("accent")
            bg = QColor(acc.red(), acc.green(), acc.blue(), 48)
            border = QColor(acc.red(), acc.green(), acc.blue(), 155)
            fg = THEME.color("text_primary")
        else:
            bg = THEME.color("badge_bg")
            border = THEME.color("btn_border")
            fg = THEME.color("badge_text")

        path = QPainterPath()
        path.addRoundedRect(rect, 11.0, 11.0)
        painter.fillPath(path, bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)

        painter.setFont(get_soft_font(8, bold=True))
        painter.setPen(fg)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._text)
        painter.end()


class ElasticSegmentBar(QWidget):
    """Универсальный эластичный переключатель сегментов (для страниц, тем и настроек)."""

    selectionChanged = Signal(int, str)

    def __init__(
        self,
        options: list[tuple[str, str]],
        initial_key: str | None = None,
        width: int = 360,
        height: int = 38,
        font_size: int = 9,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._options = options
        self._font_size = font_size
        self._active_idx = 0
        if initial_key is not None:
            for i, (k, _) in enumerate(options):
                if k == initial_key:
                    self._active_idx = i
                    break
        self._hover_idx = -1
        self._pill_x = float(self._active_idx)

        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setAutoFillBackground(False)

        self._pill_anim = QVariantAnimation(self)
        self._pill_anim.setDuration(380)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(1.45)
        self._pill_anim.setEasingCurve(curve)
        self._pill_anim.valueChanged.connect(self._on_pill_move)

        THEME.themeChanged.connect(self.update)

    @property
    def active_key(self) -> str:
        return self._options[self._active_idx][0]

    def set_active_key(self, key: str, animated: bool = True) -> None:
        for i, (k, _) in enumerate(self._options):
            if k == key:
                self.set_active_index(i, animated=animated, emit_signal=False)
                break

    def set_active_index(self, idx: int, animated: bool = True, emit_signal: bool = False) -> None:
        idx = max(0, min(len(self._options) - 1, idx))
        if idx == self._active_idx and animated:
            return
        self._active_idx = idx
        if animated:
            self._pill_anim.stop()
            self._pill_anim.setStartValue(self._pill_x)
            self._pill_anim.setEndValue(float(idx))
            self._pill_anim.start()
        else:
            self._pill_anim.stop()
            self._pill_x = float(idx)
            self.update()
        if emit_signal:
            self.selectionChanged.emit(idx, self._options[idx][0])

    def _on_pill_move(self, val: float) -> None:
        self._pill_x = float(val)
        self.update()

    def mouseMoveEvent(self, event) -> None:
        seg_w = self.width() / len(self._options)
        idx = max(0, min(len(self._options) - 1, int(event.position().x() // seg_w)))
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_idx = -1
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            seg_w = self.width() / len(self._options)
            idx = max(0, min(len(self._options) - 1, int(event.position().x() // seg_w)))
            if idx != self._active_idx:
                self.set_active_index(idx, animated=True, emit_signal=True)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        outer = QRectF(0.8, 0.8, self.width() - 1.6, self.height() - 1.6)
        outer_r = min(16.0, self.height() / 2.0 - 1.0)
        path = QPainterPath()
        path.addRoundedRect(outer, outer_r, outer_r)
        painter.fillPath(path, THEME.color("badge_bg"))
        painter.setPen(QPen(THEME.color("btn_border"), 1.0))
        painter.drawPath(path)

        pad = 3.5
        seg_w = (self.width() - pad * 2) / len(self._options)
        pill_rect = QRectF(pad + self._pill_x * seg_w, pad, seg_w, self.height() - pad * 2)
        pill_r = max(8.0, outer_r - 3.0)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(THEME.color("accent"))
        painter.drawRoundedRect(pill_rect, pill_r, pill_r)

        painter.setFont(get_soft_font(self._font_size, bold=True))
        for i, (_, label) in enumerate(self._options):
            cell = QRectF(pad + i * seg_w, 0, seg_w, self.height())
            if i == self._active_idx:
                painter.setPen(QColor("#FFFFFF"))
            elif i == self._hover_idx:
                painter.setPen(THEME.color("text_primary"))
            else:
                painter.setPen(THEME.color("text_secondary"))
            painter.drawText(cell, Qt.AlignmentFlag.AlignCenter, label)

        painter.end()


class AccentSwatchButton(QWidget):
    """Круглая эластичная кнопка выбора акцентного цвета в настройках."""

    clicked = Signal(str)

    def __init__(self, key: str, label: str, hex_color: str | None, parent: QWidget | None = None):
        super().__init__(parent)
        self._key = key
        self._label = label
        self._hex = hex_color
        self._hovered = False
        self._selected = THEME.accent_key == key
        self._scale = 1.0

        self.setFixedSize(44, 44)
        self.setToolTip(label)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoFillBackground(False)

        self._anim = QPropertyAnimation(self, b"swatchScale", self)
        self._anim.setDuration(260)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(2.6)
        self._anim.setEasingCurve(curve)

        THEME.themeChanged.connect(self._sync_selected)

    def get_swatch_scale(self) -> float:
        return self._scale

    def set_swatch_scale(self, val: float) -> None:
        self._scale = val
        self.update()

    swatchScale = Property(float, get_swatch_scale, set_swatch_scale)

    def _sync_selected(self) -> None:
        self._selected = THEME.accent_key == self._key
        self.update()

    def _animate(self, target: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._animate(1.14)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._animate(1.0)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self._key)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        base_r = min(18.5, 13.5 * self._scale)

        if self._selected:
            painter.setPen(QPen(THEME.color("text_primary"), 2.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center, base_r + 3.0, base_r + 3.0)

        painter.setPen(Qt.PenStyle.NoPen)
        if self._hex is None:
            grad = QLinearGradient(center.x() - base_r, center.y() - base_r, center.x() + base_r, center.y() + base_r)
            grad.setColorAt(0.0, QColor("#D71921"))
            grad.setColorAt(1.0, QColor("#38CAFF"))
            painter.setBrush(grad)
        else:
            painter.setBrush(QColor(self._hex))

        painter.drawEllipse(center, base_r, base_r)

        if self._hex is None:
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(get_soft_font(7, bold=True))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "AUTO")
        elif self._selected:
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(get_soft_font(9, bold=True))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "✓")

        painter.end()


class ElasticButton(QWidget):
    """Кнопка с закруглёнными углами, эластичной анимацией и строгим удержанием внутри границ."""

    clicked = Signal()

    def __init__(
        self,
        text: str = "",
        subtitle: str = "",
        badge_text: str = "",
        accent_color: str | None = None,
        solid_accent: bool = False,
        danger_style: bool = False,
        radius: int = 16,
        checkable: bool = False,
        height: int = 48,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._text = text
        self._subtitle = subtitle
        self._badge_text = badge_text
        self._custom_accent = QColor(accent_color) if accent_color else None
        self._solid_accent = solid_accent
        self._danger_style = danger_style
        self._radius = radius
        self._checkable = checkable
        self._checked = False
        self._hovered = False
        self._pressed = False
        self._scale = 1.0
        self._enabled_state = True

        self.setFixedHeight(height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAutoFillBackground(False)

        self._anim = QPropertyAnimation(self, b"elasticScale", self)
        self._anim.setDuration(300)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(2.2)
        self._anim.setEasingCurve(curve)

        THEME.themeChanged.connect(self.update)

    def get_elastic_scale(self) -> float:
        return self._scale

    def set_elastic_scale(self, value: float) -> None:
        self._scale = value
        self.update()

    elasticScale = Property(float, get_elastic_scale, set_elastic_scale)

    def setBusy(self, busy: bool) -> None:
        self._enabled_state = not busy
        self.setCursor(Qt.CursorShape.WaitCursor if busy else Qt.CursorShape.PointingHandCursor)
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, state: bool) -> None:
        if self._checked != state:
            self._checked = state
            self.update()

    def setText(self, text: str) -> None:
        self._text = text
        self.update()

    def setSubtitle(self, subtitle: str) -> None:
        self._subtitle = subtitle
        self.update()

    def setBadgeText(self, badge: str) -> None:
        self._badge_text = badge
        self.update()

    def setSolidAccent(self, state: bool) -> None:
        self._solid_accent = state
        self.update()

    def setCustomAccent(self, color_hex: str | None) -> None:
        self._custom_accent = QColor(color_hex) if color_hex else None
        self.update()

    def _accent(self) -> QColor:
        if self._danger_style:
            return QColor("#FF453A")
        if self._custom_accent is not None:
            return self._custom_accent
        return THEME.color("accent")

    def _animate_to(self, target: float, duration: int = 300, overshoot: float = 2.2) -> None:
        self._anim.stop()
        self._anim.setDuration(duration)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(overshoot)
        self._anim.setEasingCurve(curve)
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:
        if not self._enabled_state:
            return
        self._hovered = True
        self._animate_to(1.024, duration=300, overshoot=2.4)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._pressed = False
        self._animate_to(1.0, duration=260, overshoot=1.6)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if not self._enabled_state:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self._animate_to(0.96, duration=130, overshoot=1.1)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if not self._enabled_state:
            return
        if event.button() == Qt.MouseButton.LeftButton and self._pressed:
            self._pressed = False
            inside = self.rect().contains(event.position().toPoint())
            if inside:
                if self._checkable:
                    self._checked = not self._checked
                self._animate_to(1.024, duration=320, overshoot=2.6)
                self.clicked.emit()
            else:
                self._animate_to(1.0, duration=240, overshoot=1.6)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if not self._enabled_state:
            painter.setOpacity(0.65)

        pad_x = 6.0
        pad_y = 4.0
        base_rect = QRectF(
            pad_x,
            pad_y,
            max(10.0, self.width() - pad_x * 2),
            max(10.0, self.height() - pad_y * 2),
        )

        cx = base_rect.center().x()
        cy = base_rect.center().y()
        sw = min(self.width() - 3.0, base_rect.width() * self._scale)
        sh = min(self.height() - 3.0, base_rect.height() * self._scale)
        draw_rect = QRectF(cx - sw / 2.0, cy - sh / 2.0, sw, sh)

        accent = self._accent()
        is_solid = self._solid_accent or (self._checked and not self._badge_text and not self._subtitle)

        if self._danger_style:
            fill = QColor(255, 69, 58, 52 if self._hovered else 30)
            border = QColor(255, 69, 58, 210 if self._hovered else 130)
            text_col = QColor("#FF5C52") if THEME.theme_name != "glass" else QColor("#FFD1CE")
        elif is_solid:
            fill = QColor(accent)
            if self._hovered:
                fill = fill.lighter(112)
            border = QColor(255, 255, 255, 70 if THEME.water_strength > 0.3 else 30)
            text_col = QColor("#FFFFFF")
        elif self._checked:
            fill = QColor(THEME.color("btn_active"))
            if self._hovered:
                fill = lerp_color(fill, THEME.color("btn_hover"), 0.35)
            border = QColor(accent.red(), accent.green(), accent.blue(), 205)
            text_col = THEME.color("text_primary")
        elif self._hovered:
            fill = THEME.color("btn_hover")
            border = THEME.color("btn_hover_border")
            text_col = THEME.color("text_primary")
        else:
            fill = THEME.color("btn_bg")
            border = THEME.color("btn_border")
            text_col = THEME.color("text_primary")

        path = QPainterPath()
        path.addRoundedRect(draw_rect, self._radius, self._radius)
        painter.fillPath(path, fill)

        ws = THEME.water_strength
        if ws > 0.05:
            sheen = QLinearGradient(
                draw_rect.topLeft(),
                QPointF(draw_rect.left(), draw_rect.top() + draw_rect.height() * 0.55),
            )
            sheen.setColorAt(0.0, QColor(255, 255, 255, int(46 * ws)))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.save()
            painter.setClipPath(path)
            painter.fillRect(draw_rect, sheen)
            painter.restore()

        pen = QPen(border, 1.3 if (self._hovered or self._checked) else 1.0)
        painter.setPen(pen)
        painter.drawPath(path)

        left_pad = draw_rect.left() + 13.0
        right_pad = draw_rect.right() - 13.0

        if self._badge_text:
            if self._subtitle:
                badge_w = max(50.0, len(self._badge_text) * 7.2 + 14.0)
                badge_h = 24.0
                badge_rect = QRectF(right_pad - badge_w, cy - badge_h / 2.0, badge_w, badge_h)

                if self._checked:
                    badge_bg = QColor(accent.red(), accent.green(), accent.blue(), 46)
                    badge_fg = accent
                else:
                    badge_bg = THEME.color("badge_bg")
                    badge_fg = THEME.color("badge_text")

                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(badge_bg)
                painter.drawRoundedRect(badge_rect, 10.0, 10.0)

                painter.setFont(get_soft_font(8, bold=True))
                painter.setPen(badge_fg)
                painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, self._badge_text)

                text_left = left_pad
                text_right = badge_rect.left() - 8.0
            else:
                badge_rect = QRectF(left_pad, cy - 13.0, 26.0, 26.0)
                badge_bg = QColor(accent) if (self._checked or self._danger_style) else THEME.color("badge_bg")
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(badge_bg)
                painter.drawRoundedRect(badge_rect, 9.0, 9.0)

                painter.setFont(get_soft_font(8, bold=True))
                painter.setPen(
                    QColor("#FFFFFF") if (self._checked or self._danger_style) else THEME.color("text_primary")
                )
                painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, self._badge_text)

                if not self._danger_style and self._checkable:
                    dot_r = 4.2
                    dot_color = accent if self._checked else THEME.color("divider")
                    painter.setBrush(dot_color)
                    painter.drawEllipse(QPointF(right_pad - dot_r, cy), dot_r, dot_r)
                    text_right = right_pad - 16.0
                else:
                    text_right = right_pad

                text_left = badge_rect.right() + 10.0
        else:
            text_left = left_pad
            text_right = right_pad

        if self._subtitle:
            painter.setFont(get_soft_font(10, bold=True))
            painter.setPen(text_col)
            title_rect = QRectF(text_left, draw_rect.top() + 7.0, max(10.0, text_right - text_left), 20.0)
            fm_t = painter.fontMetrics()
            elided_title = fm_t.elidedText(self._text, Qt.TextElideMode.ElideRight, int(title_rect.width()))
            painter.drawText(title_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided_title)

            painter.setFont(get_soft_font(8, bold=False))
            painter.setPen(THEME.color("text_secondary"))
            sub_rect = QRectF(text_left, draw_rect.top() + 26.0, max(10.0, text_right - text_left), 16.0)
            fm_s = painter.fontMetrics()
            elided_sub = fm_s.elidedText(self._subtitle, Qt.TextElideMode.ElideRight, int(sub_rect.width()))
            painter.drawText(sub_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided_sub)
        else:
            painter.setFont(get_soft_font(9 if self.height() < 42 else 10, bold=True))
            painter.setPen(text_col)
            align = (
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                if self._badge_text
                else Qt.AlignmentFlag.AlignCenter
            )
            text_rect = QRectF(text_left, draw_rect.top(), max(10.0, text_right - text_left), draw_rect.height())
            painter.drawText(text_rect, align, self._text)

        painter.end()


class MacDotButton(QWidget):
    """Круглая кнопка управления окном в стиле macOS с эластичной реакцией."""

    clicked = Signal()

    def __init__(self, color_hex: str, symbol: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._color = QColor(color_hex)
        self._symbol = symbol
        self._hovered = False
        self._scale = 1.0
        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoFillBackground(False)

        self._anim = QPropertyAnimation(self, b"dotScale", self)
        self._anim.setDuration(240)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(2.6)
        self._anim.setEasingCurve(curve)

    def get_dot_scale(self) -> float:
        return self._scale

    def set_dot_scale(self, val: float) -> None:
        self._scale = val
        self.update()

    dotScale = Property(float, get_dot_scale, set_dot_scale)

    def _animate(self, target: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._animate(1.18)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._animate(1.0)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        r = min(8.2, 6.2 * self._scale)
        center = QPointF(self.width() / 2.0, self.height() / 2.0)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(center, r, r)

        if self._hovered:
            painter.setPen(QColor(20, 20, 20, 215))
            painter.setFont(get_soft_font(8, bold=True))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._symbol)

        painter.end()


class ScreenToast(QWidget):
    """Уведомление в стиле Nothing OS прямо на экране монитора."""

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(400, 74)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._title = "СИСТЕМА ЗАПУЩЕНА"
        self._message = "Proxy - VPN instrument готов к работе"
        self._accent = QColor("#D71921")
        self._start_t = time.perf_counter()
        self._is_closing = False

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.finished.connect(self._on_anim_finished)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(20)
        self._pulse_timer.timeout.connect(self.update)

        THEME.themeChanged.connect(self.update)

    def _on_anim_finished(self) -> None:
        if self._is_closing:
            self._pulse_timer.stop()
            self.hide()
            self._is_closing = False

    def show_notification(
        self,
        title: str,
        message: str,
        accent: str | None = None,
        duration_ms: int = 3800,
    ) -> None:
        self._title = title
        self._message = message
        self._accent = QColor(accent) if accent else THEME.color("accent")
        self._is_closing = False

        screen = QApplication.primaryScreen().availableGeometry()
        target_x = screen.right() - self.width() - 24
        target_y = screen.top() + 24
        start_x = screen.right() + 20

        self._hide_timer.stop()
        self._pos_anim.stop()

        if not self.isVisible():
            self.move(start_x, target_y)
            self.show()

        self.raise_()
        self._pulse_timer.start()

        self._pos_anim.setDuration(440)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(1.45)
        self._pos_anim.setEasingCurve(curve)
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(QPoint(target_x, target_y))
        self._pos_anim.start()

        self._hide_timer.start(duration_ms)

    def dismiss(self) -> None:
        if not self.isVisible() or self._is_closing:
            return
        self._hide_timer.stop()
        self._is_closing = True

        screen = QApplication.primaryScreen().availableGeometry()
        self._pos_anim.stop()
        self._pos_anim.setDuration(300)
        self._pos_anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(QPoint(screen.right() + 30, self.y()))
        self._pos_anim.start()

    def mousePressEvent(self, event) -> None:
        self.dismiss()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 22.0, 22.0)

        painter.fillPath(path, THEME.color("toast_bg"))

        elapsed = time.perf_counter() - self._start_t
        draw_water_caustics(painter, rect, elapsed, THEME.water_strength, 22.0)

        painter.setPen(QPen(THEME.color("toast_border"), 1.25))
        painter.drawPath(path)

        pulse = 0.5 + 0.5 * math.sin(elapsed * 4.0 * math.pi)
        dot_size = 9.5 + pulse * 3.2
        dot_x = 28.0
        dot_y = self.height() / 2.0

        glow = QColor(self._accent)
        glow.setAlpha(int(48 + pulse * 78))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawRoundedRect(
            QRectF(dot_x - dot_size * 0.9, dot_y - dot_size * 0.9, dot_size * 1.8, dot_size * 1.8),
            5.0,
            5.0,
        )

        painter.setBrush(self._accent)
        painter.drawRoundedRect(
            QRectF(dot_x - dot_size / 2.0, dot_y - dot_size / 2.0, dot_size, dot_size),
            2.6,
            2.6,
        )

        painter.setFont(get_soft_font(9, bold=True))
        painter.setPen(THEME.color("text_primary"))
        painter.drawText(
            QRectF(52, 15, self.width() - 66, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._title,
        )

        painter.setFont(get_soft_font(9, bold=False))
        painter.setPen(THEME.color("text_secondary"))
        fm = painter.fontMetrics()
        elided_msg = fm.elidedText(self._message, Qt.TextElideMode.ElideRight, self.width() - 66)
        painter.drawText(
            QRectF(52, 37, self.width() - 66, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided_msg,
        )

        painter.end()


SCREEN_TOAST: ScreenToast | None = None


def notify_screen(title: str, message: str, accent: str | None = None, duration_ms: int = 3800) -> None:
    global SCREEN_TOAST
    if SCREEN_TOAST is None:
        SCREEN_TOAST = ScreenToast()
    SCREEN_TOAST.show_notification(title, message, accent, duration_ms)


class GlassCard(QFrame):
    """Закруглённая панель без прозрачных артефактов, с поддержкой 3 тем."""

    def __init__(self, radius: int = 22, parent: QWidget | None = None):
        super().__init__(parent)
        self._radius = radius
        self.setAutoFillBackground(False)
        THEME.themeChanged.connect(self.update)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(0.8, 0.8, self.width() - 1.6, self.height() - 1.6)
        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        painter.fillPath(path, THEME.color("card_bg"))

        ws = THEME.water_strength
        if ws > 0.03:
            painter.save()
            painter.setClipPath(path)
            gloss = QLinearGradient(
                rect.topLeft(),
                QPointF(rect.left() + rect.width() * 0.35, rect.top() + rect.height() * 0.45),
            )
            gloss.setColorAt(0.0, QColor(255, 255, 255, int(48 * ws)))
            gloss.setColorAt(0.45, QColor(175, 240, 255, int(18 * ws)))
            gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(rect, gloss)
            painter.restore()

        painter.setPen(QPen(THEME.color("card_border"), 1.1))
        painter.drawPath(path)
        painter.end()


class DotProgressBar(QWidget):
    """Прогресс-бар в стиле точечной матрицы Nothing OS."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._progress = 0.0
        self.setFixedHeight(22)
        self.setAutoFillBackground(False)
        THEME.themeChanged.connect(self.update)

    def setProgress(self, value: float) -> None:
        self._progress = max(0.0, min(1.0, value))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 10.0, 10.0)
        painter.fillPath(path, THEME.color("badge_bg"))
        painter.setPen(QPen(THEME.color("btn_border"), 1.0))
        painter.drawPath(path)

        dots_count = 34
        pad_x = 9.0
        usable_w = max(10.0, self.width() - pad_x * 2)
        step = usable_w / max(1, dots_count - 1)
        cy = self.height() / 2.0
        active_dots = int(round(self._progress * dots_count))

        acc = THEME.color("accent")
        idle = THEME.color("divider")

        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(dots_count):
            x = pad_x + i * step
            if i < active_dots:
                painter.setBrush(acc)
                size = 6.2
                painter.drawRoundedRect(QRectF(x - size / 2, cy - size / 2, size, size), 2.0, 2.0)
            else:
                painter.setBrush(idle)
                painter.drawEllipse(QPointF(x, cy), 2.0, 2.0)

        painter.end()
# ================= НАЧАЛО ЧАСТИ 3 ИЗ 3 =================
# ДИАЛОГИ (ДОБАВИТЬ PROXY, ИМПОРТ HAPP, ИСТОЧНИКИ GITHUB, УДАЛЕНИЕ)
# =====================================================================


class AddProxyDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(390, 296)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        self._title = QLabel("Добавить прямой Proxy")
        self._title.setFont(get_soft_font(13, bold=True))
        layout.addWidget(self._title)

        self.proto_bar = ElasticSegmentBar(
            [("HTTP", "HTTP / HTTPS"), ("SOCKS5", "SOCKS5")],
            initial_key="HTTP",
            width=342,
            height=36,
            font_size=9,
        )
        layout.addWidget(self.proto_bar)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Название (например, Finland Direct)")
        self.name_input.setFont(get_soft_font(10, bold=False))
        layout.addWidget(self.name_input)

        self.addr_input = QLineEdit()
        self.addr_input.setPlaceholderText("Хост:Порт (например, 185.44.12.9:8080)")
        self.addr_input.setFont(get_soft_font(10, bold=False))
        layout.addWidget(self.addr_input)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        cancel_btn = ElasticButton("Отмена", radius=14, height=44)
        cancel_btn.clicked.connect(self.reject)

        add_btn = ElasticButton("Добавить", solid_accent=True, radius=14, height=44)
        add_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(add_btn)
        layout.addLayout(btn_row)

        self._apply_theme()
        THEME.themeChanged.connect(self._apply_theme)

    def _apply_theme(self) -> None:
        pal = self._title.palette()
        pal.setColor(QPalette.ColorRole.WindowText, THEME.color("text_primary"))
        self._title.setPalette(pal)

        bg = THEME.color("input_bg").name(QColor.NameFormat.HexArgb)
        fg = THEME.color("text_primary").name()
        brd = THEME.color("btn_border").name(QColor.NameFormat.HexArgb)
        acc = THEME.color("accent").name()
        style = f"""
            QLineEdit {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {brd};
                border-radius: 13px;
                padding: 9px 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {acc};
            }}
        """
        self.name_input.setStyleSheet(style)
        self.addr_input.setStyleSheet(style)
        self.update()

    def get_values(self) -> tuple[str, str, str]:
        proto = self.proto_bar.active_key
        raw_name = self.name_input.text().strip()
        name = raw_name if raw_name else f"Custom {proto}"
        if proto.lower() not in name.lower():
            name = f"{name} ({proto})"
        addr = self.addr_input.text().strip() or "127.0.0.1:8080"
        return name, addr, proto

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 24.0, 24.0)
        painter.fillPath(path, THEME.color("toast_bg"))
        draw_water_caustics(painter, rect, time.perf_counter(), THEME.water_strength, 24.0)
        painter.setPen(QPen(THEME.color("toast_border"), 1.2))
        painter.drawPath(path)
        painter.end()


class HappImportWorker(QThread):
    """Фоновый парсер/загрузчик ссылок Happ, подписок, URI и JSON без зависания окна."""

    importDone = Signal(list, list, str)

    def __init__(self, raw_text: str, parent: QObject | None = None):
        super().__init__(parent)
        self._raw_text = raw_text

    def run(self) -> None:
        vpns, proxies, msg = parse_happ_payload(self._raw_text)
        self.importDone.emit(vpns, proxies, msg)


class HappImportDialog(QDialog):
    """Импорт прямых VPN и Proxy из Happ: vless/vmess/trojan/ss, happ://add/..., подписки, JSON."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(560, 420)

        self._worker: HappImportWorker | None = None
        self.imported_vpns: list[tuple[str, str, str, str]] = []
        self.imported_proxies: list[tuple[str, str, str]] = []
        self.import_summary: str = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(10)

        top = QHBoxLayout()
        self._title = QLabel("Импорт из Happ / Прямые конфиги")
        self._title.setFont(get_soft_font(14, bold=True))
        top.addWidget(self._title)
        top.addStretch()

        paste_btn = ElasticButton("Вставить из буфера", radius=13, height=36)
        paste_btn.setFixedWidth(164)
        paste_btn.clicked.connect(self._paste_clipboard)
        top.addWidget(paste_btn)
        layout.addLayout(top)

        self._hint = QLabel(
            "Поддерживаются: vless://, vmess://, trojan://, ss://, JSON-конфиг Xray/Happ, "
            "ссылки подписки happ://add/... или https://..., а также прямые прокси (socks5://, http://, ip:port)."
        )
        self._hint.setWordWrap(True)
        self._hint.setFont(get_soft_font(8, bold=False))
        layout.addWidget(self._hint)

        self.input_edit = QPlainTextEdit()
        self.input_edit.setPlaceholderText(
            "Вставьте сюда ключ из Happ (vless://...), JSON-конфиг или ссылку подписки..."
        )
        self.input_edit.setFont(get_soft_font(9, bold=False))
        layout.addWidget(self.input_edit, 1)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._status.setFont(get_soft_font(9, bold=True))
        layout.addWidget(self._status)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._cancel_btn = ElasticButton("Отмена", radius=14, height=44)
        self._cancel_btn.clicked.connect(self.reject)

        self._import_btn = ElasticButton("Импортировать", solid_accent=True, radius=14, height=44)
        self._import_btn.clicked.connect(self._start_import)

        btn_row.addWidget(self._cancel_btn)
        btn_row.addWidget(self._import_btn, 1)
        layout.addLayout(btn_row)

        self._apply_theme()
        THEME.themeChanged.connect(self._apply_theme)

    def _apply_theme(self) -> None:
        for lbl, key in (
            (self._title, "text_primary"),
            (self._hint, "text_secondary"),
            (self._status, "accent"),
        ):
            pal = lbl.palette()
            pal.setColor(QPalette.ColorRole.WindowText, THEME.color(key))
            lbl.setPalette(pal)

        bg = THEME.color("input_bg").name(QColor.NameFormat.HexArgb)
        fg = THEME.color("text_primary").name()
        brd = THEME.color("btn_border").name(QColor.NameFormat.HexArgb)
        acc = THEME.color("accent").name()
        self.input_edit.setStyleSheet(
            f"""
            QPlainTextEdit {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {brd};
                border-radius: 14px;
                padding: 10px 12px;
            }}
            QPlainTextEdit:focus {{
                border: 1px solid {acc};
            }}
            """
        )
        self.update()

    def _paste_clipboard(self) -> None:
        clip = QApplication.clipboard()
        if clip:
            txt = clip.text()
            if txt:
                self.input_edit.setPlainText(txt)
                self._status.setText("Текст вставлен из буфера обмена.")

    def _start_import(self) -> None:
        raw = self.input_edit.toPlainText().strip()
        if not raw:
            self._status.setText("Вставьте конфиг или ссылку перед импортом.")
            return
        self._import_btn.setBusy(True)
        self._import_btn.setText("Разбор и проверка...")
        self._status.setText("Обработка данных Happ / проверка узлов...")

        self._worker = HappImportWorker(raw, self)
        self._worker.importDone.connect(self._on_import_done)
        self._worker.start()

    def _on_import_done(self, vpns: list, proxies: list, msg: str) -> None:
        self._import_btn.setBusy(False)
        self._import_btn.setText("Импортировать")
        if not vpns and not proxies:
            self._status.setText(msg)
            return
        self.imported_vpns = vpns
        self.imported_proxies = proxies
        self.import_summary = msg
        self.accept()

    def closeEvent(self, event) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.requestInterruption()
            self._worker.wait(800)
        super().closeEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 24.0, 24.0)
        painter.fillPath(path, THEME.color("toast_bg"))
        draw_water_caustics(painter, rect, time.perf_counter(), THEME.water_strength, 24.0)
        painter.setPen(QPen(THEME.color("toast_border"), 1.25))
        painter.drawPath(path)
        painter.end()


class GitHubSourcesDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(560, 440)

        proxy_urls, vpn_urls = PATHS.load_github_sources()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        self._title = QLabel("Источники GitHub")
        self._title.setFont(get_soft_font(14, bold=True))
        top_row.addWidget(self._title)
        top_row.addStretch()

        open_dir_btn = ElasticButton("Открыть папку", radius=13, height=36)
        open_dir_btn.setFixedWidth(134)
        open_dir_btn.clicked.connect(lambda: open_path_in_os(PATHS.install_dir))
        top_row.addWidget(open_dir_btn)
        layout.addLayout(top_row)

        self._path_lbl = QLabel(f"Путь: {PATHS.install_dir}")
        self._path_lbl.setFont(get_soft_font(8, bold=False))
        layout.addWidget(self._path_lbl)

        self._proxy_lbl = QLabel("GitHub raw URL для Proxy (по одной ссылке на строку):")
        self._proxy_lbl.setFont(get_soft_font(9, bold=True))
        layout.addWidget(self._proxy_lbl)

        self.proxy_edit = QPlainTextEdit()
        self.proxy_edit.setPlainText("\n".join(proxy_urls))
        self.proxy_edit.setFont(get_soft_font(9, bold=False))
        self.proxy_edit.setFixedHeight(96)
        layout.addWidget(self.proxy_edit)

        self._vpn_lbl = QLabel("GitHub raw URL для VPN (vless/vmess/trojan/ss или подписка):")
        self._vpn_lbl.setFont(get_soft_font(9, bold=True))
        layout.addWidget(self._vpn_lbl)

        self.vpn_edit = QPlainTextEdit()
        self.vpn_edit.setPlainText("\n".join(vpn_urls))
        self.vpn_edit.setFont(get_soft_font(9, bold=False))
        self.vpn_edit.setFixedHeight(96)
        layout.addWidget(self.vpn_edit)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        reset_btn = ElasticButton("Сбросить", radius=14, height=44)
        reset_btn.clicked.connect(self._reset_defaults)

        cancel_btn = ElasticButton("Отмена", radius=14, height=44)
        cancel_btn.clicked.connect(self.reject)

        save_btn = ElasticButton("Сохранить и проверить", solid_accent=True, radius=14, height=44)
        save_btn.clicked.connect(self._save_and_accept)

        btn_row.addWidget(reset_btn)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn, 1)
        layout.addLayout(btn_row)

        self._apply_theme()
        THEME.themeChanged.connect(self._apply_theme)

    def _apply_theme(self) -> None:
        for lbl, key in (
            (self._title, "text_primary"),
            (self._path_lbl, "text_secondary"),
            (self._proxy_lbl, "text_primary"),
            (self._vpn_lbl, "text_primary"),
        ):
            pal = lbl.palette()
            pal.setColor(QPalette.ColorRole.WindowText, THEME.color(key))
            lbl.setPalette(pal)

        bg = THEME.color("input_bg").name(QColor.NameFormat.HexArgb)
        fg = THEME.color("text_primary").name()
        brd = THEME.color("btn_border").name(QColor.NameFormat.HexArgb)
        acc = THEME.color("accent").name()
        style = f"""
            QPlainTextEdit {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {brd};
                border-radius: 13px;
                padding: 8px 10px;
            }}
            QPlainTextEdit:focus {{
                border: 1px solid {acc};
            }}
        """
        self.proxy_edit.setStyleSheet(style)
        self.vpn_edit.setStyleSheet(style)
        self.update()

    def _reset_defaults(self) -> None:
        self.proxy_edit.setPlainText("\n".join(DEFAULT_GITHUB_PROXY_URLS))
        self.vpn_edit.setPlainText("\n".join(DEFAULT_GITHUB_VPN_URLS))

    def _save_and_accept(self) -> None:
        p_urls = [
            ln.strip()
            for ln in self.proxy_edit.toPlainText().splitlines()
            if ln.strip().startswith(("http://", "https://"))
        ]
        v_urls = [
            ln.strip()
            for ln in self.vpn_edit.toPlainText().splitlines()
            if ln.strip().startswith(("http://", "https://"))
        ]
        PATHS.save_github_sources(
            p_urls or list(DEFAULT_GITHUB_PROXY_URLS),
            v_urls or list(DEFAULT_GITHUB_VPN_URLS),
        )
        self.accept()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 24.0, 24.0)
        painter.fillPath(path, THEME.color("toast_bg"))
        draw_water_caustics(painter, rect, time.perf_counter(), THEME.water_strength, 24.0)
        painter.setPen(QPen(THEME.color("toast_border"), 1.25))
        painter.drawPath(path)
        painter.end()


class UninstallDialog(QDialog):
    reinstallRequested = Signal()
    exitRequested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(440, 265)

        self._step_val = 0.0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        self._title = QLabel("Удалить приложение?")
        self._title.setFont(get_soft_font(14, bold=True))
        layout.addWidget(self._title)

        self._desc = QLabel(
            f"Будут удалены папки Proxy, VPN, Xray-core и списки по пути:\n{PATHS.install_dir}\n"
            "При следующем запуске откроется установщик с выбором пути."
        )
        self._desc.setWordWrap(True)
        self._desc.setFont(get_soft_font(9, bold=False))
        layout.addWidget(self._desc)

        self._progress = DotProgressBar()
        self._progress.hide()
        layout.addWidget(self._progress)

        self._status = QLabel("")
        self._status.setFont(get_soft_font(9, bold=True))
        self._status.hide()
        layout.addWidget(self._status)

        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._cancel_btn = ElasticButton("Отмена", radius=14, height=46)
        self._cancel_btn.clicked.connect(self.reject)

        self._confirm_btn = ElasticButton("Удалить", danger_style=True, radius=14, height=46)
        self._confirm_btn.clicked.connect(self._start_uninstall)

        self._close_btn = ElasticButton("Выйти", radius=14, height=46)
        self._close_btn.clicked.connect(self._on_exit)
        self._close_btn.hide()

        self._retest_btn = ElasticButton("Тест установки", solid_accent=True, radius=14, height=46)
        self._retest_btn.clicked.connect(self._on_retest)
        self._retest_btn.hide()

        btn_row.addWidget(self._cancel_btn)
        btn_row.addWidget(self._confirm_btn)
        btn_row.addWidget(self._close_btn)
        btn_row.addWidget(self._retest_btn)
        layout.addLayout(btn_row)

        self._timer = QTimer(self)
        self._timer.setInterval(35)
        self._timer.timeout.connect(self._tick_uninstall)

        self._apply_theme()
        THEME.themeChanged.connect(self._apply_theme)

    def _apply_theme(self) -> None:
        for lbl, key in (
            (self._title, "text_primary"),
            (self._desc, "text_secondary"),
            (self._status, "text_primary"),
        ):
            pal = lbl.palette()
            pal.setColor(QPalette.ColorRole.WindowText, THEME.color(key))
            lbl.setPalette(pal)
        self.update()

    def _start_uninstall(self) -> None:
        XRAY_MANAGER.stop()
        WIN_PROXY.force_reset()

        self._cancel_btn.hide()
        self._confirm_btn.hide()
        self._progress.show()
        self._status.show()
        self._title.setText("Удаление модулей...")
        self._status.setText("Остановка Xray-core и сброс системного прокси...")
        self._step_val = 0.0
        self._timer.start()

    def _tick_uninstall(self) -> None:
        self._step_val += 0.045
        self._progress.setProgress(self._step_val)

        if self._step_val < 0.35:
            self._status.setText("Удаление папок Proxy и VPN...")
        elif self._step_val < 0.72:
            self._status.setText("Очистка списков приложений и GitHub...")
        elif self._step_val < 1.0:
            self._status.setText("Сброс пути установки...")
        else:
            self._timer.stop()
            self._progress.setProgress(1.0)
            self._perform_real_cleanup()

    def _perform_real_cleanup(self) -> None:
        PATHS.safe_uninstall()
        self._title.setText("Приложение удалено")
        self._desc.setText("Все файлы и папки Proxy/VPN очищены. Можно выйти или сразу протестировать установку.")
        self._status.setText("Готово • 100%")
        self._close_btn.show()
        self._retest_btn.show()

        notify_screen(
            "ПРИЛОЖЕНИЕ УДАЛЕНО",
            "Данные очищены — следующий запуск откроет установщик",
            "#FF453A",
            4200,
        )

    def _on_retest(self) -> None:
        self.accept()
        self.reinstallRequested.emit()

    def _on_exit(self) -> None:
        self.accept()
        self.exitRequested.emit()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 24.0, 24.0)
        painter.fillPath(path, THEME.color("toast_bg"))
        draw_water_caustics(painter, rect, time.perf_counter(), THEME.water_strength, 24.0)
        painter.setPen(QPen(THEME.color("toast_border"), 1.25))
        painter.drawPath(path)
        painter.end()


# =====================================================================
# БАЗОВОЕ ОКНО С ПОДВИЖНЫМИ ТОЧКАМИ И ПУЛЬСАЦИЕЙ КВАДРАТОВ (0.5 СЕК)
# =====================================================================


class DotBackgroundWindow(QWidget):
    def __init__(self, corner_radius: int = 28):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowIcon(load_app_icon())
        self.setMinimumSize(0, 0)

        self._corner_radius = corner_radius
        self._start_time = time.perf_counter()
        self._scan_progress = -1.0
        self._dot_spacing = 26

        self._bg_timer = QTimer(self)
        self._bg_timer.setInterval(16)
        self._bg_timer.timeout.connect(self._tick_background)
        self._bg_timer.start()

        THEME.themeChanged.connect(self.update)

    def _tick_background(self) -> None:
        if 0.0 <= self._scan_progress <= 1.0:
            self._scan_progress += 0.028
            if self._scan_progress > 1.0:
                self._scan_progress = -1.0
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(0.6, 0.6, self.width() - 1.2, self.height() - 1.2)
        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, self._corner_radius, self._corner_radius)
        painter.setClipPath(clip_path)

        painter.fillRect(self.rect(), THEME.color("window_bg"))

        elapsed = time.perf_counter() - self._start_time
        ws = THEME.water_strength
        draw_water_caustics(painter, rect, elapsed, ws, self._corner_radius)

        local_cursor = self.mapFromGlobal(QCursor.pos())
        mx = float(local_cursor.x())
        my = float(local_cursor.y())
        cursor_inside = self.rect().contains(local_cursor)

        pulse_05s = 0.5 + 0.5 * math.sin(elapsed * 4.0 * math.pi)

        if cursor_inside and ws > 0.05:
            ripple_r = 38.0 + pulse_05s * 42.0
            ripple_grad = QRadialGradient(mx, my, ripple_r * 1.4)
            ripple_grad.setColorAt(0.0, QColor(140, 240, 255, int(44 * ws)))
            ripple_grad.setColorAt(0.65, QColor(72, 200, 255, int(18 * ws)))
            ripple_grad.setColorAt(1.0, QColor(72, 200, 255, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ripple_grad)
            painter.drawEllipse(QPointF(mx, my), ripple_r * 1.4, ripple_r * 1.4)

        if THEME.dots_enabled:
            spacing = self._dot_spacing
            c_radius = THEME.cursor_radius
            radius_sq = c_radius * c_radius

            cols = self.width() // spacing + 2
            rows = self.height() // spacing + 2

            dot_idle = THEME.color("dot_idle")
            dot_active = THEME.color("dot_active")
            dot_center = THEME.color("dot_center")

            painter.setPen(Qt.PenStyle.NoPen)

            for r in range(rows):
                base_y = r * spacing + 12.0
                for c in range(cols):
                    base_x = c * spacing + 12.0

                    drift_x = math.sin(elapsed * 1.15 + r * 0.45 + c * 0.25) * 3.2
                    drift_y = math.cos(elapsed * 0.95 + c * 0.42 + r * 0.20) * 3.2

                    px = base_x + drift_x
                    py = base_y + drift_y

                    influence = 0.0
                    if cursor_inside:
                        dx = px - mx
                        dy = py - my
                        dist_sq = dx * dx + dy * dy
                        if dist_sq < radius_sq:
                            dist = math.sqrt(dist_sq)
                            influence = 1.0 - (dist / c_radius)
                            influence = influence * influence

                    if influence > 0.02:
                        base_size = 3.2 + influence * (4.4 + pulse_05s * 4.2)
                        morph = min(1.0, influence * 1.48)
                        corner_r = (base_size / 2.0) * (1.0 - morph) + 1.2 * morph

                        base_col = dot_center if influence > 0.62 else dot_active
                        alpha = int(min(255, dot_idle.alpha() + influence * (140 + pulse_05s * 72)))
                        painter.setBrush(QColor(base_col.red(), base_col.green(), base_col.blue(), alpha))
                        painter.drawRoundedRect(
                            QRectF(px - base_size / 2.0, py - base_size / 2.0, base_size, base_size),
                            corner_r,
                            corner_r,
                        )
                    else:
                        painter.setBrush(dot_idle)
                        painter.drawEllipse(QPointF(px, py), 1.4, 1.4)

        if 0.0 <= self._scan_progress <= 1.0:
            scan_y = self._scan_progress * self.height()
            acc = THEME.color("accent")
            grad = QLinearGradient(0, scan_y - 55, 0, scan_y + 12)
            grad.setColorAt(0.0, QColor(acc.red(), acc.green(), acc.blue(), 0))
            grad.setColorAt(0.85, QColor(acc.red(), acc.green(), acc.blue(), 65))
            grad.setColorAt(1.0, QColor(255, 255, 255, 145))
            painter.fillRect(QRectF(0, scan_y - 55, self.width(), 67), grad)

        painter.setClipping(False)
        painter.setPen(QPen(THEME.color("window_border"), 1.25))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, self._corner_radius, self._corner_radius)
        painter.end()


# =====================================================================
# ОКНО УСТАНОВЩИКА (ИСПРАВЛЕННАЯ АНИМАЦИЯ БЕЗ ОШИБОК setGeometry)
# =====================================================================


class InstallerWindow(DotBackgroundWindow):
    launchRequested = Signal()

    def __init__(self):
        super().__init__(corner_radius=28)
        self.setWindowTitle("Установка • Proxy - VPN instrument")
        self._drag_offset: QPoint | None = None
        self._progress_val = 0.0
        self._downloaded_mb = 0.0
        self._total_mb = 42.6
        self._installing = False

        self._target_w = 610
        self._target_h = 500

        self._packages = [
            (0.20, "Подготовка ядра маршрутизации и модуля Happ / Xray..."),
            (0.42, "Инициализация интерфейса Nothing OS и авто-починки сети..."),
            (0.62, "Создание папок Proxy, VPN и VPN/bin в выбранном каталоге..."),
            (0.80, "Генерация текстовых списков apps_list.txt и github_sources.txt..."),
            (0.95, "Запись стартовых списков Proxy и VPN..."),
            (1.00, "Проверка целостности файлов..."),
        ]

        self._build_ui()
        self._apply_theme_labels()
        THEME.themeChanged.connect(self._apply_theme_labels)

        self._dl_timer = QTimer(self)
        self._dl_timer.setInterval(42)
        self._dl_timer.timeout.connect(self._tick_download)

        self._animate_open()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        outer.setContentsMargins(20, 14, 20, 20)
        outer.setSpacing(0)

        self._ui_container = QWidget(self)
        self._ui_container.setAutoFillBackground(False)
        root = QVBoxLayout(self._ui_container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        top_grid = QGridLayout()
        top_grid.setContentsMargins(4, 0, 4, 0)

        dots_wrap = QWidget()
        dots_wrap.setAutoFillBackground(False)
        dots_row = QHBoxLayout(dots_wrap)
        dots_row.setContentsMargins(0, 0, 0, 0)
        dots_row.setSpacing(8)
        b_close = MacDotButton("#FF5F56", "×")
        b_min = MacDotButton("#FFBD2E", "–")
        b_close.clicked.connect(self.close)
        b_min.clicked.connect(self.showMinimized)
        dots_row.addWidget(b_close)
        dots_row.addWidget(b_min)
        top_grid.addWidget(dots_wrap, 0, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._header_title = QLabel("Proxy - VPN instrument")
        self._header_title.setFont(get_soft_font(12, bold=True))
        top_grid.addWidget(self._header_title, 0, 0, 1, 3, Qt.AlignmentFlag.AlignCenter)

        ver_badge = PillBadge(APP_VERSION)
        top_grid.addWidget(ver_badge, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(top_grid)

        card = GlassCard(radius=22)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 20, 22, 20)
        card_layout.setSpacing(11)

        top_info = QHBoxLayout()
        self._stage_title = QLabel("Выбор пути установки")
        self._stage_title.setFont(get_soft_font(15, bold=True))
        top_info.addWidget(self._stage_title)
        top_info.addStretch()

        self._percent_lbl = QLabel("")
        self._percent_lbl.setFont(get_soft_font(14, bold=True))
        top_info.addWidget(self._percent_lbl)
        card_layout.addLayout(top_info)

        self._detail_lbl = QLabel("Укажите папку, где приложение создаст списки, модули Happ/Xray и каталоги Proxy / VPN.")
        self._detail_lbl.setWordWrap(True)
        self._detail_lbl.setFont(get_soft_font(9, bold=False))
        card_layout.addWidget(self._detail_lbl)

        path_row = QHBoxLayout()
        path_row.setSpacing(8)

        self._path_input = QLineEdit(str(PATHS.install_dir))
        self._path_input.setFont(get_soft_font(9, bold=False))
        self._path_input.setFixedHeight(44)
        path_row.addWidget(self._path_input, 1)

        self._browse_btn = ElasticButton("Обзор...", radius=14, height=46)
        self._browse_btn.setFixedWidth(110)
        self._browse_btn.clicked.connect(self._choose_folder)
        path_row.addWidget(self._browse_btn)
        card_layout.addLayout(path_row)

        self._tree_box = GlassCard(radius=16)
        tree_layout = QVBoxLayout(self._tree_box)
        tree_layout.setContentsMargins(14, 11, 14, 11)
        tree_layout.setSpacing(3)

        self._tree_title = QLabel("БУДЕТ СОЗДАНО В ПАПКЕ:")
        self._tree_title.setFont(get_soft_font(8, bold=True))
        tree_layout.addWidget(self._tree_title)

        self._tree_body = QLabel(
            "• apps_list.txt  — список соцсетей и приложений\n"
            "• github_sources.txt  — ссылки GitHub для обновления\n"
            "• Proxy/  → proxy_list.txt, custom_proxies.txt\n"
            "• VPN/    → vpn_list.txt, custom_vpns.json, bin/ (Xray-core)"
        )
        self._tree_body.setFont(get_soft_font(9, bold=False))
        tree_layout.addWidget(self._tree_body)
        card_layout.addWidget(self._tree_box)

        self._progress_bar = DotProgressBar()
        self._progress_bar.hide()
        card_layout.addWidget(self._progress_bar)

        self._stats_lbl = QLabel("")
        self._stats_lbl.setFont(get_soft_font(8, bold=False))
        self._stats_lbl.hide()
        card_layout.addWidget(self._stats_lbl)

        card_layout.addStretch()

        theme_row = QHBoxLayout()
        self._theme_hint = QLabel("Тема оформления:")
        self._theme_hint.setFont(get_soft_font(9, bold=False))
        theme_row.addWidget(self._theme_hint)
        theme_row.addStretch()

        self._theme_bar = ElasticSegmentBar(
            [("dark", "Тёмная"), ("light", "Белая"), ("glass", "Стекло")],
            initial_key=THEME.theme_name,
            width=226,
            height=34,
            font_size=8,
        )
        self._theme_bar.selectionChanged.connect(self._on_theme_picked)
        theme_row.addWidget(self._theme_bar)
        card_layout.addLayout(theme_row)

        self._install_btn = ElasticButton("Скачать и установить", solid_accent=True, radius=16, height=50)
        self._install_btn.clicked.connect(self._start_installation)
        card_layout.addWidget(self._install_btn)

        self._launch_btn = ElasticButton("Запустить приложение", solid_accent=True, radius=16, height=50)
        self._launch_btn.clicked.connect(self._on_launch_clicked)
        self._launch_btn.hide()
        card_layout.addWidget(self._launch_btn)

        root.addWidget(card, 1)
        outer.addWidget(self._ui_container, 1)

    def _on_theme_picked(self, _idx: int, key: str) -> None:
        THEME.set_theme(key, animated=True)

    def _apply_theme_labels(self) -> None:
        mapping = [
            (self._header_title, "text_primary"),
            (self._stage_title, "text_primary"),
            (self._percent_lbl, "accent"),
            (self._detail_lbl, "text_secondary"),
            (self._tree_title, "accent"),
            (self._tree_body, "text_secondary"),
            (self._stats_lbl, "text_secondary"),
            (self._theme_hint, "text_secondary"),
        ]
        for lbl, key in mapping:
            pal = lbl.palette()
            pal.setColor(QPalette.ColorRole.WindowText, THEME.color(key))
            lbl.setPalette(pal)

        bg = THEME.color("input_bg").name(QColor.NameFormat.HexArgb)
        fg = THEME.color("text_primary").name()
        brd = THEME.color("btn_border").name(QColor.NameFormat.HexArgb)
        acc = THEME.color("accent").name()
        self._path_input.setStyleSheet(
            f"""
            QLineEdit {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {brd};
                border-radius: 14px;
                padding: 8px 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {acc};
            }}
            """
        )

    def _choose_folder(self) -> None:
        if self._installing:
            return
        start_dir = (
            str(Path(self._path_input.text().strip()).parent)
            if self._path_input.text().strip()
            else str(SCRIPT_DIR)
        )
        chosen = QFileDialog.getExistingDirectory(self, "Выберите папку для установки", start_dir)
        if chosen:
            p = Path(chosen)
            if p.name.lower() != "proxyvpn_instrument":
                p = p / "ProxyVPN_Instrument"
            self._path_input.setText(str(p))

    def _animate_open(self) -> None:
        self._ui_container.hide()

        screen = QApplication.primaryScreen().availableGeometry()
        cx, cy = screen.center().x(), screen.center().y()
        start_rect = QRect(cx - 140, cy - 110, 280, 220)
        end_rect = QRect(cx - self._target_w // 2, cy - self._target_h // 2, self._target_w, self._target_h)

        self.setGeometry(start_rect)
        self.setWindowOpacity(0.0)

        self._open_group = QParallelAnimationGroup(self)
        g_anim = QPropertyAnimation(self, b"geometry")
        g_anim.setDuration(460)
        g_anim.setStartValue(start_rect)
        g_anim.setEndValue(end_rect)
        g_anim.setEasingCurve(QEasingCurve.Type.OutExpo)

        o_anim = QPropertyAnimation(self, b"windowOpacity")
        o_anim.setDuration(320)
        o_anim.setStartValue(0.0)
        o_anim.setEndValue(1.0)
        o_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._open_group.addAnimation(g_anim)
        self._open_group.addAnimation(o_anim)
        self._open_group.finished.connect(self._reveal_installer_ui)
        QTimer.singleShot(30, self._open_group.start)

    def _reveal_installer_ui(self) -> None:
        self._scan_progress = 0.0
        eff = QGraphicsOpacityEffect(self._ui_container)
        eff.setOpacity(0.0)
        self._ui_container.setGraphicsEffect(eff)
        self._ui_container.show()

        self._ui_fade = QPropertyAnimation(eff, b"opacity", self)
        self._ui_fade.setDuration(260)
        self._ui_fade.setStartValue(0.0)
        self._ui_fade.setEndValue(1.0)
        self._ui_fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ui_fade.finished.connect(lambda: self._ui_container.setGraphicsEffect(None))
        self._ui_fade.start()

    def _start_installation(self) -> None:
        raw_path = self._path_input.text().strip()
        chosen_path = Path(raw_path) if raw_path else DEFAULT_INSTALL_DIR
        PATHS.set_install_dir(chosen_path)

        self._installing = True
        self._path_input.setReadOnly(True)
        self._browse_btn.setBusy(True)
        self._install_btn.hide()
        self._progress_bar.show()
        self._stats_lbl.show()
        self._percent_lbl.setText("0%")
        self._stage_title.setText("Скачивание приложения...")
        self._scan_progress = 0.0
        self._dl_timer.start()

    def _tick_download(self) -> None:
        increment = random.uniform(0.012, 0.025)
        self._progress_val = min(1.0, self._progress_val + increment)
        self._progress_bar.setProgress(self._progress_val)

        pct = int(self._progress_val * 100)
        self._percent_lbl.setText(f"{pct}%")

        for threshold, text in self._packages:
            if self._progress_val <= threshold:
                self._detail_lbl.setText(text)
                break

        if self._progress_val < 0.62:
            self._stage_title.setText("Скачивание приложения...")
            self._downloaded_mb = min(self._total_mb, (self._progress_val / 0.62) * self._total_mb)
            speed = random.uniform(12.5, 26.4)
            self._stats_lbl.setText(f"{self._downloaded_mb:.1f} / {self._total_mb:.1f} МБ • {speed:.1f} МБ/с")
        elif self._progress_val < 1.0:
            self._stage_title.setText("Установка папок и списков...")
            self._stats_lbl.setText(f"Каталог: {PATHS.install_dir}")
        else:
            self._dl_timer.stop()
            self._finish_install()

    def _finish_install(self) -> None:
        PATHS.ensure_structure(config_data=THEME.export_config())

        self._stage_title.setText("Установка завершена")
        self._detail_lbl.setText("Созданы папки Proxy и VPN, а также текстовые списки приложений и GitHub.")
        self._stats_lbl.setText(f"Установлено в: {PATHS.install_dir}")
        self._launch_btn.show()

        notify_screen(
            "УСТАНОВКА ЗАВЕРШЕНА",
            "Папки Proxy и VPN созданы — можно запускать",
            "#30D158",
            4200,
        )

    def _on_launch_clicked(self) -> None:
        self._bg_timer.stop()
        self.hide()
        self.launchRequested.emit()
        self.deleteLater()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 56:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def closeEvent(self, event) -> None:
        self._dl_timer.stop()
        self._bg_timer.stop()
        super().closeEvent(event)


# =====================================================================
# ГЛАВНОЕ ОКНО (3 СТРАНИЦЫ + AUTO-HEAL VPN/СЕТИ + ПРОВЕРКА IP)
# =====================================================================


class ProxyVpnInstrument(DotBackgroundWindow):
    reinstallRequested = Signal()

    def __init__(self, repaired_on_boot: bool = False):
        super().__init__(corner_radius=28)
        self.setWindowTitle("Proxy - VPN instrument")

        PATHS.ensure_structure(config_data=THEME.export_config())

        self._repaired_on_boot = repaired_on_boot
        self._target_w = 1190
        self._target_h = 770
        self._is_maximized = False
        self._normal_geom: QRect | None = None
        self._drag_offset: QPoint | None = None

        self._selected_proxy_idx: int | None = 0
        self._proxy_connected = False
        self._selected_vpn_idx: int | None = 0
        self._vpn_connected = False
        self._pending_vpn_connect = False

        # Состояние авто-починки (Auto-Heal)
        self._is_healing = False
        self._heal_retry_same = 0
        self._heal_tried_vpn_indices: set[int] = set()
        self._heal_tried_proxy_indices: set[int] = set()
        self._last_good_ip = ""

        self._sync_worker: GitHubSyncWorker | None = None
        self._xray_dl_worker: XrayDownloadWorker | None = None
        self._health_worker: TunnelHealthWorker | None = None

        self._social_buttons: list[tuple[str, str, ElasticButton]] = []
        self._proxy_buttons: list[ElasticButton] = []
        self._vpn_buttons: list[ElasticButton] = []
        self._themed_labels: list[tuple[QLabel, str]] = []
        self._themed_lines: list[QFrame] = []

        self._proxies: list[tuple[str, str, str]] = load_local_proxies()
        self._vpn_nodes: list[tuple[str, str, str, str]] = load_local_vpns()

        self._build_ui()
        self._apply_theme_widgets()
        THEME.themeChanged.connect(self._apply_theme_widgets)

        # Быстрый Watchdog процесса Xray и локального порта (каждые 2.5 сек)
        self._vpn_watchdog = QTimer(self)
        self._vpn_watchdog.setInterval(2500)
        self._vpn_watchdog.timeout.connect(self._watch_xray_process)
        self._vpn_watchdog.start()

        # Глубокая проверка реального выхода в сеть через туннель (каждые 22 сек)
        self._deep_health_timer = QTimer(self)
        self._deep_health_timer.setInterval(22000)
        self._deep_health_timer.timeout.connect(self._periodic_deep_check)
        self._deep_health_timer.start()

        self._prepare_and_run_startup()

    def _reg_label(self, lbl: QLabel, color_key: str) -> QLabel:
        self._themed_labels.append((lbl, color_key))
        return lbl

    def _build_ui(self) -> None:
        self._root_layout = QVBoxLayout(self)
        self._root_layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self._root_layout.setContentsMargins(18, 14, 18, 18)
        self._root_layout.setSpacing(10)

        self._ui_container = QWidget(self)
        self._ui_container.setAutoFillBackground(False)
        ui_layout = QVBoxLayout(self._ui_container)
        ui_layout.setContentsMargins(0, 0, 0, 0)
        ui_layout.setSpacing(10)

        # --- ШАПКА macOS ---
        self._header_widget = QWidget()
        self._header_widget.setFixedHeight(42)
        self._header_widget.setAutoFillBackground(False)
        header_grid = QGridLayout(self._header_widget)
        header_grid.setContentsMargins(6, 0, 6, 0)

        left_ctrl = QWidget()
        left_ctrl.setAutoFillBackground(False)
        left_row = QHBoxLayout(left_ctrl)
        left_row.setContentsMargins(0, 0, 0, 0)
        left_row.setSpacing(8)

        self._btn_close = MacDotButton("#FF5F56", "×")
        self._btn_min = MacDotButton("#FFBD2E", "–")
        self._btn_max = MacDotButton("#27C93F", "+")
        self._btn_close.clicked.connect(self.close)
        self._btn_min.clicked.connect(self.showMinimized)
        self._btn_max.clicked.connect(self._toggle_maximize)

        left_row.addWidget(self._btn_close)
        left_row.addWidget(self._btn_min)
        left_row.addWidget(self._btn_max)

        v_divider = QFrame()
        v_divider.setFixedSize(2, 20)
        self._themed_lines.append(v_divider)
        left_row.addSpacing(4)
        left_row.addWidget(v_divider)

        header_grid.addWidget(left_ctrl, 0, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        title_label = self._reg_label(QLabel("Proxy - VPN instrument"), "text_primary")
        title_label.setFont(get_soft_font(13, bold=True))
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_grid.addWidget(title_label, 0, 0, 1, 3, Qt.AlignmentFlag.AlignCenter)

        self._ver_badge = PillBadge(APP_VERSION)
        header_grid.addWidget(self._ver_badge, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        ui_layout.addWidget(self._header_widget)

        self._header_line = QFrame()
        self._header_line.setFixedHeight(1)
        self._themed_lines.append(self._header_line)
        ui_layout.addWidget(self._header_line)

        # --- ПАНЕЛЬ ПЕРЕКЛЮЧЕНИЯ СТРАНИЦ ---
        self._nav_container = QWidget()
        self._nav_container.setFixedHeight(44)
        self._nav_container.setAutoFillBackground(False)
        nav_row = QHBoxLayout(self._nav_container)
        nav_row.setContentsMargins(0, 2, 0, 2)

        nav_row.addStretch()
        self._page_switcher = ElasticSegmentBar(
            [
                ("home", "Главная"),
                ("settings", "Настройки"),
                ("info", "Информация"),
            ],
            initial_key="home",
            width=396,
            height=38,
            font_size=9,
        )
        self._page_switcher.selectionChanged.connect(self._switch_page)
        nav_row.addWidget(self._page_switcher)
        nav_row.addStretch()
        ui_layout.addWidget(self._nav_container)

        # --- СТЕК СТРАНИЦ ---
        self._pages_stack = QStackedWidget()
        self._pages_stack.setAutoFillBackground(False)

        self._home_page = self._build_home_page()
        self._settings_page = self._build_settings_page()
        self._info_page = self._build_info_page()

        self._pages_stack.addWidget(self._home_page)
        self._pages_stack.addWidget(self._settings_page)
        self._pages_stack.addWidget(self._info_page)

        ui_layout.addWidget(self._pages_stack, 1)
        self._root_layout.addWidget(self._ui_container)

    # -----------------------------------------------------------------
    # СТРАНИЦА 1: ГЛАВНАЯ
    # -----------------------------------------------------------------
    def _build_home_page(self) -> QWidget:
        page = QWidget()
        page.setAutoFillBackground(False)
        body_layout = QHBoxLayout(page)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(16)

        # Левая панель: Соцсети и приложения
        self._left_panel = GlassCard(radius=24)
        self._left_panel.setFixedWidth(286)
        left_layout = QVBoxLayout(self._left_panel)
        left_layout.setContentsMargins(14, 16, 14, 14)
        left_layout.setSpacing(8)

        left_header = QHBoxLayout()
        left_header.setContentsMargins(4, 0, 4, 0)
        left_title = self._reg_label(QLabel("ПРИЛОЖЕНИЯ"), "text_secondary")
        left_title.setFont(get_soft_font(10, bold=True))
        left_header.addWidget(left_title)
        left_header.addStretch()

        self._apps_count_lbl = self._reg_label(QLabel("10/10"), "accent")
        self._apps_count_lbl.setFont(get_soft_font(9, bold=True))
        left_header.addWidget(self._apps_count_lbl)
        left_layout.addLayout(left_header)

        self._all_social_btn = ElasticButton(
            text="Все соц. сети",
            badge_text="ALL",
            radius=15,
            checkable=True,
            height=48,
        )
        self._all_social_btn.setChecked(True)
        self._all_social_btn.clicked.connect(self._toggle_all_socials)
        left_layout.addWidget(self._all_social_btn)

        scroll_apps = SmoothScrollArea()
        apps_inner = TransparentContainer()
        apps_vbox = QVBoxLayout(apps_inner)
        apps_vbox.setContentsMargins(0, 2, 4, 2)
        apps_vbox.setSpacing(4)

        saved_states = PATHS.load_apps_state()
        for name, code, color in DEFAULT_SOCIALS:
            btn = ElasticButton(
                text=name,
                badge_text=code,
                accent_color=color,
                radius=15,
                checkable=True,
                height=46,
            )
            btn.setChecked(saved_states.get(name, True))
            btn.clicked.connect(self._update_social_counter)
            self._social_buttons.append((name, code, btn))
            apps_vbox.addWidget(btn)

        self._update_social_counter(save=False)

        apps_vbox.addStretch()
        scroll_apps.setWidget(apps_inner)
        left_layout.addWidget(scroll_apps, 1)
        body_layout.addWidget(self._left_panel)

        # Правая часть: Sync/Control Bar + 2 колонки (Proxy's и VPN)
        right_area = QVBoxLayout()
        right_area.setSpacing(12)

        self._sync_bar = GlassCard(radius=18)
        self._sync_bar.setFixedHeight(58)
        sync_layout = QHBoxLayout(self._sync_bar)
        sync_layout.setContentsMargins(14, 6, 10, 6)
        sync_layout.setSpacing(6)

        sync_info_col = QVBoxLayout()
        sync_info_col.setSpacing(1)
        self._sync_title_lbl = self._reg_label(QLabel("GitHub & Happ Engine"), "text_primary")
        self._sync_title_lbl.setFont(get_soft_font(10, bold=True))
        sync_info_col.addWidget(self._sync_title_lbl)

        self._sync_status_lbl = self._reg_label(
            QLabel("Auto-Heal активен • Готов к проверке"),
            "text_secondary",
        )
        self._sync_status_lbl.setFont(get_soft_font(8, bold=False))
        sync_info_col.addWidget(self._sync_status_lbl)
        sync_layout.addLayout(sync_info_col, 1)

        self._check_net_btn = ElasticButton("IP / Тест", radius=13, height=40)
        self._check_net_btn.setFixedWidth(96)
        self._check_net_btn.clicked.connect(self._manual_network_check)
        sync_layout.addWidget(self._check_net_btn)

        self._happ_bar_btn = ElasticButton("+ Happ", radius=13, height=40)
        self._happ_bar_btn.setFixedWidth(86)
        self._happ_bar_btn.clicked.connect(self._open_happ_import)
        sync_layout.addWidget(self._happ_bar_btn)

        self._sources_btn = ElasticButton("Источники", radius=13, height=40)
        self._sources_btn.setFixedWidth(100)
        self._sources_btn.clicked.connect(self._open_github_sources)
        sync_layout.addWidget(self._sources_btn)

        self._refresh_btn = ElasticButton(
            "↻ Обновить",
            solid_accent=True,
            radius=13,
            height=40,
        )
        self._refresh_btn.setFixedWidth(134)
        self._refresh_btn.clicked.connect(self._reload_from_github)
        sync_layout.addWidget(self._refresh_btn)

        right_area.addWidget(self._sync_bar)

        right_columns = QHBoxLayout()
        right_columns.setSpacing(16)

        # Колонка 1: Proxy's
        self._proxy_panel = GlassCard(radius=24)
        proxy_layout = QVBoxLayout(self._proxy_panel)
        proxy_layout.setContentsMargins(16, 16, 16, 16)
        proxy_layout.setSpacing(10)

        proxy_top = QHBoxLayout()
        proxy_top.setContentsMargins(4, 0, 2, 0)
        proxy_title = self._reg_label(QLabel("Proxy's"), "text_primary")
        proxy_title.setFont(get_soft_font(15, bold=True))
        proxy_top.addWidget(proxy_title)
        proxy_top.addStretch()

        add_proxy_btn = ElasticButton(text="+ Добавить", radius=13, height=38)
        add_proxy_btn.setFixedWidth(116)
        add_proxy_btn.clicked.connect(self._open_add_proxy)
        proxy_top.addWidget(add_proxy_btn)
        proxy_layout.addLayout(proxy_top)

        self._proxy_status_lbl = self._reg_label(QLabel("Системный прокси: Отключён"), "text_secondary")
        self._proxy_status_lbl.setContentsMargins(4, 0, 4, 0)
        self._proxy_status_lbl.setFont(get_soft_font(9, bold=False))
        proxy_layout.addWidget(self._proxy_status_lbl)

        self._proxy_scroll = SmoothScrollArea()
        self._proxy_list_widget = TransparentContainer()
        self._proxy_vbox = QVBoxLayout(self._proxy_list_widget)
        self._proxy_vbox.setContentsMargins(0, 2, 4, 2)
        self._proxy_vbox.setSpacing(6)
        self._proxy_scroll.setWidget(self._proxy_list_widget)
        proxy_layout.addWidget(self._proxy_scroll, 1)

        self._rebuild_proxy_list()

        self._proxy_connect_btn = ElasticButton(text="Запустить Proxy", radius=17, height=52)
        self._proxy_connect_btn.clicked.connect(self._toggle_proxy_connection)
        proxy_layout.addWidget(self._proxy_connect_btn)
        right_columns.addWidget(self._proxy_panel, 1)

        # Колонка 2: VPN / Happ
        self._vpn_panel = GlassCard(radius=24)
        vpn_layout = QVBoxLayout(self._vpn_panel)
        vpn_layout.setContentsMargins(16, 16, 16, 16)
        vpn_layout.setSpacing(10)

        vpn_top = QHBoxLayout()
        vpn_top.setContentsMargins(4, 0, 2, 0)
        vpn_title = self._reg_label(QLabel("VPN / Happ"), "text_primary")
        vpn_title.setFont(get_soft_font(15, bold=True))
        vpn_top.addWidget(vpn_title)
        vpn_top.addStretch()

        import_vpn_btn = ElasticButton(text="+ Импорт Happ", radius=13, height=38)
        import_vpn_btn.setFixedWidth(134)
        import_vpn_btn.clicked.connect(self._open_happ_import)
        vpn_top.addWidget(import_vpn_btn)
        vpn_layout.addLayout(vpn_top)

        self._vpn_status_lbl = self._reg_label(QLabel("Туннель Xray: Не активен"), "text_secondary")
        self._vpn_status_lbl.setContentsMargins(4, 0, 4, 0)
        self._vpn_status_lbl.setFont(get_soft_font(9, bold=False))
        vpn_layout.addWidget(self._vpn_status_lbl)

        self._vpn_scroll = SmoothScrollArea()
        self._vpn_list_widget = TransparentContainer()
        self._vpn_vbox = QVBoxLayout(self._vpn_list_widget)
        self._vpn_vbox.setContentsMargins(0, 2, 4, 2)
        self._vpn_vbox.setSpacing(6)
        self._vpn_scroll.setWidget(self._vpn_list_widget)
        vpn_layout.addWidget(self._vpn_scroll, 1)

        self._rebuild_vpn_list()

        self._vpn_connect_btn = ElasticButton(text="Подключить VPN", solid_accent=True, radius=17, height=52)
        self._vpn_connect_btn.clicked.connect(self._toggle_vpn_connection)
        vpn_layout.addWidget(self._vpn_connect_btn)
        right_columns.addWidget(self._vpn_panel, 1)

        right_area.addLayout(right_columns, 1)
        body_layout.addLayout(right_area, 1)
        return page

    # -----------------------------------------------------------------
    # СТРАНИЦА 2: НАСТРОЙКИ (СТИЛИ, XRAY, АВТО-ПОЧИНКА СЕТИ, ПАПКИ)
    # -----------------------------------------------------------------
    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        page.setAutoFillBackground(False)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = SmoothScrollArea()
        content = TransparentContainer()
        grid = QHBoxLayout(content)
        grid.setContentsMargins(2, 2, 6, 2)
        grid.setSpacing(16)

        # ЛЕВАЯ КОЛОНКА НАСТРОЕК: СТИЛИ И КАСТОМИЗАЦИЯ
        style_card = GlassCard(radius=24)
        s_lay = QVBoxLayout(style_card)
        s_lay.setContentsMargins(22, 20, 22, 20)
        s_lay.setSpacing(14)

        s_title = self._reg_label(QLabel("Стили и кастомизация"), "text_primary")
        s_title.setFont(get_soft_font(15, bold=True))
        s_lay.addWidget(s_title)

        s_sub = self._reg_label(
            QLabel("Настройте оформление Nothing OS, цвет акцента и поведение живого точечного фона."),
            "text_secondary",
        )
        s_sub.setWordWrap(True)
        s_sub.setFont(get_soft_font(9, bold=False))
        s_lay.addWidget(s_sub)

        t_lbl = self._reg_label(QLabel("ТЕМА ОФОРМЛЕНИЯ"), "text_secondary")
        t_lbl.setFont(get_soft_font(8, bold=True))
        s_lay.addWidget(t_lbl)

        self._settings_theme_bar = ElasticSegmentBar(
            [("dark", "Тёмная"), ("light", "Белая"), ("glass", "Стекло (Вода)")],
            initial_key=THEME.theme_name,
            width=440,
            height=42,
            font_size=9,
        )
        self._settings_theme_bar.selectionChanged.connect(self._on_settings_theme_changed)
        s_lay.addWidget(self._settings_theme_bar)

        sep1 = QFrame()
        sep1.setFixedHeight(1)
        self._themed_lines.append(sep1)
        s_lay.addWidget(sep1)

        a_lbl = self._reg_label(QLabel("АКЦЕНТНЫЙ ЦВЕТ И ЦЕНТР КВАДРАТОВ"), "text_secondary")
        a_lbl.setFont(get_soft_font(8, bold=True))
        s_lay.addWidget(a_lbl)

        swatch_row = QHBoxLayout()
        swatch_row.setSpacing(10)
        for key, label, hex_col in ACCENT_PRESETS:
            sw = AccentSwatchButton(key, label, hex_col)
            sw.clicked.connect(self._on_accent_picked)
            swatch_row.addWidget(sw)
        swatch_row.addStretch()
        s_lay.addLayout(swatch_row)

        sep2 = QFrame()
        sep2.setFixedHeight(1)
        self._themed_lines.append(sep2)
        s_lay.addWidget(sep2)

        d_lbl = self._reg_label(QLabel("ФОН ИЗ ПОДВИЖНЫХ ТОЧЕК"), "text_secondary")
        d_lbl.setFont(get_soft_font(8, bold=True))
        s_lay.addWidget(d_lbl)

        self._dots_toggle_btn = ElasticButton(
            text="Живой фон из точек: Включён" if THEME.dots_enabled else "Живой фон из точек: Отключён",
            badge_text="FX",
            radius=15,
            checkable=True,
            height=48,
        )
        self._dots_toggle_btn.setChecked(THEME.dots_enabled)
        self._dots_toggle_btn.clicked.connect(self._on_dots_toggled)
        s_lay.addWidget(self._dots_toggle_btn)

        r_lbl = self._reg_label(QLabel("РАДИУС ПУЛЬСАЦИИ КВАДРАТОВ (0.5 СЕК)"), "text_secondary")
        r_lbl.setFont(get_soft_font(8, bold=True))
        s_lay.addWidget(r_lbl)

        cur_r = THEME.cursor_radius
        init_rad_key = "small" if cur_r < 90 else ("large" if cur_r > 130 else "medium")
        self._radius_bar = ElasticSegmentBar(
            [("small", "Компактный"), ("medium", "Стандарт"), ("large", "Широкий")],
            initial_key=init_rad_key,
            width=440,
            height=40,
            font_size=9,
        )
        self._radius_bar.selectionChanged.connect(self._on_radius_changed)
        s_lay.addWidget(self._radius_bar)

        s_lay.addStretch()
        grid.addWidget(style_card, 1)

        # ПРАВАЯ КОЛОНКА НАСТРОЕК: XRAY-CORE, АВТО-ПОЧИНКА СЕТИ, ПАПКИ И УДАЛЕНИЕ
        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        # Карточка Xray-core + Auto-Heal + Починка сети
        xray_card = GlassCard(radius=24)
        x_lay = QVBoxLayout(xray_card)
        x_lay.setContentsMargins(22, 18, 22, 18)
        x_lay.setSpacing(9)

        x_title = self._reg_label(QLabel("Движок Xray-core и защита сети"), "text_primary")
        x_title.setFont(get_soft_font(13, bold=True))
        x_lay.addWidget(x_title)

        self._xray_status_lbl = self._reg_label(QLabel(""), "accent")
        self._xray_status_lbl.setWordWrap(True)
        self._xray_status_lbl.setFont(get_soft_font(9, bold=True))
        x_lay.addWidget(self._xray_status_lbl)

        x_btns = QHBoxLayout()
        x_btns.setSpacing(8)
        self._xray_dl_btn = ElasticButton("Скачать Xray-core", solid_accent=True, radius=14, height=42)
        self._xray_dl_btn.clicked.connect(lambda: self._start_xray_download(auto_connect=False))
        x_pick_btn = ElasticButton("xray.exe", radius=14, height=42)
        x_pick_btn.setFixedWidth(98)
        x_pick_btn.clicked.connect(self._pick_xray_exe)
        x_log_btn = ElasticButton("Лог", radius=14, height=42)
        x_log_btn.setFixedWidth(74)
        x_log_btn.clicked.connect(lambda: open_path_in_os(PATHS.xray_log_path))
        x_btns.addWidget(self._xray_dl_btn, 1)
        x_btns.addWidget(x_pick_btn)
        x_btns.addWidget(x_log_btn)
        x_lay.addLayout(x_btns)

        self._auto_heal_btn = ElasticButton(
            text="Авто-починка VPN и сети: Включена" if THEME.auto_heal else "Авто-починка VPN и сети: Выключена",
            badge_text="FIX",
            accent_color="#30D158",
            radius=14,
            checkable=True,
            height=46,
        )
        self._auto_heal_btn.setChecked(THEME.auto_heal)
        self._auto_heal_btn.clicked.connect(self._on_auto_heal_toggled)
        x_lay.addWidget(self._auto_heal_btn)

        repair_net_btn = ElasticButton(
            text="Починить сеть (Сброс прокси + DNS)",
            badge_text="NET",
            radius=14,
            height=46,
        )
        repair_net_btn.clicked.connect(self._repair_network_now)
        x_lay.addWidget(repair_net_btn)

        right_col.addWidget(xray_card)

        # Карточка папок и файлов
        folders_card = GlassCard(radius=24)
        f_lay = QVBoxLayout(folders_card)
        f_lay.setContentsMargins(22, 18, 22, 18)
        f_lay.setSpacing(8)

        f_title = self._reg_label(QLabel("Папки и текстовые списки"), "text_primary")
        f_title.setFont(get_soft_font(13, bold=True))
        f_lay.addWidget(f_title)

        self._settings_path_lbl = self._reg_label(QLabel(f"Путь: {PATHS.install_dir}"), "text_secondary")
        self._settings_path_lbl.setWordWrap(True)
        self._settings_path_lbl.setFont(get_soft_font(8, bold=False))
        f_lay.addWidget(self._settings_path_lbl)

        self._folders_stats_lbl = self._reg_label(QLabel(""), "accent")
        self._folders_stats_lbl.setFont(get_soft_font(9, bold=True))
        f_lay.addWidget(self._folders_stats_lbl)
        self._refresh_folder_stats()

        open_root_btn = ElasticButton(
            text="Открыть папку приложения",
            subtitle=str(PATHS.install_dir),
            badge_text="DIR",
            radius=15,
            height=54,
        )
        open_root_btn.clicked.connect(lambda: open_path_in_os(PATHS.install_dir))
        f_lay.addWidget(open_root_btn)

        pair_dirs = QHBoxLayout()
        pair_dirs.setSpacing(8)
        open_proxy_dir = ElasticButton("Папка Proxy", badge_text="PX", radius=14, height=44)
        open_proxy_dir.clicked.connect(lambda: open_path_in_os(PATHS.proxy_dir))
        open_vpn_dir = ElasticButton("Папка VPN", badge_text="VP", radius=14, height=44)
        open_vpn_dir.clicked.connect(lambda: open_path_in_os(PATHS.vpn_dir))
        pair_dirs.addWidget(open_proxy_dir)
        pair_dirs.addWidget(open_vpn_dir)
        f_lay.addLayout(pair_dirs)

        pair_files = QHBoxLayout()
        pair_files.setSpacing(8)
        open_apps_txt = ElasticButton("apps_list.txt", radius=14, height=42)
        open_apps_txt.clicked.connect(lambda: open_path_in_os(PATHS.apps_list_path))
        open_gh_txt = ElasticButton("github_sources.txt", radius=14, height=42)
        open_gh_txt.clicked.connect(lambda: open_path_in_os(PATHS.github_sources_path))
        pair_files.addWidget(open_apps_txt)
        pair_files.addWidget(open_gh_txt)
        f_lay.addLayout(pair_files)

        right_col.addWidget(folders_card)

        # Карточка удаления приложения
        danger_card = GlassCard(radius=24)
        d_lay = QVBoxLayout(danger_card)
        d_lay.setContentsMargins(22, 16, 22, 16)
        d_lay.setSpacing(8)

        d_title = self._reg_label(QLabel("Удаление и тест установки"), "text_primary")
        d_title.setFont(get_soft_font(13, bold=True))
        d_lay.addWidget(d_title)

        d_desc = self._reg_label(
            QLabel(
                "Удалит созданные папки Proxy, VPN, Xray-core и списки. "
                "После этого можно сразу заново протестировать установщик."
            ),
            "text_secondary",
        )
        d_desc.setWordWrap(True)
        d_desc.setFont(get_soft_font(9, bold=False))
        d_lay.addWidget(d_desc)

        self._uninstall_btn = ElasticButton(
            text="Удалить приложение",
            badge_text="DEL",
            danger_style=True,
            radius=15,
            height=46,
        )
        self._uninstall_btn.clicked.connect(self._open_uninstall_dialog)
        d_lay.addWidget(self._uninstall_btn)

        right_col.addWidget(danger_card)
        right_col.addStretch()

        grid.addLayout(right_col, 1)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        return page

    # -----------------------------------------------------------------
    # СТРАНИЦА 3: ИНФОРМАЦИЯ
    # -----------------------------------------------------------------
    def _build_info_page(self) -> QWidget:
        page = QWidget()
        page.setAutoFillBackground(False)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = SmoothScrollArea()
        content = TransparentContainer()
        vbox = QVBoxLayout(content)
        vbox.setContentsMargins(2, 2, 6, 6)
        vbox.setSpacing(14)

        hero = GlassCard(radius=24)
        h_lay = QVBoxLayout(hero)
        h_lay.setContentsMargins(24, 20, 24, 20)
        h_lay.setSpacing(6)

        hero_top = QHBoxLayout()
        h_title = self._reg_label(QLabel("Как использовать Proxy - VPN instrument"), "text_primary")
        h_title.setFont(get_soft_font(16, bold=True))
        hero_top.addWidget(h_title)
        hero_top.addStretch()
        hero_top.addWidget(PillBadge(f"RELEASE {APP_VERSION}", accent_style=True))
        h_lay.addLayout(hero_top)

        h_desc = self._reg_label(
            QLabel(
                "Реальное управление системным прокси Windows, импорт прямых конфигов и подписок из Happ "
                "(VLESS / Reality / VMess / Trojan / Shadowsocks / Xray JSON), авто-починка туннеля и сети при сбоях."
            ),
            "text_secondary",
        )
        h_desc.setWordWrap(True)
        h_desc.setFont(get_soft_font(10, bold=False))
        h_lay.addWidget(h_desc)
        vbox.addWidget(hero)

        steps_grid = QGridLayout()
        steps_grid.setSpacing(14)

        steps_data = [
            (
                "01",
                "Импорт из Happ и прямые конфиги",
                "Нажмите «+ Импорт Happ» и вставьте ключ vless://, vmess://, trojan://, ss://, "
                "Xray JSON-конфиг, подписку happ://add/... или список прямых прокси — всё сохранится в VPN/custom_vpns.json.",
            ),
            (
                "02",
                "Авто-починка VPN и защита интернета",
                "Watchdog проверяет работу xray.exe и реальный выход в интернет через 127.0.0.1:10809. "
                "При обрыве узел перезапускается или переключается на следующий, а при полном сбое системный прокси сбрасывается.",
            ),
            (
                "03",
                "Проверка IP и экстренный сброс сети",
                "Кнопка «IP / Тест» проверяет реальный внешний IP и задержку текущего туннеля. "
                "В «Настройках» есть кнопка «Починить сеть», которая сбрасывает прокси Windows и очищает DNS-кэш.",
            ),
            (
                "04",
                "Списки с GitHub и диагностика",
                "Кнопка «↻ Обновить» скачивает свежие списки Proxy и VPN с GitHub (даже если системный прокси сломан) "
                "и сортирует их по TCP-пингу. В «Настройках» можно открыть файл лога VPN/xray.log.",
            ),
        ]

        for idx, (num, title, desc) in enumerate(steps_data):
            card = GlassCard(radius=22)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(20, 18, 20, 18)
            c_lay.setSpacing(8)

            row = QHBoxLayout()
            row.addWidget(PillBadge(f"ШАГ {num}", accent_style=True))
            row.addSpacing(6)
            t_lbl = self._reg_label(QLabel(title), "text_primary")
            t_lbl.setFont(get_soft_font(12, bold=True))
            row.addWidget(t_lbl)
            row.addStretch()
            c_lay.addLayout(row)

            d_lbl = self._reg_label(QLabel(desc), "text_secondary")
            d_lbl.setWordWrap(True)
            d_lbl.setFont(get_soft_font(9, bold=False))
            c_lay.addWidget(d_lbl)
            c_lay.addStretch()

            steps_grid.addWidget(card, idx // 2, idx % 2)

        vbox.addLayout(steps_grid)

        struct_card = GlassCard(radius=22)
        st_lay = QVBoxLayout(struct_card)
        st_lay.setContentsMargins(22, 18, 22, 18)
        st_lay.setSpacing(8)

        st_title = self._reg_label(QLabel("Структура установленной папки"), "text_primary")
        st_title.setFont(get_soft_font(12, bold=True))
        st_lay.addWidget(st_title)

        st_text = self._reg_label(
            QLabel(
                "• apps_list.txt — сохранённый выбор соцсетей ([ON]/[OFF])\n"
                "• github_sources.txt — список raw-ссылок GitHub для Proxy и VPN\n"
                "• Proxy/proxy_list.txt и custom_proxies.txt — списки прямых HTTP/SOCKS5 прокси\n"
                "• VPN/vpn_list.txt и custom_vpns.json — узлы VPN из GitHub и импортированные конфиги Happ\n"
                "• VPN/bin/xray.exe и VPN/xray.log — ядро Xray-core и журнал диагностики"
            ),
            "text_secondary",
        )
        st_text.setFont(get_soft_font(9, bold=False))
        st_lay.addWidget(st_text)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        go_home_btn = ElasticButton("Перейти на Главную", solid_accent=True, radius=14, height=44)
        go_home_btn.setFixedWidth(200)
        go_home_btn.clicked.connect(lambda: self._page_switcher.set_active_index(0, animated=True, emit_signal=True))

        go_settings_btn = ElasticButton("Открыть Настройки", radius=14, height=44)
        go_settings_btn.setFixedWidth(190)
        go_settings_btn.clicked.connect(lambda: self._page_switcher.set_active_index(1, animated=True, emit_signal=True))

        action_row.addWidget(go_home_btn)
        action_row.addWidget(go_settings_btn)
        action_row.addStretch()
        st_lay.addLayout(action_row)

        vbox.addWidget(struct_card)
        vbox.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)
        return page

    # -----------------------------------------------------------------
    # ЛОГИКА ПЕРЕКЛЮЧЕНИЯ СТРАНИЦ, НАСТРОЕК И XRAY-CORE
    # -----------------------------------------------------------------
    def _switch_page(self, index: int, _key: str) -> None:
        if self._pages_stack.currentIndex() == index:
            return
        if index == 1:
            self._refresh_folder_stats()

        self._pages_stack.setCurrentIndex(index)
        target = self._pages_stack.currentWidget()
        if target is None:
            return

        eff = QGraphicsOpacityEffect(target)
        eff.setOpacity(0.15)
        target.setGraphicsEffect(eff)

        self._page_fade_anim = QPropertyAnimation(eff, b"opacity", self)
        self._page_fade_anim.setDuration(240)
        self._page_fade_anim.setStartValue(0.15)
        self._page_fade_anim.setEndValue(1.0)
        self._page_fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._page_fade_anim.finished.connect(lambda w=target: w.setGraphicsEffect(None))
        self._page_fade_anim.start()

    def _on_settings_theme_changed(self, _idx: int, key: str) -> None:
        THEME.set_theme(key, animated=True)
        names = {
            "dark": "Тёмная тема Nothing OS",
            "light": "Светлая тема Nothing OS",
            "glass": "Стеклянная водяная тема",
        }
        notify_screen("ТЕМА ОБНОВЛЕНА", names.get(key, key), duration_ms=2600)

    def _on_accent_picked(self, key: str) -> None:
        THEME.set_accent(key, animated=True)
        notify_screen("АКЦЕНТ ОБНОВЛЁН", "Цветовая палитра плавно перестроена", duration_ms=2200)

    def _on_dots_toggled(self) -> None:
        enabled = self._dots_toggle_btn.isChecked()
        THEME.set_dots_enabled(enabled)
        self._dots_toggle_btn.setText(
            "Живой фон из точек: Включён" if enabled else "Живой фон из точек: Отключён"
        )

    def _on_auto_heal_toggled(self) -> None:
        enabled = self._auto_heal_btn.isChecked()
        THEME.set_auto_heal(enabled)
        self._auto_heal_btn.setText(
            "Авто-починка VPN и сети: Включена" if enabled else "Авто-починка VPN и сети: Выключена"
        )
        self._sync_status_lbl.setText(
            "Auto-Heal активен • Слежение за туннелем включено"
            if enabled
            else "Auto-Heal выключен • Ручной режим"
        )

    def _on_radius_changed(self, _idx: int, key: str) -> None:
        radii = {"small": 75.0, "medium": 108.0, "large": 155.0}
        THEME.set_cursor_radius(radii.get(key, 108.0))

    def _refresh_folder_stats(self) -> None:
        if hasattr(self, "_folders_stats_lbl"):
            self._settings_path_lbl.setText(f"Путь: {PATHS.install_dir}")
            self._folders_stats_lbl.setText(
                f"Загружено узлов: {len(self._proxies)} Proxy  •  {len(self._vpn_nodes)} VPN"
            )
        if hasattr(self, "_xray_status_lbl"):
            xray_bin = XRAY_MANAGER.find_xray_binary()
            if xray_bin is not None:
                self._xray_status_lbl.setText(f"Найден: {xray_bin}")
                self._xray_dl_btn.setText("Обновить Xray-core")
            else:
                self._xray_status_lbl.setText("Статус: Не установлен (скачается автоматически при запуске VPN)")
                self._xray_dl_btn.setText("Скачать Xray-core")

    def _pick_xray_exe(self) -> None:
        filt = "Xray Executable (xray.exe);;All Files (*)" if sys.platform.startswith("win") else "All Files (*)"
        chosen, _ = QFileDialog.getOpenFileName(self, "Выберите файл xray.exe", str(PATHS.vpn_dir), filt)
        if chosen:
            THEME.set_xray_custom_path(chosen)
            self._refresh_folder_stats()
            notify_screen("XRAY-CORE ПОДКЛЮЧЁН", f"Путь: {Path(chosen).name}", "#30D158")

    def _start_xray_download(self, auto_connect: bool = False) -> None:
        if self._xray_dl_worker is not None and self._xray_dl_worker.isRunning():
            return
        self._pending_vpn_connect = auto_connect
        self._xray_dl_btn.setBusy(True)
        self._xray_dl_btn.setText("Скачивание...")
        self._vpn_connect_btn.setBusy(True)
        self._vpn_connect_btn.setText("Загрузка Xray-core...")
        self._vpn_status_lbl.setText("Скачивание Xray-core с GitHub...")

        notify_screen("ЗАГРУЗКА XRAY-CORE", "Скачивается официальное ядро с GitHub...", duration_ms=3200)

        self._xray_dl_worker = XrayDownloadWorker(self)
        self._xray_dl_worker.progressChanged.connect(self._on_xray_dl_progress)
        self._xray_dl_worker.downloadFinished.connect(self._on_xray_dl_finished)
        self._xray_dl_worker.start()

    def _on_xray_dl_progress(self, pct: int, msg: str) -> None:
        self._vpn_status_lbl.setText(f"{msg} ({pct}%)")
        if hasattr(self, "_xray_status_lbl"):
            self._xray_status_lbl.setText(f"{msg} ({pct}%)")

    def _on_xray_dl_finished(self, ok: bool, info: str) -> None:
        self._xray_dl_btn.setBusy(False)
        self._vpn_connect_btn.setBusy(False)
        self._vpn_connect_btn.setText("Отключить VPN" if self._vpn_connected else "Подключить VPN")
        self._refresh_folder_stats()

        if ok:
            notify_screen("XRAY-CORE УСТАНОВЛЕН", "Ядро готово к запуску VPN и конфигов Happ", "#30D158", 3800)
            if self._pending_vpn_connect:
                self._pending_vpn_connect = False
                self._connect_selected_vpn()
        else:
            self._pending_vpn_connect = False
            self._vpn_status_lbl.setText("Ошибка загрузки Xray-core")
            notify_screen("ОШИБКА ЗАГРУЗКИ XRAY", info, "#FF453A", 4500)

    def _apply_theme_widgets(self) -> None:
        for lbl, key in self._themed_labels:
            if lbl is self._proxy_status_lbl and self._proxy_connected:
                col = THEME.color("accent_green")
            elif lbl is self._vpn_status_lbl and self._vpn_connected:
                col = THEME.color("accent_green")
            else:
                col = THEME.color(key)
            pal = lbl.palette()
            pal.setColor(QPalette.ColorRole.WindowText, col)
            lbl.setPalette(pal)

        div_rgba = THEME.color("divider").name(QColor.NameFormat.HexArgb)
        for line in self._themed_lines:
            line.setStyleSheet(f"background-color: {div_rgba}; border-radius: 1px;")

    # -----------------------------------------------------------------
    # AUTO-HEAL, ПРОВЕРКА IP И ПОЧИНКА СЕТИ
    # -----------------------------------------------------------------
    def _repair_network_now(self) -> None:
        """Экстренная ручная починка сети: остановка Xray, сброс системного прокси и очистка DNS."""
        self._is_healing = False
        self._heal_retry_same = 0
        self._heal_tried_vpn_indices.clear()
        self._heal_tried_proxy_indices.clear()

        self._disconnect_vpn_state(silent=True)
        self._disconnect_proxy_state(silent=True)
        _ok, msg = WIN_PROXY.repair_network_stack()

        self._sync_status_lbl.setText(f"{msg} • {time.strftime('%H:%M:%S')}")
        notify_screen("СЕТЬ ВОССТАНОВЛЕНА", msg, "#30D158", 4000)

    def _run_health_check(
        self,
        mode: str,
        proxy_addr: str = "",
        is_socks: bool = False,
        silent: bool = False,
    ) -> None:
        if self._health_worker is not None and self._health_worker.isRunning():
            return
        if not silent:
            self._check_net_btn.setBusy(True)
            self._check_net_btn.setText("Тест...")

        self._health_worker = TunnelHealthWorker(
            mode=mode,
            proxy_addr=proxy_addr,
            is_socks=is_socks,
            silent=silent,
            parent=self,
        )
        self._health_worker.healthResult.connect(self._on_health_result)
        self._health_worker.start()

    def _manual_network_check(self) -> None:
        if self._vpn_connected:
            self._vpn_status_lbl.setText("Проверка реального трафика через Xray...")
            self._run_health_check("vpn", silent=False)
        elif self._proxy_connected and self._selected_proxy_idx is not None and self._proxies:
            name, addr, badge = self._proxies[self._selected_proxy_idx]
            is_socks = "socks" in name.lower() or "socks" in badge.lower()
            self._proxy_status_lbl.setText(f"Проверка прокси {addr}...")
            self._run_health_check("proxy", proxy_addr=addr, is_socks=is_socks, silent=False)
        else:
            self._sync_status_lbl.setText("Проверка прямого интернета...")
            self._run_health_check("direct", silent=False)

    def _watch_xray_process(self) -> None:
        """Быстрая проверка каждые 2.5 сек: не упал ли процесс xray.exe и открыт ли порт."""
        if not self._vpn_connected or self._is_healing:
            return
        if not XRAY_MANAGER.is_running() or not XRAY_MANAGER.is_port_ready(timeout=0.25):
            err = XRAY_MANAGER.read_last_log_error()
            self._handle_vpn_failure(reason=err)

    def _periodic_deep_check(self) -> None:
        """Фоновая проверка реальной проходимости интернета каждые 22 сек."""
        if self._is_healing:
            return
        if self._vpn_connected:
            self._run_health_check("vpn", silent=True)
        elif self._proxy_connected and self._selected_proxy_idx is not None and self._proxies:
            name, addr, badge = self._proxies[self._selected_proxy_idx]
            is_socks = "socks" in name.lower() or "socks" in badge.lower()
            self._run_health_check("proxy", proxy_addr=addr, is_socks=is_socks, silent=True)

    def _on_health_result(
        self,
        mode: str,
        ok: bool,
        ip_or_status: str,
        ms: int,
        err: str,
        silent: bool,
    ) -> None:
        self._check_net_btn.setBusy(False)
        self._check_net_btn.setText("IP / Тест")

        if mode == "vpn":
            if not self._vpn_connected:
                return
            if ok:
                self._is_healing = False
                self._heal_retry_same = 0
                self._heal_tried_vpn_indices.clear()
                self._last_good_ip = ip_or_status
                loc = self._vpn_nodes[self._selected_vpn_idx][0] if self._selected_vpn_idx is not None else "VPN"
                self._vpn_status_lbl.setText(f"Xray OK • {loc} • IP: {ip_or_status} ({ms} ms)")
                self._sync_status_lbl.setText(f"Туннель проверен: {ip_or_status} • {ms} ms")
                if not silent:
                    notify_screen(
                        "VPN РАБОТАЕТ",
                        f"Внешний IP: {ip_or_status} • задержка {ms} ms",
                        "#30D158",
                        3800,
                    )
            else:
                self._handle_vpn_failure(reason=err or "нет ответа через туннель")
            return

        if mode == "proxy":
            if not self._proxy_connected:
                return
            if ok:
                self._is_healing = False
                self._heal_tried_proxy_indices.clear()
                addr = self._proxies[self._selected_proxy_idx][1] if self._selected_proxy_idx is not None else ""
                self._proxy_status_lbl.setText(f"Proxy OK • {addr} • {ip_or_status} ({ms} ms)")
                self._sync_status_lbl.setText(f"Прокси проверен: {ip_or_status} • {ms} ms")
                if not silent:
                    notify_screen(
                        "PROXY РАБОТАЕТ",
                        f"Ответ: {ip_or_status} • задержка {ms} ms",
                        "#30D158",
                        3600,
                    )
            else:
                self._handle_proxy_failure(reason=err or "прокси не отвечает")
            return

        # Режим direct
        if ok:
            self._sync_status_lbl.setText(f"Прямая сеть OK • IP: {ip_or_status} ({ms} ms)")
            notify_screen("СЕТЬ В ПОРЯДКЕ", f"Прямой IP: {ip_or_status} • {ms} ms", "#30D158", 3400)
        else:
            # Если прямое соединение не отвечает, пробуем сбросить возможный зависший прокси
            cleaned = WIN_PROXY.cleanup_stale_proxy()
            if cleaned:
                self._sync_status_lbl.setText("Обнаружен зависший прокси — сброшен автоматически")
                notify_screen("СЕТЬ ПОЧИНЕНА", "Сброшен зависший системный прокси Windows", "#30D158", 4000)
            else:
                self._sync_status_lbl.setText(f"Нет выхода в сеть: {err[:45]}")
                notify_screen("СБОЙ СЕТИ", err or "Проверьте подключение к интернету", "#FF453A", 4200)

    def _handle_vpn_failure(self, reason: str) -> None:
        """Автоматически чинит VPN: перезапуск -> следующий рабочий узел -> безопасный сброс сети."""
        if self._is_healing:
            return

        if not THEME.auto_heal:
            self._disconnect_vpn_state(silent=True)
            WIN_PROXY.force_reset()
            self._vpn_status_lbl.setText("Сбой VPN — системный прокси сброшен")
            notify_screen("VPN ПРЕРВАН (СЕТЬ ЗАЩИЩЕНА)", reason[:110], "#FF453A", 4600)
            return

        self._is_healing = True
        cur_idx = self._selected_vpn_idx if self._selected_vpn_idx is not None else 0
        self._heal_tried_vpn_indices.add(cur_idx)

        # Попытка 1: мягкий перезапуск текущего узла (1 раз)
        if self._heal_retry_same < 1 and cur_idx < len(self._vpn_nodes):
            raw_cfg = self._vpn_nodes[cur_idx][3].strip()
            if raw_cfg:
                self._heal_retry_same += 1
                self._vpn_status_lbl.setText("Auto-Heal: перезапуск текущего узла Xray...")
                ok, _msg = XRAY_MANAGER.start(raw_cfg)
                if ok:
                    self._is_healing = False
                    QTimer.singleShot(500, lambda: self._run_health_check("vpn", silent=True))
                    return

        # Попытка 2: перебор следующих узлов (до 3 переключений за цикл)
        if len(self._heal_tried_vpn_indices) < 4 and len(self._vpn_nodes) > 1:
            total = len(self._vpn_nodes)
            for offset in range(1, total):
                cand_idx = (cur_idx + offset) % total
                if cand_idx in self._heal_tried_vpn_indices:
                    continue
                loc, _proto, _ping, raw_cfg = self._vpn_nodes[cand_idx]
                if not raw_cfg.strip():
                    self._heal_tried_vpn_indices.add(cand_idx)
                    continue

                self._heal_tried_vpn_indices.add(cand_idx)
                self._selected_vpn_idx = cand_idx
                for i, btn in enumerate(self._vpn_buttons):
                    btn.setChecked(i == cand_idx)

                self._vpn_status_lbl.setText(f"Auto-Heal: переключение на {loc}...")
                ok, _msg = XRAY_MANAGER.start(raw_cfg)
                if ok:
                    self._is_healing = False
                    notify_screen(
                        "AUTO-HEAL • СМЕНА УЗЛА",
                        f"Предыдущий узел сбоил — переключено на {loc}",
                        "#FF9F0A",
                        3600,
                    )
                    QTimer.singleShot(550, lambda: self._run_health_check("vpn", silent=True))
                    return

        # Попытка 3: рабочие узлы не найдены — полностью отключаем VPN и чиним сеть Windows
        self._is_healing = False
        self._heal_retry_same = 0
        self._heal_tried_vpn_indices.clear()
        self._disconnect_vpn_state(silent=True)
        WIN_PROXY.repair_network_stack()
        self._vpn_status_lbl.setText("Сбой VPN — сеть восстановлена (прокси сброшен)")
        self._sync_status_lbl.setText("Auto-Heal сбросил системный прокси, чтобы вернуть интернет")
        notify_screen(
            "СЕТЬ ВОССТАНОВЛЕНА",
            "Узлы VPN не отвечают — системный прокси сброшен, интернет сохранён",
            "#FF9F0A",
            5000,
        )

    def _handle_proxy_failure(self, reason: str) -> None:
        """Авто-починка прямого прокси: переключение на следующий или безопасный сброс."""
        if self._is_healing:
            return

        if not THEME.auto_heal:
            self._disconnect_proxy_state(silent=True)
            WIN_PROXY.force_reset()
            self._proxy_status_lbl.setText("Прокси недоступен — сброшен")
            notify_screen("PROXY ПРЕРВАН", reason[:110], "#FF453A", 4200)
            return

        self._is_healing = True
        cur_idx = self._selected_proxy_idx if self._selected_proxy_idx is not None else 0
        self._heal_tried_proxy_indices.add(cur_idx)

        if len(self._heal_tried_proxy_indices) < 3 and len(self._proxies) > 1:
            total = len(self._proxies)
            for offset in range(1, total):
                cand_idx = (cur_idx + offset) % total
                if cand_idx in self._heal_tried_proxy_indices:
                    continue
                self._heal_tried_proxy_indices.add(cand_idx)
                self._selected_proxy_idx = cand_idx
                for i, btn in enumerate(self._proxy_buttons):
                    btn.setChecked(i == cand_idx)
                name, addr, badge = self._proxies[cand_idx]
                is_socks = "socks" in name.lower() or "socks" in badge.lower()
                ok, info = WIN_PROXY.enable(addr, is_socks=is_socks)
                if ok:
                    self._is_healing = False
                    self._proxy_status_lbl.setText(f"Auto-Heal: переключено на {info}")
                    QTimer.singleShot(
                        350,
                        lambda a=addr, s=is_socks: self._run_health_check("proxy", proxy_addr=a, is_socks=s, silent=True),
                    )
                    return

        self._is_healing = False
        self._heal_tried_proxy_indices.clear()
        self._disconnect_proxy_state(silent=True)
        WIN_PROXY.repair_network_stack()
        self._proxy_status_lbl.setText("Прокси не отвечает — сеть восстановлена")
        notify_screen(
            "СЕТЬ ВОССТАНОВЛЕНА",
            "Прокси не отвечают — системный прокси Windows сброшен",
            "#FF9F0A",
            4500,
        )

    # -----------------------------------------------------------------
    # РАБОТА СО СПИСКАМИ PROXY / VPN / HAPP И РЕАЛЬНОЕ ПОДКЛЮЧЕНИЕ
    # -----------------------------------------------------------------
    def _rebuild_proxy_list(self) -> None:
        while self._proxy_vbox.count():
            item = self._proxy_vbox.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._proxy_buttons.clear()

        if self._selected_proxy_idx is not None and self._selected_proxy_idx >= len(self._proxies):
            self._selected_proxy_idx = 0 if self._proxies else None

        for idx, (name, addr, ping) in enumerate(self._proxies):
            btn = ElasticButton(
                text=name,
                subtitle=addr,
                badge_text=ping,
                radius=16,
                height=58,
            )
            btn.setChecked(idx == self._selected_proxy_idx)
            btn.clicked.connect(lambda i=idx: self._select_proxy(i))
            self._proxy_buttons.append(btn)
            self._proxy_vbox.addWidget(btn)

        self._proxy_vbox.addStretch()

    def _rebuild_vpn_list(self) -> None:
        while self._vpn_vbox.count():
            item = self._vpn_vbox.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._vpn_buttons.clear()

        if self._selected_vpn_idx is not None and self._selected_vpn_idx >= len(self._vpn_nodes):
            self._selected_vpn_idx = 0 if self._vpn_nodes else None

        for idx, (loc, proto, ping, _raw) in enumerate(self._vpn_nodes):
            btn = ElasticButton(
                text=loc,
                subtitle=proto,
                badge_text=ping,
                accent_color="#30D158",
                radius=16,
                height=58,
            )
            btn.setChecked(idx == self._selected_vpn_idx)
            btn.clicked.connect(lambda i=idx: self._select_vpn(i))
            self._vpn_buttons.append(btn)
            self._vpn_vbox.addWidget(btn)

        self._vpn_vbox.addStretch()

    def _reload_from_github(self) -> None:
        if self._sync_worker is not None and self._sync_worker.isRunning():
            return

        proxy_urls, vpn_urls = PATHS.load_github_sources()
        self._scan_progress = 0.0
        self._refresh_btn.setBusy(True)
        self._refresh_btn.setText("Проверка...")
        self._sync_status_lbl.setText("Загрузка списков Proxy и VPN с GitHub и проверка пинга...")

        self._sync_worker = GitHubSyncWorker(proxy_urls, vpn_urls, self)
        self._sync_worker.syncFinished.connect(self._on_github_sync_finished)
        self._sync_worker.start()

    def _on_github_sync_finished(
        self,
        proxies: list,
        vpns: list,
        proxy_ok: bool,
        vpn_ok: bool,
        summary: str,
    ) -> None:
        self._proxies = proxies or load_local_proxies()
        self._vpn_nodes = vpns or load_local_vpns()
        self._selected_proxy_idx = 0 if self._proxies else None
        self._selected_vpn_idx = 0 if self._vpn_nodes else None

        self._rebuild_proxy_list()
        self._rebuild_vpn_list()
        self._refresh_folder_stats()
        self._animate_panels_reload()

        self._refresh_btn.setBusy(False)
        self._refresh_btn.setText("↻ Обновить")
        self._sync_status_lbl.setText(f"{summary} • {time.strftime('%H:%M:%S')}")

        if proxy_ok or vpn_ok:
            notify_screen(
                "СПИСКИ ОБНОВЛЕНЫ С GITHUB",
                f"Сохранено: {len(self._proxies)} Proxy • {len(self._vpn_nodes)} VPN",
                "#30D158",
                4000,
            )
        else:
            notify_screen(
                "ЗАГРУЖЕНО ЛОКАЛЬНО",
                "GitHub недоступен — показаны списки из папок Proxy и VPN",
                duration_ms=4000,
            )

    def _animate_panels_reload(self) -> None:
        self._reload_anims: list[QPropertyAnimation] = []
        for delay, panel in ((0, self._proxy_panel), (110, self._vpn_panel)):
            eff = QGraphicsOpacityEffect(panel)
            eff.setOpacity(0.25)
            panel.setGraphicsEffect(eff)

            def run_fade(w=panel) -> None:
                if not self.isVisible():
                    return
                effect = w.graphicsEffect()
                if not isinstance(effect, QGraphicsOpacityEffect):
                    return
                anim = QPropertyAnimation(effect, b"opacity", self)
                anim.setDuration(320)
                anim.setStartValue(0.25)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                anim.finished.connect(lambda target=w: target.setGraphicsEffect(None))
                self._reload_anims.append(anim)
                anim.start()

            QTimer.singleShot(delay, run_fade)

    def _open_github_sources(self) -> None:
        dlg = GitHubSourcesDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._reload_from_github()

    def _open_happ_import(self) -> None:
        dlg = HappImportDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if dlg.imported_vpns:
                save_custom_vpns(dlg.imported_vpns)
                self._vpn_nodes = load_local_vpns()
                self._selected_vpn_idx = 0
                self._rebuild_vpn_list()

            if dlg.imported_proxies:
                try:
                    PATHS.proxy_dir.mkdir(parents=True, exist_ok=True)
                    with PATHS.custom_proxies_path.open("a", encoding="utf-8") as fh:
                        for name, addr, ping in dlg.imported_proxies:
                            fh.write(f"{name} | {addr} | {ping}\n")
                except Exception:
                    pass
                self._proxies = load_local_proxies()
                self._selected_proxy_idx = 0
                self._rebuild_proxy_list()

            self._refresh_folder_stats()
            notify_screen("ИМПОРТ HAPP ВЫПОЛНЕН", dlg.import_summary, "#30D158", 4000)

    def _select_proxy(self, index: int) -> None:
        self._selected_proxy_idx = index
        for i, btn in enumerate(self._proxy_buttons):
            btn.setChecked(i == index)
        if self._proxy_connected:
            self._apply_selected_proxy()

    def _select_vpn(self, index: int) -> None:
        self._selected_vpn_idx = index
        for i, btn in enumerate(self._vpn_buttons):
            btn.setChecked(i == index)
        if self._vpn_connected:
            self._connect_selected_vpn()

    def _disconnect_proxy_state(self, silent: bool = False) -> None:
        if not self._proxy_connected:
            return
        WIN_PROXY.disable()
        self._proxy_connected = False
        self._proxy_connect_btn.setChecked(False)
        self._proxy_connect_btn.setSolidAccent(False)
        self._proxy_connect_btn.setText("Запустить Proxy")
        self._proxy_status_lbl.setText("Системный прокси: Отключён")
        self._apply_theme_widgets()
        if not silent:
            notify_screen("PROXY ОТКЛЮЧЕН", "Системный прокси Windows сброшен")

    def _disconnect_vpn_state(self, silent: bool = False) -> None:
        if not self._vpn_connected and not XRAY_MANAGER.is_running():
            return
        XRAY_MANAGER.stop()
        WIN_PROXY.disable()
        self._vpn_connected = False
        self._vpn_connect_btn.setChecked(False)
        self._vpn_connect_btn.setCustomAccent(None)
        self._vpn_connect_btn.setText("Подключить VPN")
        self._vpn_status_lbl.setText("Туннель Xray: Не активен")
        self._apply_theme_widgets()
        if not silent:
            notify_screen("VPN ОТКЛЮЧЕН", "Туннель Xray-core остановлен")

    def _apply_selected_proxy(self) -> None:
        if self._selected_proxy_idx is None or not self._proxies:
            return
        self._heal_tried_proxy_indices.clear()
        name, addr, badge = self._proxies[self._selected_proxy_idx]
        is_socks = "socks" in name.lower() or "socks" in badge.lower()
        ok, info = WIN_PROXY.enable(addr, is_socks=is_socks)
        if ok:
            self._proxy_connected = True
            self._proxy_connect_btn.setChecked(True)
            self._proxy_connect_btn.setSolidAccent(True)
            self._proxy_connect_btn.setText("Остановить Proxy")
            self._proxy_status_lbl.setText(f"Активен: {info} • проверка...")
            notify_screen("PROXY АКТИВЕН", f"Системный прокси: {info}", "#30D158")
            QTimer.singleShot(
                350,
                lambda a=addr, s=is_socks: self._run_health_check("proxy", proxy_addr=a, is_socks=s, silent=True),
            )
        else:
            self._proxy_connected = False
            self._proxy_status_lbl.setText(f"Ошибка: {info}")
            notify_screen("ОШИБКА PROXY", info, "#FF453A", 4200)
        self._apply_theme_widgets()

    def _toggle_proxy_connection(self) -> None:
        if self._selected_proxy_idx is None or not self._proxies:
            return
        if self._proxy_connected:
            self._disconnect_proxy_state(silent=False)
        else:
            self._disconnect_vpn_state(silent=True)
            self._apply_selected_proxy()

    def _connect_selected_vpn(self) -> None:
        if self._selected_vpn_idx is None or not self._vpn_nodes:
            return
        self._is_healing = False
        self._heal_retry_same = 0
        self._heal_tried_vpn_indices.clear()

        loc, _proto, _ping, raw_cfg = self._vpn_nodes[self._selected_vpn_idx]
        if not raw_cfg.strip():
            notify_screen(
                "НЕТ КОНФИГА VPN",
                "Нажмите «+ Импорт Happ» или «↻ Обновить»",
                duration_ms=4000,
            )
            return

        self._disconnect_proxy_state(silent=True)
        ok, msg = XRAY_MANAGER.start(raw_cfg)
        if ok:
            self._vpn_connected = True
            self._vpn_connect_btn.setChecked(True)
            self._vpn_connect_btn.setCustomAccent("#24A847")
            self._vpn_connect_btn.setText("Отключить VPN")
            self._vpn_status_lbl.setText(f"Xray запущен: {loc} • проверка выхода...")
            notify_screen("VPN ПОДКЛЮЧЕН", f"Запуск Xray: {loc} — проверяем туннель...", "#30D158", 3400)
            QTimer.singleShot(450, lambda: self._run_health_check("vpn", silent=True))
        elif msg == "NO_XRAY":
            self._start_xray_download(auto_connect=True)
        else:
            self._vpn_connected = False
            self._vpn_connect_btn.setChecked(False)
            self._vpn_connect_btn.setCustomAccent(None)
            self._vpn_connect_btn.setText("Подключить VPN")
            self._vpn_status_lbl.setText(msg[:64])
            notify_screen("ОШИБКА VPN", msg, "#FF453A", 4600)
        self._apply_theme_widgets()

    def _toggle_vpn_connection(self) -> None:
        if self._selected_vpn_idx is None or not self._vpn_nodes:
            return
        if self._vpn_connected:
            self._disconnect_vpn_state(silent=False)
        else:
            self._connect_selected_vpn()

    def _toggle_all_socials(self) -> None:
        state = self._all_social_btn.isChecked()
        for _, _, btn in self._social_buttons:
            btn.setChecked(state)
        self._update_social_counter(save=True)

    def _update_social_counter(self, save: bool = True) -> None:
        active = sum(1 for _, _, btn in self._social_buttons if btn.isChecked())
        total = len(self._social_buttons)
        self._apps_count_lbl.setText(f"{active}/{total}")
        self._all_social_btn.setChecked(active == total)
        if save:
            PATHS.save_apps_state([(n, c, b.isChecked()) for n, c, b in self._social_buttons])

    def _open_add_proxy(self) -> None:
        dlg = AddProxyDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            name, addr, proto = dlg.get_values()
            m = re.search(r"([a-zA-Z0-9\.\-]+):(\d{2,5})", addr)
            ms = _tcp_ping(m.group(1), int(m.group(2)), timeout=0.7) if m else None
            badge = f"{ms} ms" if ms is not None else proto
            self._proxies.insert(0, (name, addr, badge))
            self._selected_proxy_idx = 0
            try:
                PATHS.proxy_dir.mkdir(parents=True, exist_ok=True)
                with PATHS.custom_proxies_path.open("a", encoding="utf-8") as fh:
                    fh.write(f"{name} | {addr} | {badge}\n")
            except Exception:
                pass
            self._rebuild_proxy_list()
            self._refresh_folder_stats()
            notify_screen("PROXY ДОБАВЛЕН", f"{name} • сохранён в Proxy/custom_proxies.txt")

    def _open_uninstall_dialog(self) -> None:
        dlg = UninstallDialog(self)
        dlg.reinstallRequested.connect(self._trigger_reinstall)
        dlg.exitRequested.connect(self._trigger_exit)
        dlg.exec()

    def _stop_workers_and_network_safely(self) -> None:
        self._vpn_watchdog.stop()
        self._deep_health_timer.stop()

        for worker in (self._sync_worker, self._xray_dl_worker, self._health_worker):
            if worker is not None and worker.isRunning():
                worker.requestInterruption()
                worker.wait(1000)

        XRAY_MANAGER.stop()
        WIN_PROXY.disable()

    def _trigger_reinstall(self) -> None:
        self._stop_workers_and_network_safely()
        self._bg_timer.stop()
        self.hide()
        self.reinstallRequested.emit()
        self.deleteLater()

    def _trigger_exit(self) -> None:
        self._stop_workers_and_network_safely()
        self._bg_timer.stop()
        self.close()
        QTimer.singleShot(150, QApplication.quit)

    # --- ХОРЕОГРАФИЯ ТЕХНОЛОГИЧНОГО ЗАПУСКА ---
    def _prepare_and_run_startup(self) -> None:
        self._ui_container.hide()

        screen = QApplication.primaryScreen().availableGeometry()
        cx = screen.center().x()
        cy = screen.center().y()

        start_w, start_h = 300, 200
        start_rect = QRect(cx - start_w // 2, cy - start_h // 2, start_w, start_h)
        end_rect = QRect(cx - self._target_w // 2, cy - self._target_h // 2, self._target_w, self._target_h)

        self.setGeometry(start_rect)
        self.setWindowOpacity(0.0)

        self._startup_group = QParallelAnimationGroup(self)

        geom_anim = QPropertyAnimation(self, b"geometry")
        geom_anim.setDuration(580)
        geom_anim.setStartValue(start_rect)
        geom_anim.setEndValue(end_rect)
        geom_anim.setEasingCurve(QEasingCurve.Type.OutExpo)

        op_anim = QPropertyAnimation(self, b"windowOpacity")
        op_anim.setDuration(380)
        op_anim.setStartValue(0.0)
        op_anim.setEndValue(1.0)
        op_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._startup_group.addAnimation(geom_anim)
        self._startup_group.addAnimation(op_anim)
        self._startup_group.finished.connect(self._phase2_tech_reveal)

        QTimer.singleShot(40, self._startup_group.start)

    def _phase2_tech_reveal(self) -> None:
        self._scan_progress = 0.0

        stages = [
            (self._header_widget, 0, 250),
            (self._header_line, 55, 200),
            (self._nav_container, 110, 250),
            (self._left_panel, 185, 320),
            (self._sync_bar, 255, 280),
            (self._proxy_panel, 330, 340),
            (self._vpn_panel, 420, 340),
        ]

        self._reveal_anims: list[QPropertyAnimation] = []
        for widget, _, _ in stages:
            eff = QGraphicsOpacityEffect(widget)
            eff.setOpacity(0.0)
            widget.setGraphicsEffect(eff)

        self._ui_container.show()

        for widget, delay, duration in stages:
            def launch(w=widget, dur=duration) -> None:
                if not self.isVisible():
                    return
                eff = w.graphicsEffect()
                if not isinstance(eff, QGraphicsOpacityEffect):
                    return
                anim = QPropertyAnimation(eff, b"opacity", self)
                anim.setDuration(dur)
                anim.setStartValue(0.0)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                anim.finished.connect(lambda target=w: target.setGraphicsEffect(None))
                self._reveal_anims.append(anim)
                anim.start()

            QTimer.singleShot(delay, launch)

        self._welcome_timer = QTimer(self)
        self._welcome_timer.setSingleShot(True)
        self._welcome_timer.timeout.connect(self._show_welcome_toast)
        self._welcome_timer.start(880)

    def _show_welcome_toast(self) -> None:
        if not self.isVisible():
            return
        if self._repaired_on_boot:
            notify_screen(
                "СЕТЬ АВТО-ПОЧИНЕНА",
                "Сброшен зависший системный прокси от прошлого запуска",
                "#30D158",
                4500,
            )
        else:
            notify_screen(
                "СИСТЕМА ЗАПУЩЕНА",
                "Proxy - VPN instrument готов (Happ / Xray / Auto-Heal)",
                duration_ms=3600,
            )

    # --- УПРАВЛЕНИЕ ОКНОМ ---
    def _toggle_maximize(self) -> None:
        if not self._is_maximized:
            self._normal_geom = self.geometry()
            self._corner_radius = 0
            self._is_maximized = True
            self.setGeometry(QApplication.primaryScreen().availableGeometry())
        else:
            self._corner_radius = 28
            self._is_maximized = False
            if self._normal_geom:
                self.setGeometry(self._normal_geom)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 58 and not self._is_maximized:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def closeEvent(self, event) -> None:
        self._stop_workers_and_network_safely()
        self._bg_timer.stop()
        super().closeEvent(event)


class AppController(QObject):
    """Управляет переходом между установщиком и основным приложением."""

    def __init__(self, repaired_on_boot: bool = False):
        super().__init__()
        self._repaired_on_boot = repaired_on_boot
        self._installer: InstallerWindow | None = None
        self._main: ProxyVpnInstrument | None = None

    def start(self) -> None:
        if PATHS.is_installed():
            self.open_main()
        else:
            self.open_installer()

    def open_installer(self) -> None:
        self._installer = InstallerWindow()
        self._installer.launchRequested.connect(self.open_main)
        self._installer.show()

    def open_main(self) -> None:
        self._main = ProxyVpnInstrument(repaired_on_boot=self._repaired_on_boot)
        self._repaired_on_boot = False
        self._main.reinstallRequested.connect(self.open_installer)
        self._main.show()


def _cleanup_network_state() -> None:
    """Гарантированно выключает Xray и возвращает системный прокси Windows при выходе."""
    XRAY_MANAGER.stop()
    WIN_PROXY.disable()


if __name__ == "__main__":
    atexit.register(_cleanup_network_state)
    repaired_stale = WIN_PROXY.cleanup_stale_proxy()

    # Чтобы Windows показывала нашу иконку в панели задач вместо стандартной иконки Python
    if sys.platform.startswith("win") and ctypes is not None:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Rob4ik.ProxyVPNInstrument.v15")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setFont(get_soft_font(10, bold=True))
    app.setWindowIcon(load_app_icon())

    controller = AppController(repaired_on_boot=repaired_stale)
    controller.start()

    sys.exit(app.exec())
