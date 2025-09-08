"""Unittests for the manifest_xml.py module."""

import unittest

import manifest_xml
from tests import test_manifest_xml


def sort_attributes(manifest):
    """Helper to sort XML attributes for consistent testing."""
    return test_manifest_xml.sort_attributes(manifest)


class MrTitleSuffixElementTests(test_manifest_xml.ManifestParseTestCase):
    """Tests for <mr-title-suffix>."""

    def test_mr_title_suffix_basic(self):
        """Check basic _MrTitleSuffix functionality."""
        a = manifest_xml._MrTitleSuffix()
        a.central_ci_project = "central-suffix"
        a.business_projects = "business-suffix"
        
        b = manifest_xml._MrTitleSuffix()
        b.central_ci_project = "central-suffix"
        b.business_projects = "business-suffix"
        
        c = manifest_xml._MrTitleSuffix()
        c.central_ci_project = "different-suffix"
        c.business_projects = "different-suffix"
        
        # Test equality
        self.assertEqual(a, a)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertNotEqual(a, None)
        self.assertNotEqual(a, "not_mr_title_suffix")
        
        # Test inequality
        self.assertFalse(a != b)
        self.assertTrue(a != c)
        self.assertTrue(a != None)
        self.assertTrue(a != "not_mr_title_suffix")

    def test_mr_title_suffix_empty(self):
        """Check empty _MrTitleSuffix."""
        a = manifest_xml._MrTitleSuffix()
        b = manifest_xml._MrTitleSuffix()
        
        self.assertEqual(a, b)
        self.assertEqual(a.central_ci_project, "")
        self.assertEqual(a.business_projects, "")

    def test_mr_title_suffix_xml_parsing(self):
        """Check mr-title-suffix XML parsing."""
        manifest = self.getXmlManifest(
            '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
  <mr-title-suffix>
    <central-ci-project>[CI]</central-ci-project>
    <business-projects>[AUTO]</business-projects>
  </mr-title-suffix>
</manifest>
'''
        )
        
        mr_title_suffix = manifest.mr_title_suffix
        self.assertEqual(mr_title_suffix.central_ci_project, "[CI]")
        self.assertEqual(mr_title_suffix.business_projects, "[AUTO]")

    def test_mr_title_suffix_xml_parsing_empty(self):
        """Check mr-title-suffix XML parsing with empty elements."""
        manifest = self.getXmlManifest(
            '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
  <mr-title-suffix>
    <central-ci-project></central-ci-project>
    <business-projects></business-projects>
  </mr-title-suffix>
</manifest>
'''
        )
        
        mr_title_suffix = manifest.mr_title_suffix
        self.assertEqual(mr_title_suffix.central_ci_project, "")
        self.assertEqual(mr_title_suffix.business_projects, "")

    def test_mr_title_suffix_xml_parsing_whitespace_handling(self):
        """Check mr-title-suffix XML parsing handles whitespace correctly."""
        manifest = self.getXmlManifest(
            '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
  <mr-title-suffix>
    <central-ci-project>  [CI-SPACE] [CI-SPACE2] [CI-SPACE3]  </central-ci-project>
    <business-projects>\n  [AUTO-NEWLINE]  \n</business-projects>
  </mr-title-suffix>
</manifest>
'''
        )
        
        mr_title_suffix = manifest.mr_title_suffix
        self.assertEqual(mr_title_suffix.central_ci_project, "[CI-SPACE] [CI-SPACE2] [CI-SPACE3]")
        self.assertEqual(mr_title_suffix.business_projects, "[AUTO-NEWLINE]")

    def test_mr_title_suffix_xml_parsing_partial_sections(self):
        """Check mr-title-suffix XML parsing with only one section."""
        # Test with only central-ci-project
        manifest1 = self.getXmlManifest(
            '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
  <mr-title-suffix>
    <central-ci-project>[CI-ONLY]</central-ci-project>
  </mr-title-suffix>
</manifest>
'''
        )
        
        mr_title_suffix1 = manifest1.mr_title_suffix
        self.assertEqual(mr_title_suffix1.central_ci_project, "[CI-ONLY]")
        self.assertEqual(mr_title_suffix1.business_projects, "")
        
        # Test with only business-projects
        manifest2 = self.getXmlManifest(
            '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
  <mr-title-suffix>
    <business-projects>[AUTO-ONLY]</business-projects>
  </mr-title-suffix>
</manifest>
'''
        )
        
        mr_title_suffix2 = manifest2.mr_title_suffix
        self.assertEqual(mr_title_suffix2.central_ci_project, "")
        self.assertEqual(mr_title_suffix2.business_projects, "[AUTO-ONLY]")

    def test_mr_title_suffix_xml_parsing_no_mr_title_suffix(self):
        """Check manifest without mr-title-suffix element."""
        manifest = self.getXmlManifest(
            '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
</manifest>
'''
        )
        
        mr_title_suffix = manifest.mr_title_suffix
        self.assertEqual(mr_title_suffix.central_ci_project, "")
        self.assertEqual(mr_title_suffix.business_projects, "")

    def test_mr_title_suffix_toxml(self):
        """Check mr-title-suffix serialization to XML."""
        manifest = self.getXmlManifest(
            '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
  <mr-title-suffix>
    <central-ci-project>[CI-TEST]</central-ci-project>
    <business-projects>[AUTO-TEST]</business-projects>
  </mr-title-suffix>
</manifest>
'''
        )
        
        xml_output = sort_attributes(manifest.ToXml().toxml())
        self.assertIn('<mr-title-suffix>', xml_output)
        self.assertIn('<central-ci-project>[CI-TEST]</central-ci-project>', xml_output)
        self.assertIn('<business-projects>[AUTO-TEST]</business-projects>', xml_output)

    def test_mr_title_suffix_duplicate_error(self):
        """Check that duplicate mr-title-suffix elements raise an error."""
        with self.assertRaises(manifest_xml.ManifestParseError) as cm:
            manifest = self.getXmlManifest(
                '''
<manifest>
  <remote name="test-remote" fetch="http://localhost" />
  <default remote="test-remote" revision="refs/heads/main" />
  <mr-title-suffix>
    <central-ci-project>[CI-1]</central-ci-project>
  </mr-title-suffix>
  <mr-title-suffix>
    <central-ci-project>[CI-2]</central-ci-project>
  </mr-title-suffix>
</manifest>
'''
            )
            # Force parsing by calling ToXml()
            manifest.ToXml()
        self.assertIn('duplicate mr-title-suffix', str(cm.exception))


if __name__ == '__main__':
    unittest.main()