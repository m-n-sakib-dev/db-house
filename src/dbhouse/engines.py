"""Catalog of the database engines DB House can run.

Each engine maps to an official Docker image. To add an engine, add an
``Engine`` to ``ENGINES``; the UI picks it up automatically.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class Engine:
    key: str
    title: str
    image: str
    versions: list[str]          # first entry is the default
    default_port: int            # suggested host port
    container_port: int
    default_memory_mb: int
    data_path: Callable[[str], str]
    env: Callable[[str], dict[str, str]] = field(default=lambda pw: {})
    command: Callable[[str], list[str]] = field(default=lambda pw: [])
    default_password: str = ""
    supports_password: bool = True
    url_template: str = ""
    # Image to use instead of ``image`` when PostGIS is on (None: PostGIS not offered).
    postgis_image: Callable[[str], str] | None = None

    @property
    def supports_postgis(self) -> bool:
        return self.postgis_image is not None

    def connection_url(self, port: int, password: str) -> str:
        url = self.url_template.format(pw=password or self.default_password, port=port)
        return url.replace("redis://:@", "redis://")


def _major(version: str) -> int:
    return int(version.split(".")[0])


ENGINES: dict[str, Engine] = {e.key: e for e in [
    Engine(
        key="postgres", title="PostgreSQL", image="postgres",
        versions=["18", "19", "17", "16", "15"],
        default_port=5432, container_port=5432, default_memory_mb=512,
        # PostgreSQL 18+ images keep data one level up (PGDATA is versioned).
        data_path=lambda v: "/var/lib/postgresql" if _major(v) >= 18 else "/var/lib/postgresql/data",
        env=lambda pw: {"POSTGRES_PASSWORD": pw or "postgres"},
        default_password="postgres",
        url_template="postgresql://postgres:{pw}@127.0.0.1:{port}/postgres",
        # Same Debian base as the official image, so the data stays compatible.
        postgis_image=lambda v: f"postgis/postgis:{v}-3.7",
    ),
    Engine(
        key="mysql", title="MySQL", image="mysql",
        versions=["8.4", "9.7", "8.0", "5.7"],
        default_port=3306, container_port=3306, default_memory_mb=512,
        data_path=lambda v: "/var/lib/mysql",
        env=lambda pw: {"MYSQL_ROOT_PASSWORD": pw or "root", "MYSQL_ROOT_HOST": "%"},
        command=lambda pw: ["--performance-schema=OFF"],   # saves ~200 MB of RAM
        default_password="root",
        url_template="mysql://root:{pw}@127.0.0.1:{port}",
    ),
    Engine(
        key="mariadb", title="MariaDB", image="mariadb",
        versions=["11.8", "11.4", "10.11", "12.3"],
        default_port=3307, container_port=3306, default_memory_mb=512,
        data_path=lambda v: "/var/lib/mysql",
        env=lambda pw: {"MARIADB_ROOT_PASSWORD": pw or "root"},
        default_password="root",
        url_template="mysql://root:{pw}@127.0.0.1:{port}",
    ),
    Engine(
        key="redis", title="Redis", image="redis",
        versions=["8.12", "7.4"],
        default_port=6379, container_port=6379, default_memory_mb=128,
        data_path=lambda v: "/data",
        command=lambda pw: ["redis-server", "--appendonly", "yes"] + (["--requirepass", pw] if pw else []),
        url_template="redis://:{pw}@127.0.0.1:{port}",
    ),
    Engine(
        key="mongo", title="MongoDB", image="mongo",
        versions=["8.0", "9.0", "7.0"],
        default_port=27017, container_port=27017, default_memory_mb=512,
        data_path=lambda v: "/data/db",
        env=lambda pw: {"MONGO_INITDB_ROOT_USERNAME": "root", "MONGO_INITDB_ROOT_PASSWORD": pw or "root"},
        command=lambda pw: ["--wiredTigerCacheSizeGB", "0.25"],
        default_password="root",
        url_template="mongodb://root:{pw}@127.0.0.1:{port}/?authSource=admin",
    ),
    Engine(
        key="elasticsearch", title="Elasticsearch", image="elasticsearch",
        versions=["9.5.7", "8.19.26", "7.17.28"],
        default_port=9200, container_port=9200, default_memory_mb=1024,
        data_path=lambda v: "/usr/share/elasticsearch/data",
        env=lambda pw: {"discovery.type": "single-node", "xpack.security.enabled": "false",
                        "ES_JAVA_OPTS": "-Xms512m -Xmx512m"},
        supports_password=False,
        url_template="http://127.0.0.1:{port}",
    ),
]}

ENGINE_KEYS: list[str] = list(ENGINES)
