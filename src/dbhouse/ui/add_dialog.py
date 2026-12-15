"""Dialog for adding (installing) a new database."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from gi.repository import Adw, Gtk

from dbhouse.config import Instance
from dbhouse.engines import ENGINE_KEYS, ENGINES

if TYPE_CHECKING:
    from dbhouse.ui.window import MainWindow

NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,30}")


class AddDatabaseDialog(Adw.Dialog):
    def __init__(self, window: MainWindow) -> None:
        super().__init__(title="Add Database", content_width=460)
        self.window = window

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())

        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(description="The image is downloaded the first time only.")
        page.add(group)

        self.engine_row = Adw.ComboRow(title="Database",
                                       model=Gtk.StringList.new([ENGINES[k].title for k in ENGINE_KEYS]))
        self.version_row = Adw.ComboRow(title="Version")
        self.name_row = Adw.EntryRow(title="Name")
        self.port_row = Adw.SpinRow.new_with_range(1, 65535, 1)
        self.port_row.set_title("Port")
        self.password_row = Adw.PasswordEntryRow(title="Password")
        self.memory_row = Adw.SpinRow.new_with_range(64, 16384, 64)
        self.memory_row.set_title("Memory limit (MB)")
        self.postgis_row = Adw.SwitchRow(title="PostGIS",
                                         subtitle="Geographic data: locations, distances, maps")
        self.autostart_row = Adw.SwitchRow(title="Start on login")
        for row in (self.engine_row, self.version_row, self.name_row, self.port_row,
                    self.password_row, self.memory_row, self.postgis_row, self.autostart_row):
            group.add(row)

        self.engine_row.connect("notify::selected", self._on_engine_changed)
        self._on_engine_changed()

        install = Gtk.Button(label="Install and Start", halign=Gtk.Align.CENTER,
                             css_classes=["suggested-action", "pill"])
        install.connect("clicked", self._on_install)
        button_group = Adw.PreferencesGroup()
        button_group.add(install)
        page.add(button_group)

        toolbar.set_content(page)
        self.set_child(toolbar)
        self.set_default_widget(install)

    def _engine_key(self) -> str:
        return ENGINE_KEYS[self.engine_row.get_selected()]

    def _on_engine_changed(self, *_args) -> None:
        key = self._engine_key()
        engine = ENGINES[key]
        config = self.window.config

        self.version_row.set_model(Gtk.StringList.new(engine.versions))

        port = engine.default_port
        while config.port_owner(port):
            port += 1
        self.port_row.set_value(port)

        name, n = key, 2
        while name in config.instances:
            name, n = f"{key}{n}", n + 1
        self.name_row.set_text(name)

        self.password_row.set_text(engine.default_password)
        self.password_row.set_visible(engine.supports_password)
        self.memory_row.set_value(engine.default_memory_mb)
        self.postgis_row.set_visible(engine.supports_postgis)
        if not engine.supports_postgis:
            self.postgis_row.set_active(False)

    def _on_install(self, _button) -> None:
        config = self.window.config
        name = self.name_row.get_text().strip().lower()
        if not NAME_RE.fullmatch(name):
            self.window.show_toast("Name may contain only lowercase letters, digits, - and _")
            return
        if name in config.instances:
            self.window.show_toast(f"A database named “{name}” already exists")
            return
        port = int(self.port_row.get_value())
        owner = config.port_owner(port)
        if owner:
            self.window.show_toast(f"Port {port} is already used by “{owner}”")
            return

        engine = ENGINES[self._engine_key()]
        instance = Instance(
            engine=engine.key,
            version=engine.versions[self.version_row.get_selected()],
            port=port,
            memory=int(self.memory_row.get_value()),
            password=self.password_row.get_text() if engine.supports_password else "",
            autostart=self.autostart_row.get_active(),
            postgis=engine.supports_postgis and self.postgis_row.get_active(),
        )
        self.close()
        self.window.install(name, instance)
