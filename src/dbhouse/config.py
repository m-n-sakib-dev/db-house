"""User settings (~/.config/dbhouse/config.json) and the login autostart entry."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
from dataclasses import asdict, dataclass

from dbhouse import APP_ID, APP_NAME

CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "dbhouse")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
DEFAULT_WIDTH, DEFAULT_HEIGHT = 680, 900

AUTOSTART_FILE = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")),
                              "autostart", f"{APP_ID}.Autostart.desktop")


@dataclass
class Instance:
    engine: str
    version: str
    port: int
    memory: int
    password: str = ""
    autostart: bool = False
    postgis: bool = False


class Config:
    def __init__(self) -> None:
        self.instances: dict[str, Instance] = {}
        self.window: dict = {}
        self.load()

    def load(self) -> None:
        try:
            with open(CONFIG_FILE) as f:
                raw = json.load(f)
        except (OSError, ValueError):
            raw = {}
        self.instances = {}
        self.window = raw.get("window", {}) if isinstance(raw.get("window"), dict) else {}
        for name, data in raw.get("instances", {}).items():
            try:
                self.instances[name] = Instance(**data)
            except TypeError:
                continue  # skip entries written by an incompatible version

    def save(self) -> None:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"window": self.window,
                       "instances": {n: asdict(i) for n, i in self.instances.items()}}, f, indent=2)
        os.replace(tmp, CONFIG_FILE)

    def window_size(self) -> tuple[int, int, bool]:
        w = self.window
        try:
            return max(int(w.get("width", DEFAULT_WIDTH)), 360), max(int(w.get("height", DEFAULT_HEIGHT)), 400), \
                bool(w.get("maximized", False))
        except (TypeError, ValueError):
            return DEFAULT_WIDTH, DEFAULT_HEIGHT, False

    def set_window_size(self, width: int, height: int, maximized: bool) -> None:
        if maximized:
            self.window["maximized"] = True  # keep the last normal size for un-maximizing
        else:
            self.window = {"width": width, "height": height, "maximized": False}
        self.save()

    def port_owner(self, port: int, exclude: str | None = None) -> str | None:
        for name, inst in self.instances.items():
            if name != exclude and inst.port == port:
                return name
        return None


def _launch_command() -> str:
    exe = shutil.which("dbhouse")
    if exe:
        return shlex.quote(exe)
    pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return f"env PYTHONPATH={shlex.quote(pkg_parent)} {shlex.quote(sys.executable)} -m dbhouse"


def login_autostart_enabled() -> bool:
    return os.path.exists(AUTOSTART_FILE)


def set_login_autostart(enabled: bool) -> None:
    if enabled:
        os.makedirs(os.path.dirname(AUTOSTART_FILE), exist_ok=True)
        with open(AUTOSTART_FILE, "w") as f:
            f.write("[Desktop Entry]\n"
                    "Type=Application\n"
                    f"Name={APP_NAME} (start databases)\n"
                    f"Exec={_launch_command()} --autostart\n"
                    f"Icon={APP_ID}\n"
                    "NoDisplay=true\n"
                    "X-GNOME-Autostart-Delay=5\n")
    elif os.path.exists(AUTOSTART_FILE):
        os.remove(AUTOSTART_FILE)
