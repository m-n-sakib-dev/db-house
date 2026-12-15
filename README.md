# DB House

**Local development databases on Linux, one click away.**

DB House is a lightweight desktop app for running PostgreSQL, MySQL, MariaDB,
Redis, MongoDB and Elasticsearch on your machine. Pick a database and a
version, click **Install and Start**, and it is running. Nothing is downloaded
until you add it, and nothing runs until you start it.

## Features

- **Six databases:** PostgreSQL, MySQL, MariaDB, Redis, MongoDB, Elasticsearch
- **Any mix of versions:** run MySQL 5.7 and 8.4 side by side on different ports
- **One-click start and stop**, with a live status indicator
- **PostGIS** for PostgreSQL: turn it on when you add the database, or click
  **Enable** on an existing one. Your data is kept.
- **Change the port** at any time. Your data is kept.
- **Memory limit per database**, plus live memory usage for each database,
  the Docker engine and the app itself
- **Start on login:** choose which databases start when you log in. No window
  opens and nothing stays running except the databases.
- **Copy the connection URL** with one click
- **Lightweight:** about 75 MB of RAM while the window is open, 0 MB when it is closed

## Install

Works on Ubuntu 24.04 or newer and Debian 13 or newer.

1. Download the latest `dbhouse_<version>_all.deb` from the
   [Releases page](https://github.com/m-n-sakib-dev/db-house/releases/latest).
2. Double-click the downloaded file and click **Install**.
   If it opens in another app instead, open a terminal in your Downloads
   folder and run `sudo apt install ./dbhouse_*_all.deb`.
3. Open **DB House** from the app menu.

Docker and everything else DB House needs are installed automatically.

## Getting started

1. **First launch:** DB House asks for permission to use Docker. Click
   **Allow**, enter your password, then log out and log back in. You only do
   this once.
2. **Add a database:** click **+**, choose the database and version, and click
   **Install and Start**. The first install downloads the database, so it can
   take a minute.
3. **Connect:** expand the database and click the copy button next to
   **Connection URL**. Paste it into your app or database client.
4. **Start and stop** with the button on each row. Closing the window does not
   stop your databases.
5. **Start on login:** turn it on for the databases you want ready every time
   you log in.

## Default credentials

| Database | Default port | User | Password |
|---|---|---|---|
| PostgreSQL | 5432 | `postgres` | `postgres` |
| MySQL | 3306 | `root` | `root` |
| MariaDB | 3307 | `root` | `root` |
| Redis | 6379 | — | none |
| MongoDB | 27017 | `root` | `root` |
| Elasticsearch | 9200 | — | security disabled |

You can set your own password when you add a database. Databases are only
reachable from your own computer, not from other machines on the network.

## Uninstall

Remove **DB House** from the App Center, or run `sudo apt remove dbhouse`.
Your databases and their data are kept.

## License

DB House is released under the [MIT License](LICENSE).
Copyright (c) 2026 Md Nazmul Sakib.
