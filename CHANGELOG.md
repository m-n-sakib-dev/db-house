# Changelog

## 0.2.0 (2026-12-16)

- PostgreSQL: optional PostGIS. Turn it on when adding a database, or enable it on an
  existing one (the data is kept). Uses the `postgis/postgis` image and creates the
  `postgis` extension in the `postgres` database and in `template1`.

## 0.1.1 (2026-12-09)

- Fix a blank app icon right after installing the .deb on GNOME
- Ship PNG icons (32 to 512 px) next to the SVG icon
- install.sh no longer leaves an icon cache in ~/.local that hides the icon after uninstall.sh

## 0.1.0 (2026-12-09)

First release.

- Install, start, stop and remove PostgreSQL, MySQL, MariaDB, Redis, MongoDB and Elasticsearch
- Choose the version, port, password and memory limit for each database
- Live memory usage for each database, the Docker engine and the app
- Start selected databases on login
- Copy the connection URL
