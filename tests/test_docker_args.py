import unittest

from dbhouse import docker
from dbhouse.config import Instance


class CreateArgsTest(unittest.TestCase):
    def test_postgres(self):
        args = docker.create_args("main", Instance("postgres", "17", 5433, 256, "secret"))
        self.assertEqual(args[:4], ["docker", "create", "--name", "dbhouse-main"])
        self.assertIn("127.0.0.1:5433:5432", args)
        self.assertIn("256m", args)
        self.assertIn("dbhouse-main-data:/var/lib/postgresql/data", args)
        self.assertIn("POSTGRES_PASSWORD=secret", args)
        self.assertIn(docker.LABEL, args)
        self.assertEqual(args[-1], "postgres:17")

    def test_redis_password_goes_to_command(self):
        args = docker.create_args("cache", Instance("redis", "7.4", 6380, 128, "pw"))
        image = args.index("redis:7.4")
        self.assertEqual(args[image + 1:], ["redis-server", "--appendonly", "yes", "--requirepass", "pw"])

    def test_ports_bind_to_localhost_only(self):
        args = docker.create_args("x", Instance("mysql", "8.4", 3306, 512, "root"))
        mapping = args[args.index("-p") + 1]
        self.assertTrue(mapping.startswith("127.0.0.1:"))


if __name__ == "__main__":
    unittest.main()
