from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'work'))
from jellyfin_mpv_shim.mpvtk.layout import layout
from jellyfin_mpv_shim.mpvtk_browser.app import MpvtkBrowser
from jellyfin_mpv_shim.sync.manager import SyncManager, SyncDB, _Stopped
from mac_downloads import Downloads, GB, available, prepare, sources
from mac_download_ui import filtered, install


def episode(key, season, played=False):
    return dict(Type='Episode', ServerId='server', Id=key, Name='Episode ' + key,
                SeriesName='Show', ParentIndexNumber=season, IndexNumber=1,
                UserData=dict(Played=played), MediaSources=[
                    dict(Id=key, Container='mkv', Size=100, Height=1080),
                    dict(Id=key * 32, Container='mp4', Size=40, Height=720)])


class Browser:
    _locked = False
    _epoch = 1
    _size = (800, 600)
    _human_size = staticmethod(MpvtkBrowser._human_size)
    _show_dialog = MpvtkBrowser._show_dialog
    _close_dialog = MpvtkBrowser._close_dialog
    _open_download = MpvtkBrowser._open_download
    _settings_downloads = MpvtkBrowser._settings_downloads
    set_download_status = MpvtkBrowser.set_download_status
    _dl_status = None

    def __init__(self):
        self.route = dict(kind='settings', _tab='downloads', server='user')
        self.controller = Mock()
        self._actions = Mock()
        self._confirm = Mock()
        self._busy = Mock()
        self.set_status = Mock()
        self.invalidate = Mock()
        self._refresh_downloaded = Mock()

    def run_async(self, work, done, epoch, on_error=None, always=None):
        try:
            done(work())
        finally:
            if always:
                always()


