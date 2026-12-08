"""Adw.Application: actions, shortcuts, styling and the About dialog."""
from __future__ import annotations

import os

from gi.repository import Adw, Gdk, Gio, Gtk

from dbhouse import APP_ID, APP_NAME, ISSUES, WEBSITE, __version__
from dbhouse.ui.window import MainWindow

HERE = os.path.dirname(os.path.abspath(__file__))

SHORTCUTS_XML = """
<interface>
  <object class="GtkShortcutsWindow" id="help_overlay">
    <property name="modal">True</property>
    <child>
      <object class="GtkShortcutsSection">
        <child>
          <object class="GtkShortcutsGroup">
            <property name="title">General</property>
            <child><object class="GtkShortcutsShortcut">
              <property name="title">Add database</property>
              <property name="accelerator">&lt;Control&gt;n</property>
            </object></child>
            <child><object class="GtkShortcutsShortcut">
              <property name="title">Refresh</property>
              <property name="accelerator">F5</property>
            </object></child>
            <child><object class="GtkShortcutsShortcut">
              <property name="title">Keyboard shortcuts</property>
              <property name="accelerator">&lt;Control&gt;question</property>
            </object></child>
            <child><object class="GtkShortcutsShortcut">
              <property name="title">Close window</property>
              <property name="accelerator">&lt;Control&gt;w</property>
            </object></child>
            <child><object class="GtkShortcutsShortcut">
              <property name="title">Quit</property>
              <property name="accelerator">&lt;Control&gt;q</property>
            </object></child>
          </object>
        </child>
      </object>
    </child>
  </object>
</interface>
"""


class Application(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        Gtk.Window.set_default_icon_name(APP_ID)

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        self._load_css()
        self._add_dev_icon_path()
        self._add_action("about", self._on_about)
        self._add_action("quit", lambda *_: self.quit(), ["<Control>q"])
        self.set_accels_for_action("win.add-database", ["<Control>n"])
        self.set_accels_for_action("win.refresh", ["F5"])
        self.set_accels_for_action("win.show-help-overlay", ["<Control>question"])
        self.set_accels_for_action("window.close", ["<Control>w"])

    def do_activate(self) -> None:
        window = self.props.active_window
        if window is None:
            window = MainWindow(self)
            self._add_window_actions(window)
        window.present()

    # ------------------------------------------------------------ helpers
    def _add_action(self, name: str, callback, accels: list[str] | None = None) -> None:
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if accels:
            self.set_accels_for_action(f"app.{name}", accels)

    @staticmethod
    def _add_window_actions(window: MainWindow) -> None:
        for name, callback in (("add-database", lambda *_: window.add_database()),
                               ("refresh", lambda *_: window.refresh())):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            window.add_action(action)
        overlay = Gtk.Builder.new_from_string(SHORTCUTS_XML, -1).get_object("help_overlay")
        window.set_help_overlay(overlay)

    @staticmethod
    def _load_css() -> None:
        provider = Gtk.CssProvider()
        provider.load_from_path(os.path.join(HERE, "style.css"))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    @staticmethod
    def _add_dev_icon_path() -> None:
        """When running from a source checkout, use the icon in data/ without installing."""
        icons = os.path.normpath(os.path.join(HERE, "..", "..", "..", "data", "icons"))
        if os.path.isdir(icons):
            Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(icons)

    def _on_about(self, *_args) -> None:
        about = Adw.AboutDialog(
            application_name=APP_NAME,
            application_icon=APP_ID,
            version=__version__,
            developer_name="DB House contributors",
            comments="Install, start and stop local development databases with one click. "
                     "Each database runs in its own Docker container with a memory limit.",
            website=WEBSITE,
            issue_url=ISSUES,
            license_type=Gtk.License.UNKNOWN,
        )
        about.present(self.props.active_window)
