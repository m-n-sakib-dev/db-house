"""Command-line entry point.

  dbhouse               open the window
  dbhouse --autostart   start the databases marked "Start on login", then exit (no window)
  dbhouse --version
"""
from __future__ import annotations

import argparse
import os
import sys

from dbhouse import APP_NAME, __version__


def autostart() -> int:
    from dbhouse import docker
    from dbhouse.config import Config

    names = [n for n, i in Config().instances.items() if i.autostart]
    if not names:
        return 0
    res = docker.ensure_running()
    if not res.ok:
        print(res.message, file=sys.stderr)
        return 1
    status = 0
    for name in names:
        r = docker.start(name)
        if not r.ok:
            print(f"{name}: {r.message}", file=sys.stderr)
            status = 1
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dbhouse", description=f"{APP_NAME}: local databases made easy.")
    parser.add_argument("--autostart", action="store_true",
                        help='start databases marked "Start on login" and exit')
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    args, gtk_args = parser.parse_known_args(argv)

    if args.autostart:
        return autostart()

    # The software renderer uses about half the memory of the GL one; plenty for this UI.
    os.environ.setdefault("GSK_RENDERER", "cairo")
    from dbhouse.ui.application import Application
    return Application().run([sys.argv[0], *gtk_args])


if __name__ == "__main__":
    sys.exit(main())
