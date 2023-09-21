# Copyright (C) 2020 The Android Open Source Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# This file has been modified by Jihu GitLab.
# These modified lines (line number) are:
#
#     15 16 17 18 19 20 21 22 23 24
#     25 37 38 39 40 41 42 43 44 45
#     46 47 48 49 50 51 52 53 54 55
#     56 57 58 59 60 61 62 63 64 65
#     66 67 68 69 70 71 72 73 74
#
# These modified lines apply to the `JIHU_LICENSE` file in the current repository.

"""Unittests for the subcmds module (mostly __init__.py than subcommands)."""

import optparse
import unittest

import subcmds


class AllCommands(unittest.TestCase):
    """Check registered all_commands."""

    def test_all_commands(self):
        self.assertFalse(
            subcmds.SUB_COMMANDS_ALLOWLIST.intersection(
                subcmds.SUB_COMMANDS_BLOCKLIST
            ),
        )
        self.assertSetEqual(
            subcmds.SUB_COMMANDS_ALLOWLIST, set(subcmds.all_commands.keys())
        )
        self.assertListEqual(
            sorted(subcmds.all_commands.keys()),
            [
                "abandon",
                "branch",
                "branches",
                "checkout",
                "diff",
                "diffmanifests",
                "forall",
                "grep",
                "help",
                "info",
                "init",
                "list",
                "manifest",
                "overview",
                "prune",
                "rebase",
                "selfupdate",
                "smartsync",
                "stage",
                "start",
                "status",
                "sync",
                "upload",
                "version",
            ],
        )

    def test_naming(self):
        """Verify we don't add things that we shouldn't."""
        for cmd in subcmds.all_commands:
            # Reject filename suffixes like "help.py".
            self.assertNotIn(".", cmd)

            # Make sure all '_' were converted to '-'.
            self.assertNotIn("_", cmd)

            # Reject internal python paths like "__init__".
            self.assertFalse(cmd.startswith("__"))

    def test_help_desc_style(self):
        """Force some consistency in option descriptions.

        Python's optparse & argparse has a few default options like --help.
        Their option description text uses lowercase sentence fragments, so
        enforce our options follow the same style so UI is consistent.

        We enforce:
        * Text starts with lowercase.
        * Text doesn't end with period.
        """
        for name, cls in subcmds.all_commands.items():
            cmd = cls()
            parser = cmd.OptionParser
            for option in parser.option_list:
                if option.help == optparse.SUPPRESS_HELP:
                    continue

                c = option.help[0]
                self.assertEqual(
                    c.lower(),
                    c,
                    msg=f"subcmds/{name}.py: {option.get_opt_string()}: "
                    f'help text should start with lowercase: "{option.help}"',
                )

                self.assertNotEqual(
                    option.help[-1],
                    ".",
                    msg=f"subcmds/{name}.py: {option.get_opt_string()}: "
                    f'help text should not end in a period: "{option.help}"',
                )

    def test_cli_option_style(self):
        """Force some consistency in option flags."""
        for name, cls in subcmds.all_commands.items():
            cmd = cls()
            parser = cmd.OptionParser
            for option in parser.option_list:
                for opt in option._long_opts:
                    self.assertNotIn(
                        "_",
                        opt,
                        msg=f"subcmds/{name}.py: {opt}: only use dashes in "
                        "options, not underscores",
                    )
