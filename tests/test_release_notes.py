from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import release
import release_notes


class NotesTests(unittest.TestCase):
    def test_select_one_version(self):
        source = '# History\n## 1.0.10\n- newer\n## 1.0.1\n- First\n  continued\n- Last\n## 1.0.0\n- older'
        self.assertEqual(release_notes.bullets('1.0.1', source), ['First continued', 'Last'])

    def test_reject_missing_duplicate_or_empty_notes(self):
        for source in ('', '## 1.2.3\n', '## 1.2.3\n- one\n## 1.2.3\n- two',
                       '## 1.2.3\nNo list'):
            with self.assertRaises(ValueError):
                release_notes.bullets('1.2.3', source)

    def test_release_and_appcast_render_same_changes(self):
        with patch.object(release_notes, 'bullets', return_value=['A & B', '⌘F <script>']):
            body = release_notes.github('1.2.3')
            html = release_notes.sparkle('1.2.3')
        self.assertIn('- A & B', body)
        self.assertIn('- ⌘F <script>', body)
        self.assertIn('<li>A &amp; B</li>', html)
        self.assertIn('⌘F &lt;script&gt;', html)
        metadata = dict(version='1.2.3', signature='test', length=1, minimum_os='15.7.9',
                        asset_url=release.ASSET_ROOT + 'v1.2.3/app.zip',
                        feed_url=release.FEED_URL, release_notes=html)
        feed = release.update_feed(b'<rss><channel/></rss>', metadata, 'v1.2.3')
        self.assertEqual(ET.fromstring(feed).findtext('./channel/item/description'), html)
