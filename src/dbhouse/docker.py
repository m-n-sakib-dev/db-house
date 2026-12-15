"""Thin wrapper around the Docker CLI. No GTK imports here, so it is usable headless."""
from __future__ import annotations

import getpass
import grp
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass

from dbhouse.config import Instance
from dbhouse.engines import ENGINES

LABEL = "dbhouse.managed=1"
PREFIX = "dbhouse-"


@dataclass
class Result:
    ok: bool
    message: str = ""


@dataclass
class ContainerInfo:
    id: str
    state: str  # running, exited, created, ...


def run(args: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except FileNotFoundError:
        return 127, f"{args[0]} is not installed"
    except subprocess.TimeoutExpired:
        return 124, f"{args[0]} timed out"


def container_name(name: str) -> str:
    return PREFIX + name


def volume_name(name: str) -> str:
    return container_name(name) + "-data"


# ---------------------------------------------------------------- daemon ---
def is_installed() -> bool:
    return shutil.which("docker") is not None


class Access:
    OK = "ok"                    # this session can use Docker
    NOT_INSTALLED = "not-installed"
    NO_GROUP = "no-group"        # the user is not in the docker group
    RELOGIN = "relogin"          # added to the group, but this session predates it


def access_state() -> str:
    if not is_installed():
        return Access.NOT_INSTALLED
    if os.geteuid() == 0:
        return Access.OK
    try:
        group = grp.getgrnam("docker")
    except KeyError:
        return Access.NOT_INSTALLED
    if group.gr_gid in os.getgroups():
        return Access.OK
    if getpass.getuser() in group.gr_mem:
        return Access.RELOGIN
    return Access.NO_GROUP


def grant_access() -> Result:
    """Add the current user to the docker group (asks for the password via polkit)."""
    rc, out = run(["pkexec", "usermod", "-aG", "docker", getpass.getuser()], 120)
    return Result(rc == 0, "" if rc == 0 else (out or "Cancelled"))


def is_running() -> bool:
    """Check the daemon via systemd so polling never triggers socket activation."""
    return run(["systemctl", "is-active", "--quiet", "docker.service"], 5)[0] == 0


def _ping() -> bool:
    return run(["docker", "info", "--format", "{{.ServerVersion}}"], 25)[0] == 0


def ensure_running() -> Result:
    access = access_state()
    if access == Access.NOT_INSTALLED:
        return Result(False, "Docker is not installed. Install it with: sudo apt install docker.io")
    if access == Access.NO_GROUP:
        return Result(False, "Allow DB House to use Docker first (see the bar at the top)")
    if access == Access.RELOGIN:
        return Result(False, "Log out and log back in to finish setup")
    if is_running():
        return Result(True)
    if _ping():  # docker.socket is enabled: connecting starts the daemon
        return Result(True)
    rc, out = run(["pkexec", "systemctl", "start", "docker.service"], 120)
    if rc != 0:
        return Result(False, "Could not start Docker: " + (out or "authentication was cancelled"))
    for _ in range(20):
        if _ping():
            return Result(True)
    return Result(False, "Docker did not start in time")


def stop_daemon() -> Result:
    rc, out = run(["pkexec", "systemctl", "stop", "docker.socket", "docker.service", "containerd.service"], 120)
    return Result(rc == 0, "" if rc == 0 else (out or "Cancelled"))


# ------------------------------------------------------------ containers ---
def list_containers() -> dict[str, ContainerInfo]:
    rc, out = run(["docker", "ps", "-a", "--no-trunc", "--filter", "label=" + LABEL,
                   "--format", "{{.Names}}\t{{.ID}}\t{{.State}}"], 15)
    result: dict[str, ContainerInfo] = {}
    if rc != 0:
        return result
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[0].startswith(PREFIX):
            result[parts[0][len(PREFIX):]] = ContainerInfo(parts[1], parts[2])
    return result


def image_ref(inst: Instance) -> str:
    e = ENGINES[inst.engine]
    if inst.postgis and e.postgis_image:
        return e.postgis_image(inst.version)
    return f"{e.image}:{inst.version}"


def has_image(inst: Instance) -> bool:
    return run(["docker", "image", "inspect", image_ref(inst)], 15)[0] == 0


def pull_image(inst: Instance, on_line=None) -> Result:
    p = subprocess.Popen(["docker", "pull", image_ref(inst)], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    last = ""
    assert p.stdout is not None
    for line in p.stdout:
        line = line.strip()
        if line:
            last = line
            if on_line:
                on_line(line)
    return Result(p.wait() == 0, last)


def create_args(name: str, inst: Instance) -> list[str]:
    e = ENGINES[inst.engine]
    args = ["docker", "create",
            "--name", container_name(name),
            "--label", LABEL,
            "--restart", "no",
            "-p", f"127.0.0.1:{inst.port}:{e.container_port}",
            "--memory", f"{inst.memory}m",
            "--memory-swap", f"{inst.memory * 2}m",
            "-v", f"{volume_name(name)}:{e.data_path(inst.version)}"]
    for key, value in e.env(inst.password).items():
        args += ["-e", f"{key}={value}"]
    args.append(image_ref(inst))
    args += e.command(inst.password)
    return args


def create(name: str, inst: Instance) -> Result:
    rc, out = run(create_args(name, inst), 60)
    return Result(rc == 0, out)


def start(name: str) -> Result:
    rc, out = run(["docker", "start", container_name(name)], 90)
    return Result(rc == 0, out)


def stop(name: str) -> Result:
    rc, out = run(["docker", "stop", container_name(name)], 90)
    return Result(rc == 0, out)


def remove(name: str, delete_data: bool) -> Result:
    run(["docker", "rm", "-f", container_name(name)], 60)
    if delete_data:
        rc, out = run(["docker", "volume", "rm", volume_name(name)], 60)
        if rc != 0 and "no such volume" not in out.lower():
            return Result(False, out)
    return Result(True)


def wait_for_postgres(name: str, timeout: int = 90) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        # TCP check: the temporary server used during first-time setup listens on the socket only.
        if run(["docker", "exec", container_name(name), "pg_isready", "-h", "127.0.0.1", "-U", "postgres"],
               10)[0] == 0:
            return True
        time.sleep(1)
    return False


def create_postgis_extension(name: str) -> Result:
    """Enable PostGIS in the ``postgres`` database and in template1 (so new databases get it too).

    New PostGIS containers do this on first start; this covers existing data switched to PostGIS.
    """
    if not wait_for_postgres(name):
        return Result(False, "PostgreSQL did not become ready in time")
    for db in ("postgres", "template1"):
        rc, out = run(["docker", "exec", container_name(name), "psql", "-U", "postgres", "-d", db,
                       "-v", "ON_ERROR_STOP=1", "-c", "CREATE EXTENSION IF NOT EXISTS postgis;"], 60)
        if rc != 0:
            return Result(False, out or "Could not enable PostGIS")
    return Result(True)


def set_memory(name: str, memory_mb: int) -> Result:
    rc, out = run(["docker", "update", "--memory", f"{memory_mb}m",
                   "--memory-swap", f"{memory_mb * 2}m", container_name(name)], 30)
    return Result(rc == 0, out)


# ---------------------------------------------------------------- memory ---
def _cgroup_memory(path: str) -> int | None:
    """memory.current minus reclaimable file cache (what `docker stats` reports)."""
    try:
        with open(f"{path}/memory.current") as f:
            current = int(f.read())
        inactive = 0
        with open(f"{path}/memory.stat") as f:
            for line in f:
                if line.startswith("inactive_file "):
                    inactive = int(line.split()[1])
                    break
        return max(current - inactive, 0)
    except (OSError, ValueError):
        return None


def _stats_fallback() -> dict[str, int]:
    rc, out = run(["docker", "stats", "--no-stream", "--no-trunc",
                   "--format", "{{.ID}}\t{{.MemUsage}}"], 20)
    units = {"B": 1, "KiB": 1024, "MiB": 1024 ** 2, "GiB": 1024 ** 3,
             "kB": 1000, "MB": 1000 ** 2, "GB": 1000 ** 3}
    result: dict[str, int] = {}
    if rc == 0:
        for line in out.splitlines():
            m = re.match(r"(\S+)\t([\d.]+)(\w+)", line)
            if m and m.group(3) in units:
                result[m.group(1)] = int(float(m.group(2)) * units[m.group(3)])
    return result


def container_memory(containers: dict[str, ContainerInfo]) -> dict[str, int | None]:
    result: dict[str, int | None] = {}
    fallback: dict[str, int] | None = None
    for name, info in containers.items():
        if info.state != "running":
            continue
        mem = None
        for path in (f"/sys/fs/cgroup/system.slice/docker-{info.id}.scope", f"/sys/fs/cgroup/docker/{info.id}"):
            mem = _cgroup_memory(path)
            if mem is not None:
                break
        if mem is None:
            if fallback is None:
                fallback = _stats_fallback()
            mem = fallback.get(info.id)
        result[name] = mem
    return result


def daemon_memory() -> int:
    return sum(_cgroup_memory(f"/sys/fs/cgroup/system.slice/{svc}") or 0
               for svc in ("docker.service", "containerd.service"))
