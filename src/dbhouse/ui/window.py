"""Main window: database list, settings and memory overview."""
from __future__ import annotations

from gi.repository import Adw, Gio, GLib, Gtk

from dbhouse import APP_NAME, docker
from dbhouse.config import Config, Instance, login_autostart_enabled, set_login_autostart
from dbhouse.docker import Result
from dbhouse.engines import ENGINES
from dbhouse.ui.add_dialog import AddDatabaseDialog
from dbhouse.ui.async_utils import on_main_thread, run_in_background
from dbhouse.ui.instance_row import InstanceRow
from dbhouse.utils import format_bytes, own_memory, port_is_free

REFRESH_SECONDS = 3


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        self.config = Config()
        width, height, maximized = self.config.window_size()
        super().__init__(application=app, title=APP_NAME, default_width=width, default_height=height,
                         maximized=maximized)
        self.connect("close-request", self._save_window_size)
        self.rows: dict[str, InstanceRow] = {}
        self.refreshing = False
        self.docker_up = False

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        add_button = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="Add Database (Ctrl+N)",
                                action_name="win.add-database")
        header.pack_start(add_button)

        menu = Gtk.Builder.new_from_string(MENU_XML, -1).get_object("primary-menu")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       tooltip_text="Main Menu", primary=True))
        toolbar.add_top_bar(header)

        # First-run setup: Docker missing, or the user may not use it yet.
        self.access = docker.access_state()
        self.setup_banner = Adw.Banner()
        self.setup_banner.connect("button-clicked", self._on_setup_button)
        toolbar.add_top_bar(self.setup_banner)

        self.banner = Adw.Banner(title="Docker engine is not running", button_label="Start Docker")
        self.banner.connect("button-clicked", self._on_start_docker)
        toolbar.add_top_bar(self.banner)

        self.toast_overlay = Adw.ToastOverlay()
        page = Adw.PreferencesPage()
        self.toast_overlay.set_child(page)
        toolbar.set_content(self.toast_overlay)
        self.set_content(toolbar)

        # Databases
        self.db_group = Adw.PreferencesGroup(title="Databases")
        page.add(self.db_group)
        self.empty_state = self._build_empty_state()

        # Settings
        settings = Adw.PreferencesGroup(title="Settings")
        page.add(settings)
        self.login_row = Adw.SwitchRow(title="Start on Login",
                                       subtitle="Start the databases marked “Start on login” when you log in")
        self.login_row.set_active(login_autostart_enabled())
        self.login_row.connect("notify::active", lambda row, _p: set_login_autostart(row.get_active()))
        settings.add(self.login_row)

        self.docker_row = Adw.ActionRow(title="Docker Engine")
        self.docker_button = Gtk.Button(label="Stop", valign=Gtk.Align.CENTER)
        self.docker_button.connect("clicked", self._on_docker_button)
        self.docker_row.add_suffix(self.docker_button)
        settings.add(self.docker_row)

        # Memory overview
        memory = Adw.PreferencesGroup(title="Memory")
        page.add(memory)
        self.mem_databases = Adw.ActionRow(title="Databases")
        self.mem_docker = Adw.ActionRow(title="Docker engine")
        self.mem_app = Adw.ActionRow(title=APP_NAME)
        self.mem_total = Adw.ActionRow(title="Total")
        self.mem_labels = {}
        for row in (self.mem_databases, self.mem_docker, self.mem_app, self.mem_total):
            label = Gtk.Label(css_classes=["memory-label"])
            row.add_suffix(label)
            self.mem_labels[row] = label
            memory.add(row)

        self.rebuild_list()
        self.refresh()
        GLib.timeout_add_seconds(REFRESH_SECONDS, self._tick)

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _build_empty_state() -> Gtk.Widget:
        # A plain box, not Adw.StatusPage: StatusPage scrolls internally, which squeezes
        # it into a tiny scrolled area when placed inside a preferences group.
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_top=36, margin_bottom=36, margin_start=24, margin_end=24)
        icon = Gtk.Image(icon_name="network-server-symbolic", pixel_size=72, css_classes=["dim-label"])
        title = Gtk.Label(label="No Databases", css_classes=["title-2"])
        description = Gtk.Label(
            label="Add PostgreSQL, MySQL, MariaDB, Redis, MongoDB or Elasticsearch.\n"
                  "Nothing is downloaded until you do.",
            justify=Gtk.Justification.CENTER, wrap=True, css_classes=["dim-label"])
        button = Gtk.Button(label="Add Database", halign=Gtk.Align.CENTER, margin_top=12,
                            css_classes=["suggested-action", "pill"], action_name="win.add-database")
        for widget in (icon, title, description, button):
            box.append(widget)
        frame = Gtk.Frame(child=box, css_classes=["view"])
        return frame

    def _save_window_size(self, *_args) -> bool:
        self.config.set_window_size(self.get_width(), self.get_height(), self.is_maximized())
        return False  # let the window close

    def show_toast(self, message: str | None) -> None:
        lines = (message or "").strip().splitlines()
        if lines:
            self.toast_overlay.add_toast(Adw.Toast(title=GLib.markup_escape_text(lines[-1][:200]), timeout=4))

    def add_database(self) -> None:
        AddDatabaseDialog(self).present(self)

    def rebuild_list(self) -> None:
        for row in self.rows.values():
            self.db_group.remove(row)
        if self.empty_state.get_parent():
            self.db_group.remove(self.empty_state)
        self.rows = {}
        for name in self.config.instances:
            row = InstanceRow(self, name)
            self.rows[name] = row
            self.db_group.add(row)
        if not self.rows:
            self.db_group.add(self.empty_state)

    # ------------------------------------------------------------ refresh
    def _tick(self) -> bool:
        if self.is_visible():
            self.refresh()
        return GLib.SOURCE_CONTINUE

    def refresh(self) -> None:
        if self.refreshing:
            return
        self.refreshing = True

        def work():
            up = docker.is_running()
            containers = docker.list_containers() if up else {}
            memory = docker.container_memory(containers) if up else {}
            return up, containers, memory, docker.daemon_memory() if up else 0

        run_in_background(work, self._apply_refresh)

    def _apply_refresh(self, result) -> None:
        self.refreshing = False
        up, containers, memory, daemon_mem = result
        self.docker_up = up
        self._update_setup_banner()
        self.banner.set_revealed(self.access == docker.Access.OK and not up and bool(self.config.instances))

        for name, row in self.rows.items():
            if not row.busy:
                info = containers.get(name) if up else docker.ContainerInfo("", "exited")
                row.update_state(info, memory.get(name))

        self.docker_row.set_subtitle("Running" if up else "Stopped")
        self.docker_button.set_label("Stop" if up else "Start")

        db_mem = sum(m or 0 for m in memory.values())
        app_mem = own_memory()
        self.mem_labels[self.mem_databases].set_label(format_bytes(db_mem))
        self.mem_labels[self.mem_docker].set_label(format_bytes(daemon_mem))
        self.mem_labels[self.mem_app].set_label(format_bytes(app_mem))
        self.mem_labels[self.mem_total].set_label(format_bytes(db_mem + daemon_mem + app_mem))

    # -------------------------------------------------------------- setup
    SETUP_TEXT = {
        docker.Access.NOT_INSTALLED: ("Docker is not installed. Install it with: sudo apt install docker.io", None),
        docker.Access.NO_GROUP: ("DB House needs permission to use Docker", "Allow"),
        docker.Access.RELOGIN: ("Almost done: log out and log back in to finish setup", "Log Out"),
    }

    def _update_setup_banner(self) -> None:
        self.access = docker.access_state()
        text = self.SETUP_TEXT.get(self.access)
        self.setup_banner.set_revealed(text is not None)
        if text:
            self.setup_banner.set_title(text[0])
            self.setup_banner.set_button_label(text[1])

    def _on_setup_button(self, _banner) -> None:
        if self.access == docker.Access.RELOGIN:
            Gio.Subprocess.new(["gnome-session-quit", "--logout"], Gio.SubprocessFlags.NONE)
            return
        if self.access == docker.Access.NO_GROUP:
            def done(res: Result) -> None:
                if not res.ok:
                    self.show_toast(res.message)
                self._update_setup_banner()
            run_in_background(docker.grant_access, done)

    # ------------------------------------------------------------- docker
    def _on_start_docker(self, *_args) -> None:
        self.banner.set_button_label("Starting…")

        def done(res: Result) -> None:
            self.banner.set_button_label("Start Docker")
            if not res.ok:
                self.show_toast(res.message)
            self.refresh()

        run_in_background(docker.ensure_running, done)

    def _on_docker_button(self, _button) -> None:
        if not self.docker_up:
            self._on_start_docker()
            return
        if any(row.running for row in self.rows.values()):
            self.show_toast("Stop all databases first")
            return
        self.docker_button.set_sensitive(False)

        def done(res: Result) -> None:
            self.docker_button.set_sensitive(True)
            if not res.ok:
                self.show_toast(res.message)
            self.refresh()

        run_in_background(docker.stop_daemon, done)

    # ------------------------------------------------------------ install
    def install(self, name: str, instance: Instance) -> None:
        self.config.instances[name] = instance
        self.config.save()
        self.rebuild_list()
        row = self.rows[name]
        row.set_busy("Preparing…")

        def progress(text: str) -> None:
            on_main_thread(lambda: row.set_busy(text))

        def work() -> Result:
            res = docker.ensure_running()
            if not res.ok:
                return res
            if not docker.has_image(instance):
                progress("Downloading…")
                res = docker.pull_image(instance, lambda line: progress("Downloading… " + line[-60:]))
                if not res.ok:
                    return Result(False, res.message or "Download failed")
            progress("Creating…")
            res = docker.create(name, instance)
            if not res.ok:
                return res
            if not port_is_free(instance.port):
                return Result(True, f"Installed, but port {instance.port} is busy, so it was not started")
            progress("Starting…")
            res = docker.start(name)
            if res.ok and instance.postgis:
                progress("Enabling PostGIS…")
                res = docker.create_postgis_extension(name)
            return res

        def done(res: Result) -> None:
            row.busy = False
            if not res.ok:
                self.config.instances.pop(name, None)
                self.config.save()
                self.rebuild_list()
                self.show_toast(res.message)
            else:
                title = ENGINES[instance.engine].title
                self.show_toast(res.message or f"{title} “{name}” is running")
            self.refresh()

        run_in_background(work, done)


MENU_XML = """
<interface>
  <menu id="primary-menu">
    <section>
      <item>
        <attribute name="label">_Keyboard Shortcuts</attribute>
        <attribute name="action">win.show-help-overlay</attribute>
      </item>
      <item>
        <attribute name="label">_About DB House</attribute>
        <attribute name="action">app.about</attribute>
      </item>
    </section>
  </menu>
</interface>
"""