class OfflineTests(unittest.TestCase):
    def setUp(self):
        actor = patch('jellyfin_mpv_shim.sync.manager._requested_user_id', return_value='me')
        actor.start()
        self.addCleanup(actor.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.m = SyncManager()
        self.m.root = str(self.root)
        self.db = self.m.db = SyncDB(str(self.root / 'test.db'))
        self.addCleanup(self.db.close)
        self.client = Mock()
        self.m.get_client = lambda _: self.client
        self.m.content_id_for = lambda _: 'server'
        self.m._library_id_for = Mock(return_value=None)
        self.episodes = [episode('a', 1), episode('b', 1, True), episode('c', 2)]
        self.api = self.client.jellyfin
        self.api.get_episodes.return_value = dict(Items=self.episodes)
        self.api.get_item.return_value = self.episodes[0]
        self.series = dict(Id='show', Name='Show', Type='Series')
        class TestBrowser(Browser):
            pass
        self.ui = TestBrowser()
        self.d = install(TestBrowser, self.m)
        self.d.load(self.root / 'conf.json')

    def queue(self, *ids):
        return self.d.enqueue(self.d.plan('user', self.series), ids, 'smallest')

    def test_select_and_reserve(self):
        self.d.configure(True, 1)
        self.assertEqual(self.queue('a', 'c'), 2)
        self.assertEqual(self.queue('a'), 0)
        self.assertEqual(self.db.get('a')['media_source_id'], 'a' * 32)
        self.assertEqual(self.db.get('a')['size_bytes'], 40)
        self.assertIsNone(self.db.get('b'))
        self.assertEqual(available(self.m, 1)[2], GB - 80)
        self.assertIsNone(self.m._next_runnable())
        self.assertEqual(len(self.m._expand(self.api, 'show', 'Series')), 3)
        fresh = Downloads(self.m)
        fresh.load(self.root / 'conf.json')
        self.assertTrue(fresh.paused)
        self.assertEqual(fresh.limit, 1)

    def test_selection_rechecks_account_and_capacity(self):
        plan = self.d.plan('user', self.series)
        self.episodes[0]['MediaSources'][0]['Size'] = GB + 1
        self.d.configure(False, 1)
        with self.assertRaisesRegex(ValueError, 'storage'):
            self.d.enqueue(plan, {'a'}, 'original')
        self.m.get_client = Mock(return_value=Mock())
        with self.assertRaisesRegex(ValueError, 'Account'):
            self.d.enqueue(plan, {'a'}, 'smallest')
        self.assertFalse(self.db.list())

    def test_unavailable_versions(self):
        item = self.episodes[0]
        item['MediaSources'][1]['IsRemote'] = True
        self.assertEqual(len(sources(item)), 1)
        self.assertEqual(prepare(item, 'smallest')['MediaSources'][0]['Size'], 100)
        self.assertEqual(prepare({'Id': 'a'}, 'original'), {'Id': 'a'})

    def test_worker_stops_before_writing_and_resumes(self):
        self.queue('a')
        self.d.configure(False, 1)
        self.m._client_for_row = Mock(return_value=self.client)
        self.m._headers_for = Mock(return_value={})
        for name in ('artwork', 'subs', 'trickplay', 'segments'):
            setattr(self.m, '_download_' + name, Mock())
        self.api.get_play_info.return_value = {'MediaSources': [dict(Id='wrong')]}
        self.api.download_url.side_effect = lambda key, **kw: 'https://example.invalid/' + key
        reply = MagicMock()
        reply.__enter__.return_value = reply
        reply.status_code = 200
        reply.headers = {}
        reply.iter_content.return_value = [b'x' * 40]
        with patch('jellyfin_mpv_shim.sync.manager.requests.get', return_value=reply) as get:
            self.m._download(self.db.get('a'))
            self.assertIn('unknown', self.d.blocked)
            self.assertEqual(self.db.get('a')['status'], 'pending')
            reply.iter_content.assert_not_called()
            self.d.configure(False, 1)
            reply.headers = {'Content-Length': '40'}
            self.m._download(self.db.get('a'))
            self.assertEqual(get.call_args.args[0], 'https://example.invalid/' + 'a' * 32)
        row = self.db.get('a')
        self.assertEqual(row['status'], 'complete')
        self.assertEqual(row['media_source_id'], 'a' * 32)
        self.assertEqual((self.root / row['file_path']).read_bytes(), b'x' * 40)

    def test_limit_counts_saved_and_partial_files(self):
        self.queue('a', 'b')
        self.db.update('a', status='complete', downloaded_bytes=GB - 30)
        self.db.update('b', downloaded_bytes=15)
        self.d.configure(False, 1)
        response = MagicMock()
        response.__enter__.return_value = response
        response.headers = {'Content-Length': '25', 'Content-Range': 'bytes 15-39/40'}
        with patch('jellyfin_mpv_shim.sync.manager.requests.get', return_value=response):
            with self.assertRaises(_Stopped):
                self.m._stream_request('unused', str(self.root / 'file.part'), 'b', 'B', 40, 15)
        self.assertIn('limit', self.d.blocked)
        self.assertFalse((self.root / 'file.part').exists())

    def test_retry_and_stale_removal(self):
        self.queue('a', 'b')
        self.db.update('b', status='error')
        snap = self.d.snapshot()
        self.assertEqual(len(filtered(snap, dict(view=1))), 1)
        self.assertEqual(len(filtered(snap, dict(view=4))), 1)
        self.assertEqual(self.d.change(snap['rows'], retry=True), 1)
        self.db.update('a', status='complete')
        self.assertEqual(self.d.change(snap['rows']), 0)
        self.assertEqual(self.db.get('b')['status'], 'pending')
        self.assertEqual(self.d.change(filtered(self.d.snapshot(), dict(view=1))), 1)
        self.assertIsNotNone(self.db.get('a'))

    def test_picker_actions_and_layout(self):
        self.ui._open_download(self.series)
        def picker():
            return layout(self.ui._dialog(), *self.ui._size)[1]
        for width in (320, 375, 640, 800):
            self.ui._size = (width, 480)
            nodes, _ = layout(self.ui._dialog(), width, 480)
            for node in nodes:
                if node.get('id', '').startswith('offline-'):
                    self.assertGreaterEqual(node['x'], 0)
                    self.assertLessEqual(node['x'] + node['w'], width)
        self.assertFalse(self.ui._dl['selected'])
        picker()['offline-season']['select'](1, 'Season 1')
        picker()['offline-new']['click']()
        self.assertEqual(self.ui._dl['selected'], {'a'})
        picker()['offline-pick-b']['click']()
        picker()['offline-quality']['select'](1, 'Smallest available')
        picker()['offline-add']['click']()
        self.assertEqual(self.db.get('b')['size_bytes'], 40)
        self.assertIsNone(self.db.get('c'))
        self.ui._open_download(self.episodes[0])
        self.assertFalse(self.ui._dl['selected'])
        self.assertNotIn('click', picker().get('offline-add', {}))

    def test_movie_and_season_defaults(self):
        movie = dict(self.episodes[0], Type='Movie')
        self.api.get_item.return_value = movie
        self.ui._open_download(movie)
        self.assertEqual(self.ui._dl['selected'], {'a'})
        actions = layout(self.ui._dialog(), 800, 600)[1]
        actions['offline-quality']['select'](1, '720p')
        layout(self.ui._dialog(), 800, 600)[1]['offline-add']['click']()
        self.assertEqual(self.db.get('a')['media_source_id'], 'a' * 32)
        self.api.get_item.return_value = dict(SeriesId='show')
        self.ui._open_download(dict(Type='Season', Id='season'))
        self.assertEqual(self.ui._dl['selected'], {'c'})

    def test_management_layout_and_confirm(self):
        self.queue('a', 'b')
        self.db.update('a', status='complete', downloaded_bytes=40)
        self.db.set_userdata('a', actor=('server', 'me'), played=True)
        self.ui.set_download_status('active')
        def screen(width=800):
            return layout(self.ui._settings_downloads(self.ui.route, (width, 600)), width, 600)[1]
        for width in (320, 480, 800):
            self.assertIn('offline-check-b', screen(width))
        self.assertNotIn('offline-limit', screen())
        screen()['offline-storage']['click']()
        screen()['offline-limit']['select'](3, '5 GB')
        self.assertEqual(self.d.limit, 5)
        with patch('mac_settings.open_settings') as settings:
            screen()['offline-folder']['click']()
            settings.assert_called_once_with('downloads')
        screen()['offline-pause']['click']()
        self.assertTrue(self.d.paused)
        screen()['offline-view']['select'](3, 'Watched')
        self.assertNotIn('offline-check-b', screen())
        screen()['offline-select']['click']()
        screen()['offline-remove']['click']()
        self.assertIsNotNone(self.db.get('a'))
        self.ui._confirm.call_args.args[1]()
        self.assertIsNone(self.db.get('a'))
        self.assertIsNotNone(self.db.get('b'))
