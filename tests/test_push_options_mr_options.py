#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for _PushOptions.fetch_central_ci_project_mr_options method."""

import unittest
from manifest_xml import _PushOptions


class TestPushOptionsMrOptions(unittest.TestCase):
    """Test cases for _PushOptions.fetch_central_ci_project_mr_options."""

    def setUp(self):
        self.push_options = _PushOptions()

    def test_empty_options(self):
        """Empty list should return default structure with empty/None values."""
        self.push_options.central_ci_project = []
        expected = {
            "assignee_id": None,
            "title": None,
            "description": None,
            "labels": [],
            "squash": False,
        }
        self.assertEqual(self.push_options.fetch_central_ci_project_mr_options(), expected)

    def test_single_assign(self):
        """Parse assignee id option."""
        self.push_options.central_ci_project = ["merge_request.assign=root"]
        result = self.push_options.fetch_central_ci_project_mr_options()
        self.assertEqual(result["assignee_id"], "root")

    def test_title_and_description(self):
        """Parse title and description options."""
        self.push_options.central_ci_project = [
            "merge_request.title=My MR Title",
            "merge_request.description=Auto generated MR",
        ]
        result = self.push_options.fetch_central_ci_project_mr_options()
        self.assertEqual(result["title"], "My MR Title")
        self.assertEqual(result["description"], "Auto generated MR")

        self.push_options.central_ci_project = [
            "merge_request.title='My MR Title'",
            'merge_request.description="Auto generated MR"',
        ]
        result = self.push_options.fetch_central_ci_project_mr_options()
        self.assertEqual(result["title"], "My MR Title")
        self.assertEqual(result["description"], "Auto generated MR")

    def test_multiple_labels(self):
        """Parse multiple label options and aggregate into list."""
        self.push_options.central_ci_project = [
            "merge_request.label=l1",
            "merge_request.label=l2",
            "merge_request.label=l3",
        ]
        result = self.push_options.fetch_central_ci_project_mr_options()
        self.assertEqual(result["labels"], ["l1", "l2", "l3"])

    def test_mixed_options(self):
        """Parse mix of valid and invalid keys, invalid are ignored."""
        self.push_options.central_ci_project = [
            "merge_request.assign=bob",
            "merge_request.title=hello",
            "merge_request.description=desc",
            "merge_request.label=bug",
            "merge_request.unknown=value",
        ]
        expected = {
            "assignee_id": "bob",
            "title": "hello",
            "description": "desc",
            "labels": ["bug"],
            "squash": False,
        }
        self.assertEqual(self.push_options.fetch_central_ci_project_mr_options(), expected)

    def test_duplicate_keys(self):
        """Later options should override previous ones (except labels)."""
        self.push_options.central_ci_project = [
            "merge_request.assign=alice",
            "merge_request.assign=bob",
            "merge_request.label=p1",
            "merge_request.label=p2",
        ]
        result = self.push_options.fetch_central_ci_project_mr_options()
        self.assertEqual(result["assignee_id"], "bob")
        self.assertEqual(result["labels"], ["p1", "p2"])


if __name__ == "__main__":
    unittest.main()