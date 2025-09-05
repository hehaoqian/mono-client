#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Unit tests for _PushOptions.fetch_central_ci_project_variables method."""

import unittest
from manifest_xml import _PushOptions


class TestPushOptionsCiVariables(unittest.TestCase):
    """Test cases for _PushOptions.fetch_central_ci_project_variables method."""

    def setUp(self):
        """Set up test fixtures."""
        self.push_options = _PushOptions()

    def test_parse_single_variable_with_single_quotes(self):
        """Test parsing a single variable with single quotes."""
        self.push_options.central_ci_project = ["ci.variable='VAR1=value1'"]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {'VAR1': 'value1'}
        self.assertEqual(result, expected)

    def test_parse_single_variable_with_double_quotes(self):
        """Test parsing a single variable with double quotes."""
        self.push_options.central_ci_project = ['ci.variable="VAR2=value2"']
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {'VAR2': 'value2'}
        self.assertEqual(result, expected)

    def test_parse_single_variable_without_quotes(self):
        """Test parsing a single variable without quotes."""
        self.push_options.central_ci_project = ['ci.variable=VAR3=value3']
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {'VAR3': 'value3'}
        self.assertEqual(result, expected)

    def test_parse_multiple_variables(self):
        """Test parsing multiple variables."""
        self.push_options.central_ci_project = [
            "ci.variable='VAR1=value1'",
            'ci.variable="VAR2=value2"',
            'ci.variable=VAR3=value3'
        ]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {
            'VAR1': 'value1',
            'VAR2': 'value2',
            'VAR3': 'value3'
        }
        self.assertEqual(result, expected)

    def test_parse_variable_with_equals_in_value(self):
        """Test parsing a variable where the value contains equals signs."""
        self.push_options.central_ci_project = ["ci.variable='URL=https://example.com?param=value'"]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {'URL': 'https://example.com?param=value'}
        self.assertEqual(result, expected)

    def test_parse_mixed_options(self):
        """Test parsing options that include both ci.variable and other options."""
        self.push_options.central_ci_project = [
            'merge_request.create',
            "ci.variable='BUILD_TYPE=release'",
            'merge_request.target=main',
            'ci.variable="ENV=production"'
        ]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {
            'BUILD_TYPE': 'release',
            'ENV': 'production'
        }
        self.assertEqual(result, expected)

    def test_parse_empty_options(self):
        """Test parsing empty options list."""
        self.push_options.central_ci_project = []
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {}
        self.assertEqual(result, expected)

    def test_parse_no_ci_variables(self):
        """Test parsing options with no ci.variable entries."""
        self.push_options.central_ci_project = [
            'merge_request.create',
            'merge_request.target=main'
        ]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {}
        self.assertEqual(result, expected)

    def test_parse_malformed_ci_variable(self):
        """Test parsing malformed ci.variable options."""
        self.push_options.central_ci_project = [
            'ci.variable=',  # No variable definition
            'ci.variable=VAR_NO_VALUE',  # No equals sign
            "ci.variable='VALID_VAR=value'",  # Valid one
        ]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {'VALID_VAR': 'value'}
        self.assertEqual(result, expected)

    def test_parse_variable_with_spaces_in_value(self):
        """Test parsing a variable with spaces in the value."""
        self.push_options.central_ci_project = ["ci.variable='MESSAGE=Hello World with spaces'"]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {'MESSAGE': 'Hello World with spaces'}
        self.assertEqual(result, expected)

    def test_parse_variable_with_special_characters(self):
        """Test parsing variables with special characters in values."""
        self.push_options.central_ci_project = [
            "ci.variable='SPECIAL=@#$%^&*()'",
            'ci.variable="PATH=/usr/bin:/usr/local/bin"',
            "ci.variable='JSON={\"key\": \"value\"}'",
            "ci.variable='TEST_QUOTA1=\"hello world\"'",
            "ci.variable='TEST_QUOTA2=hello world'",
            'ci.variable=\'TEST_QUOTA3="hello world"\'',
        ]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {
            'SPECIAL': '@#$%^&*()',
            'PATH': '/usr/bin:/usr/local/bin',
            'JSON': '{"key": "value"}',
            'JSON': '{"key": "value"}',
            'TEST_QUOTA1': 'hello world',
            'TEST_QUOTA2': 'hello world',
            'TEST_QUOTA3': 'hello world',
        }
        self.assertEqual(result, expected)

    def test_parse_variable_with_empty_value(self):
        """Test parsing variables with empty values."""
        self.push_options.central_ci_project = [
            "ci.variable='EMPTY_VAR='",
            'ci.variable="ANOTHER_EMPTY="'
        ]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {
            'EMPTY_VAR': '',
            'ANOTHER_EMPTY': ''
        }
        self.assertEqual(result, expected)

    def test_parse_variable_with_duplicate_names(self):
        """Test parsing variables with duplicate names (last one wins)."""
        self.push_options.central_ci_project = [
            "ci.variable='VAR=first_value'",
            "ci.variable='VAR=second_value'"
        ]
        result = self.push_options.fetch_central_ci_project_variables()
        expected = {'VAR': 'second_value'}
        self.assertEqual(result, expected)


if __name__ == '__main__':
    unittest.main()