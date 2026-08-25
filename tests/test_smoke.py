"""Smoke tests for the climber package."""

import unittest

import climber
from climber.cli import main


class TestPackage(unittest.TestCase):
    def test_version(self):
        self.assertTrue(climber.__version__)

    def test_cli_version(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)

    def test_cli_run_help(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["run", "--help"])
        self.assertEqual(ctx.exception.code, 0)

    def test_cli_demo_help(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["demo", "--help"])
        self.assertEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
