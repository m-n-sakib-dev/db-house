"""One database in the list: status, memory, start/stop and its settings."""
from __future__ import annotations

from typing import TYPE_CHECKING

from gi.repository import Adw, Gdk, GObject, Gtk

from dbhouse import docker
from dbhouse.docker import ContainerInfo, Result
from dbhouse.engines import ENGINES
from dbhouse.ui.async_utils import run_in_background
from dbhouse.utils import format_bytes, port_is_free

if TYPE_CHECKING:
    from dbhouse.ui.window import MainWindow


class InstanceRow(Adw.ExpanderRow):
    def __init__(self, window: MainWindow, name: str) -> None:
        super().__init__(title=name)
        self.window = window
        self.name = name
        self.busy = False
        self.running = False

        self.dot = Gtk.Label(label="●", css_classes=["status-dot", "stopped"])
        self.add_prefix(self.dot)

        self.memory_label = Gtk.Label(css_classes=["memory-label"])
        self.add_suffix(self.memory_label)
        self.spinner = Gtk.Spinner(visible=False)
        self.add_suffix(self.spinner)
        self.toggle_button = Gtk.Button(valign=Gtk.Align.CENTER, css_classes=["circular", "flat"])
        self.toggle_button.connect("clicked", self._on_toggle)
        self.add_suffix(self.toggle_button)

        inst = self.instance

        self.port_row = Adw.SpinRow.new_with_range(1, 65535, 1)
        self.port_row.set_title("Port")
        self.port_row.set_value(inst.port)
        self.port_row.add_suffix(self._button("Apply", self._on_apply_port))
        self.add_row(self.port_row)

        self.memory_row = Adw.SpinRow.new_with_range(64, 16384, 64)
        self.memory_row.set_title("Memory limit (MB)")
        self.memory_row.set_value(inst.memory)
        self.memory_row.add_suffix(self._button("Apply", self._on_apply_memory))
        self.add_row(self.memory_row)

        self.autostart_row = Adw.SwitchRow(title="Start on login")
        self.autostart_row.set_active(inst.autostart)
        self.autostart_row.connect("notify::active", self._on_autostart)
        self.add_row(self.autostart_row)

        self.url_row = Adw.ActionRow(title="Connection URL", subtitle_selectable=True)
        copy = Gtk.Button(icon_name="edit-copy-symbolic", valign=Gtk.Align.CENTER,
                          tooltip_text="Copy", css_classes=["flat"])
        copy.connect("clicked", self._on_copy)
        self.url_row.add_suffix(copy)
        self.add_row(self.url_row)

        remove_row = Adw.ActionRow(title="Remove database")
        remove_row.add_suffix(self._button("Remove…", self._on_remove, "destructive-action"))
        self.add_row(remove_row)

        self.update_state(None, None)

    # ------------------------------------------------------------- helpers
    @staticmethod
    def _button(label: str, handler, css: str | None = None) -> Gtk.Button:
        b = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
        if css:
            b.add_css_class(css)
        b.connect("clicked", handler)
        return b

    @property
    def instance(self):
        return self.window.config.instances[self.name]

    def connection_url(self) -> str:
        inst = self.instance
        return ENGINES[inst.engine].connection_url(inst.port, inst.password)

    def update_state(self, info: ContainerInfo | None, memory: int | None, status: str | None = None) -> None:
        inst = self.instance
        engine = ENGINES[inst.engine]
        state = info.state if info else "missing"
        self.running = state == "running"
        if status is None:
            status = {"running": "Running", "missing": "Not created"}.get(state, "Stopped")
        self.set_subtitle(f"{engine.title} {inst.version}  ·  Port {inst.port}  ·  {status}")

        for css in ("running", "stopped", "busy"):
            self.dot.remove_css_class(css)
        self.dot.add_css_class("busy" if self.busy else ("running" if self.running else "stopped"))

        self.memory_label.set_label(format_bytes(memory) if self.running and not self.busy else "")
        self.toggle_button.set_icon_name("media-playback-stop-symbolic" if self.running
                                         else "media-playback-start-symbolic")
        self.toggle_button.set_tooltip_text("Stop" if self.running else "Start")
        self.toggle_button.set_sensitive(not self.busy)
        self.spinner.set_visible(self.busy)
        self.spinner.set_spinning(self.busy)
        self.url_row.set_subtitle(self.connection_url())

    def set_busy(self, status: str) -> None:
        self.busy = True
        self.update_state(ContainerInfo("", "busy"), None, status)

    def _finish(self, result: Result) -> None:
        self.busy = False
        if not result.ok:
            self.window.show_toast(result.message)
        self.window.refresh()

    # ------------------------------------------------------------- actions
    def _on_toggle(self, _button) -> None:
        name, inst = self.name, self.instance
        if self.running:
            self.set_busy("Stopping…")
            run_in_background(lambda: docker.stop(name), self._finish)
            return

        self.set_busy("Starting…")

        def work() -> Result:
            res = docker.ensure_running()
            if not res.ok:
                return res
            if name not in docker.list_containers():
                res = docker.create(name, inst)
                if not res.ok:
                    return res
            if not port_is_free(inst.port):
                return Result(False, f"Port {inst.port} is already in use by another program")
            return docker.start(name)

        run_in_background(work, self._finish)

    def _on_apply_port(self, _button) -> None:
        new_port = int(self.port_row.get_value())
        inst = self.instance
        if new_port == inst.port:
            return
        owner = self.window.config.port_owner(new_port, exclude=self.name)
        if owner:
            self.window.show_toast(f"Port {new_port} is already used by “{owner}”")
            return
        was_running = self.running
        inst.port = new_port
        self.window.config.save()
        self.set_busy("Changing port…")
        name = self.name

        def work() -> Result:
            # The port is fixed at creation, so recreate the container. The data volume is kept.
            if not docker.is_running() or name not in docker.list_containers():
                return Result(True)
            docker.remove(name, delete_data=False)
            res = docker.create(name, inst)
            if not res.ok or not was_running:
                return res
            if not port_is_free(new_port):
                return Result(False, f"Port {new_port} is already in use by another program")
            return docker.start(name)

        run_in_background(work, self._finish)

    def _on_apply_memory(self, _button) -> None:
        memory = int(self.memory_row.get_value())
        self.instance.memory = memory
        self.window.config.save()
        name = self.name

        def work() -> Result:
            if docker.is_running() and name in docker.list_containers():
                return docker.set_memory(name, memory)
            return Result(True)

        def done(res: Result) -> None:
            self.window.show_toast("Memory limit updated" if res.ok else res.message)
            self.window.refresh()

        run_in_background(work, done)

    def _on_autostart(self, row: Adw.SwitchRow, _pspec) -> None:
        self.instance.autostart = row.get_active()
        self.window.config.save()

    def _on_copy(self, _button) -> None:
        value = GObject.Value(GObject.TYPE_STRING, self.connection_url())
        Gdk.Display.get_default().get_clipboard().set_content(Gdk.ContentProvider.new_for_value(value))
        self.window.show_toast("Connection URL copied")

    def _on_remove(self, _button) -> None:
        dialog = Adw.AlertDialog(
            heading=f"Remove “{self.name}”?",
            body="Keep data: add a database with the same name later to get your data back.\n"
                 "Delete data: all data is permanently erased.")
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("keep", "Keep Data")
        dialog.add_response("delete", "Delete Data")
        dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", self._on_remove_response)
        dialog.present(self.window)

    def _on_remove_response(self, _dialog, response: str) -> None:
        if response not in ("keep", "delete"):
            return
        name = self.name
        self.set_busy("Removing…")

        def work() -> Result:
            if docker.is_running():
                return docker.remove(name, delete_data=response == "delete")
            return Result(True)

        def done(res: Result) -> None:
            if not res.ok:
                self.busy = False
                self.window.show_toast(res.message)
                self.window.refresh()
                return
            self.window.config.instances.pop(name, None)
            self.window.config.save()
            self.window.rebuild_list()
            self.window.show_toast(f"“{name}” removed")

        run_in_background(work, done)
