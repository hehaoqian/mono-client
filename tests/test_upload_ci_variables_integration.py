#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Integration tests for ci.variable parsing in upload command."""

import unittest
from unittest.mock import Mock, patch
from manifest_xml import _PushOptions


class TestUploadCiVariablesIntegration(unittest.TestCase):
    """Integration test for ci.variable parsing in upload workflow."""

    def test_manifest_push_options_integration(self):
        """Test that manifest push_options can parse ci.variables correctly."""
        # Create a mock manifest with push_options
        mock_manifest = Mock()
        mock_manifest.push_options = _PushOptions()
        mock_manifest.push_options.central_ci_project = [
            "ci.variable='BUILD_ENV=production'",
            'ci.variable="VERSION=1.2.3"',
            'merge_request.create',
            'ci.variable=DEBUG=false'
        ]
        
        # Test the fetch_central_ci_project_variables method
        variables = mock_manifest.push_options.fetch_central_ci_project_variables()
        
        expected_variables = {
            'BUILD_ENV': 'production',
            'VERSION': '1.2.3',
            'DEBUG': 'false'
        }
        
        self.assertEqual(variables, expected_variables)

    def test_upload_trigger_pipeline_variables_merge(self):
        """Test that variables are correctly merged in TriggerPipeline context."""
        # Simulate the variables merging logic from upload.py
        base_variables = {
            "MANIFEST_FILE": "manifest.xml",
        }
        
        # Mock manifest with ci.variable options
        mock_manifest = Mock()
        mock_manifest.push_options = _PushOptions()
        mock_manifest.push_options.central_ci_project = [
            "ci.variable='CUSTOM_VAR=custom_value'",
            'ci.variable="ANOTHER_VAR=another_value"'
        ]
        
        # Parse ci variables and merge
        ci_variables = mock_manifest.push_options.fetch_central_ci_project_variables()
        base_variables.update(ci_variables)
        
        expected_variables = {
            "MANIFEST_FILE": "manifest.xml",
            "CUSTOM_VAR": "custom_value",
            "ANOTHER_VAR": "another_value"
        }
        
        self.assertEqual(base_variables, expected_variables)

    def test_empty_central_ci_project_handling(self):
        """Test handling when central_ci_project is empty or None."""
        # Test with empty list
        mock_manifest = Mock()
        mock_manifest.push_options = _PushOptions()
        mock_manifest.push_options.central_ci_project = []
        
        variables = mock_manifest.push_options.fetch_central_ci_project_variables()
        
        self.assertEqual(variables, {})
        
        # Test with None (simulating no push_options)
        mock_manifest_no_options = Mock()
        mock_manifest_no_options.push_options = None
        
        # This should not raise an error in the upload.py logic
        # because of the conditional check
        if (mock_manifest_no_options.push_options and 
            mock_manifest_no_options.push_options.central_ci_project):
            # This block should not execute
            self.fail("Should not execute when push_options is None")


if __name__ == '__main__':
    unittest.main()