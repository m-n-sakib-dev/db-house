import unittest

from dbhouse.engines import ENGINE_KEYS, ENGINES


class EngineCatalogTest(unittest.TestCase):
    def test_every_engine_is_complete(self):
        for key in ENGINE_KEYS:
            e = ENGINES[key]
            with self.subTest(engine=key):
                self.assertEqual(e.key, key)
                self.assertTrue(e.versions)
                self.assertTrue(e.image)
                self.assertTrue(e.url_template)
                for v in e.versions:
                    self.assertTrue(e.data_path(v).startswith("/"))

    def test_default_ports_are_unique(self):
        ports = [ENGINES[k].default_port for k in ENGINE_KEYS]
        self.assertEqual(len(ports), len(set(ports)))

    def test_postgres_data_path_depends_on_version(self):
        pg = ENGINES["postgres"]
        self.assertEqual(pg.data_path("17"), "/var/lib/postgresql/data")
        self.assertEqual(pg.data_path("18"), "/var/lib/postgresql")

    def test_only_postgres_offers_postgis(self):
        self.assertEqual([k for k in ENGINE_KEYS if ENGINES[k].supports_postgis], ["postgres"])
        pg = ENGINES["postgres"]
        for v in pg.versions:
            self.assertEqual(pg.postgis_image(v), f"postgis/postgis:{v}-3.7")

    def test_connection_urls(self):
        self.assertEqual(ENGINES["postgres"].connection_url(5433, "pw"),
                         "postgresql://postgres:pw@127.0.0.1:5433/postgres")
        self.assertEqual(ENGINES["redis"].connection_url(6379, ""), "redis://127.0.0.1:6379")
        self.assertEqual(ENGINES["redis"].connection_url(6379, "s"), "redis://:s@127.0.0.1:6379")


if __name__ == "__main__":
    unittest.main()
