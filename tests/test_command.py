import unittest
from unittest import mock
from io import StringIO

import command


class FakeCommands(command.Command):
    def __init__(self, *args, **kwargs):
        self.NAME = "fake-cmd"

        super().__init__(*args, **kwargs)

    def _Options(self, p):
        p.add_option("-a", "--aaa", dest="aaa", default="aaa-default-value")
        p.add_option("-b", "--bbb", dest="bbb", default="bbb-default-value")
        p.add_option("-c", "--ccc", dest="ccc", default="ccc-default-value")

    def _AbandonedOptDests(self):
        return ("bbb",)


class CommandsTest(unittest.TestCase):
    def test_option_parserd(self):
        cmd = FakeCommands()
        cmd._optparse = cmd.OptionParser

        self.assertTrue(cmd._optparse.has_option("--aaa"))
        self.assertFalse(cmd._optparse.has_option("--bbb"))
        self.assertTrue(cmd._optparse.has_option("--ccc"))

        with self.assertRaises(SystemExit):
            cmd._optparse.parse_args(["--bbb=value-from-args"])

        with mock.patch("sys.stdout", new=StringIO()) as mock_stdout:
            cmd._optparse.print_help()
            stdout = mock_stdout.getvalue()
            self.assertTrue("--aaa" in stdout)
            self.assertTrue("--bbb" not in stdout)
            self.assertTrue("--ccc" in stdout)

    def test_set_default_value_for_abandoned_opts(self):
        cmd = FakeCommands()
        cmd._optparse = cmd.OptionParser

        opts, _ = cmd._optparse.parse_args(["--ccc=value-from-args"])
        self.assertEqual(opts.aaa, "aaa-default-value")
        # Even though deprecated, default value can still be taken out
        self.assertEqual(opts.bbb, "bbb-default-value")
        self.assertEqual(opts.ccc, "value-from-args")
