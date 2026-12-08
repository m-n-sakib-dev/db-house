# DB House

**Local development databases on Linux, one click away.**

DB House is a small native app for running PostgreSQL, MySQL, MariaDB, Redis,
MongoDB and Elasticsearch on your machine. Pick a database and a version,
click **Install and Start**, and it is running. Nothing is downloaded until
you add it, and nothing runs until you start it.

## Features

- **Six databases:** PostgreSQL, MySQL, MariaDB, Redis, MongoDB, Elasticsearch
- **Any mix of versions:** run MySQL 5.7 and 8.4 side by side on different ports
- **One-click start and stop**, with a live status indicator
- **Change the port** at any time. Your data is kept.
- **Memory limit per database**, plus live memory usage for each database,
  the Docker engine and the app itself
- **Start on login:** choose which databases start when you log in. No window
  opens and nothing stays running except the databases.
- **Copy the connection URL** with one click
- **Lightweight:** about 75 MB of RAM while the window is open, 0 MB when it is closed

## Install

**Ubuntu 24.04 or newer, Debian 13 or newer**

1. Download `dbhouse_<version>_all.deb` from the
   [Releases page](https://github.com/m-n-sakib-dev/db-house/releases/latest).
2. Double-click it and click **Install**, or run:
   ```sh
   sudo apt install ./dbhouse_*_all.deb
   ```
   Docker and everything else DB House needs are installed automatically.
3. Open **DB House** from the app menu.
4. The first time, DB House asks for permission to use Docker. Click **Allow**,
   enter your password, then log out and log back in. That's all.

To uninstall: `sudo apt remove dbhouse`. Your databases and their data are kept.

### Other distributions (from source)

Requirements: Python 3.10+, GTK 4, libadwaita 1.5+, Docker.

| Distribution | Install the requirements |
|---|---|
| Fedora | `sudo dnf install python3-gobject gtk4 libadwaita moby-engine` |
| Arch | `sudo pacman -S python-gobject gtk4 libadwaita docker` |

```sh
git clone https://github.com/m-n-sakib-dev/db-house.git
cd db-house
./install.sh          # installs to ~/.local; remove with ./uninstall.sh
```

## Tip: no password prompt when starting Docker

If the Docker service is not running, DB House starts it and your system asks
for your password. To have Docker start automatically the first time it is
needed, without a password and without using memory before then, run:

```sh
sudo systemctl enable docker.socket
```

## Default credentials

| Database | Default port | User | Password |
|---|---|---|---|
| PostgreSQL | 5432 | `postgres` | `postgres` |
| MySQL | 3306 | `root` | `root` |
| MariaDB | 3307 | `root` | `root` |
| Redis | 6379 | — | none |
| MongoDB | 27017 | `root` | `root` |
| Elasticsearch | 9200 | — | security disabled |

You can set your own password when you add a database. Ports listen on
`127.0.0.1` only, so databases are not reachable from other machines.

## Where things are stored

| What | Where |
|---|---|
| Settings | `~/.config/dbhouse/config.json` |
| Database data | Docker volumes named `dbhouse-<name>-data` |
| Containers | Docker containers named `dbhouse-<name>` |

## Command line

```text
dbhouse               open the window
dbhouse --autostart   start the databases marked "Start on login", then exit
dbhouse --version     print the version
```

## Development

Run from the source tree without installing:

```sh
PYTHONPATH=src python3 -m dbhouse
```

Run the tests:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```

Build the `.deb` (output in `dist/`):

```sh
packaging/build-deb.sh
```

### Releasing

1. Bump `__version__` in `src/dbhouse/__init__.py`, and add the release to
   `CHANGELOG.md`, `packaging/debian/changelog` and `data/*.metainfo.xml`.
2. Commit, then tag and push: `git tag v0.2.0 && git push --tags`.
3. GitHub Actions runs the tests, builds the `.deb` and publishes it on the
   Releases page.

### Project layout

```text
src/dbhouse/
├── main.py          command-line entry point
├── engines.py       database catalog (add a new engine here)
├── docker.py        Docker CLI wrapper, no GUI code
├── config.py        settings and login autostart
├── utils.py         small helpers
└── ui/              GTK 4 / libadwaita interface
data/                desktop entry, AppStream metadata, icons
packaging/           .deb build script, Debian control files, man page
.github/workflows/   tests on every push; .deb release on every tag
tests/               unit tests
```

To add a database engine, add an `Engine` entry in
[`src/dbhouse/engines.py`](src/dbhouse/engines.py). The UI picks it up
automatically.

## License

DB House is released under the [MIT License](LICENSE).
Copyright (c) 2026 Md Nazmul Sakib.
