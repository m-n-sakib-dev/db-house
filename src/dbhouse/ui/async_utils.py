"""Run blocking work (Docker calls) off the GTK main loop."""
from __future__ import annotations

import threading
from typing import Callable, TypeVar

from gi.repository import GLib

T = TypeVar("T")


def run_in_background(work: Callable[[], T], done: Callable[[T], None] | None = None) -> None:
    def worker() -> None:
        result = work()
        if done is not None:
            GLib.idle_add(lambda: (done(result), False)[1])

    threading.Thread(target=worker, daemon=True).start()


def on_main_thread(fn: Callable[[], None]) -> None:
    GLib.idle_add(lambda: (fn(), False)[1])
