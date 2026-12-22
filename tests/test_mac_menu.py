from pathlib import Path
import sys
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'work'))
from mac_menu import NativeMenus
from local_compat import patch_title_header, install_navigation


def entries(model):
    for item in model:
        yield item
        yield from entries(item.get('items', []))


class NativeMenuTests(unittest.TestCase):
    def setUp(self):
        self.ui = Mock(_browser=object())
        self.engine = SimpleNamespace(fullscreen=False, mute=False, ontop=False, window_minimized=False)
        self.state = dict(has_media=True, queue=dict(has_prev=False, has_next=True),
                          audio=[dict(id=2, label='English Stereo', selected=True)],
                          subtitles=[dict(id=-1, label='None', selected=False),
                                     dict(id=4, label='Danish', selected=True)])
        self.pm = Mock(_player=self.engine, _play_epoch=7)
        self.pm._lock = threading.RLock()
        self.pm.osc_bridge.build_state.return_value = self.state
        self.pm.is_paused.return_value = False
        self.pm.get_volume.return_value = 98
        self.pm.put_task.side_effect = lambda task: task()
        self.updater = Mock()
        self.menu = NativeMenus(self.ui, self.pm, self.updater)

    def command(self, title):
        model = self.menu.model()
        return next(item['command'] for item in entries(model['menus'] + model['application'])
                    if item.get('title') == title)

    def test_browser_shortcuts_follow_renderer_and_respect_text_editing(self):
        self.engine.command = Mock(return_value=dict(home=True, back=True, search=True, focused=True))
        menu = {i.get('title'): i for i in entries(self.menu.model()['menus'])}
        self.assertEqual(menu['Forward']['key'], ']')
        self.assertFalse(menu['Forward']['enabled'])
        self.assertFalse(menu['Increase Volume']['enabled'])
        self.assertFalse(self.menu.request('nav-forward')['ok'])
        for label, key, name in [('Back', '[', 'back'), ('Home', 'h', 'home'),
                                 ('Find in Library…', 'f', 'search')]:
            self.assertEqual(menu[label]['key'], key)
            self.assertTrue(self.menu.request(menu[label]['command'])['ok'])
            self.engine.command.assert_called_with('script-message', 'jellyfin-navigate', name)
        self.engine.command.return_value = {}
        self.assertFalse(self.menu.request('nav-back')['ok'])

    def test_window_actions_in_full_screen(self):
        self.engine.fullscreen = True
        self.assertFalse(self.menu.request('zoom')['ok'])
        self.assertFalse(self.menu.request('minimize')['ok'])
        self.assertTrue(self.menu.request('fullscreen')['ok'])

    def test_return_to_library_distinguishes_video_from_background_audio(self):
        self.engine.command = Mock(return_value={'playback': True})
        command = self.command('Stop and Show Library')
        self.assertTrue(self.menu.request(command)['ok'])
        self.pm.stop_to_browser.assert_called_once()
        self.engine.command.return_value = {'playback': False}
        self.assertFalse(self.menu.request(command)['ok'])
        self.assertTrue(self.menu.request(self.command('Show Library'))['ok'])
        self.ui.activate.assert_called_once()
        self.pm.stop_to_browser.assert_called_once()

    def test_downloads_stays_in_library(self):
        self.engine.command = Mock(return_value={'playback': True})
        command = self.command('Downloads…')
        self.assertFalse(self.menu.request(command)['ok'])
        self.engine.command.return_value = {'playback': False}
        self.assertTrue(self.menu.request(command)['ok'])
        self.ui._open_settings.assert_called_once_with('downloads')
        self.pm.stop_to_browser.assert_not_called()

    def test_history_controls_use_real_layout_and_callbacks(self):
        from jellyfin_mpv_shim.mpvtk_browser import window_chrome as chrome
        from jellyfin_mpv_shim.mpvtk.layout import layout
        from unittest.mock import patch
        browser = Mock(_offline=False, controller=None, window_controls=False,
                       route={'kind': 'home'}, server=None, TITLE_MIN_W=120)
        browser._users.return_value = [{'name': 'Alice'}, {'name': 'Family profile'}]
        browser.source.servers.return_value = [{'name': 'Films', 'uuid': 'a'}, {'name': 'TV', 'uuid': 'b'}]
        browser._nav.forward = []
        with patch.object(chrome, 'chrome_bar', chrome.chrome_bar), patch.object(chrome, 'chrome', chrome.chrome):
            install_navigation(chrome)
            widths = (320, 375, 440, 640, 740, 879, 880, 1024, 1280)
            for width in widths:
                for back in (False, True):
                    browser._nav.can_go_back = back
                    browser._nav.can_go_forward = not back
                    bar = chrome.chrome(browser, width)
                    nodes, handlers = layout(bar, width, bar.h)
                    byid = {n.get('id'): n for n in nodes}
                    self.assertGreaterEqual(byid['nav-search']['w'], 84)
                    for name, enabled in [('nav-back', back), ('nav-forward', not back)]:
                        self.assertEqual(bool(byid[name].get('click')), enabled)
                        self.assertEqual(byid[name]['w'], 44)
                        if enabled:
                            handlers[name]['click']()
                    handlers['nav-downloads']['click']()
                    browser.open_settings.assert_called_with('downloads')
                    for key in ('nav-home', 'nav-settings', 'nav-downloads', 'nav-search', 'nav-search-go', 'nav-user', 'nav-server'):
                        self.assertLessEqual(byid[key]['x'] + byid[key]['w'], width)
                        self.assertGreater(byid[key]['w'], 0)
            self.assertEqual(browser.go_back.call_count, len(widths))
            self.assertEqual(browser.go_forward.call_count, len(widths))

    def test_tracks_keep_labels_selection_and_upstream_handlers(self):
        rows = list(entries(self.menu.model()['menus']))
        self.assertTrue(next(row for row in rows if row.get('title') == 'Danish')['checked'])
        self.assertEqual(self.menu.request(self.command('Danish')), {'ok': True})
        self.pm.osc_bridge.handle_action.assert_called_once_with(['set-sub', '4'])
        self.menu.request(self.command('English Stereo'))
        self.pm.osc_bridge.handle_action.assert_called_with(['set-audio', '2'])

    def test_commands_use_player_methods_and_preserve_syncplay_and_volume_limits(self):
        self.menu.request(self.command('Skip Forward 10 Seconds'))
        self.pm.seek.assert_called_once_with(10)
        self.menu.request(self.command('Increase Volume'))
        self.pm.set_volume.assert_called_once_with(103)
        self.menu.request(self.command('Enter Full Screen'))
        self.pm.set_fullscreen.assert_called_once_with(True, True)

    def test_disabled_and_stale_playback_commands_are_rejected(self):
        old = self.command('Danish')
        self.pm._play_epoch = 8
        self.assertEqual(self.menu.request(old), {'ok': False})
        self.assertEqual(self.menu.request('8:previous'), {'ok': False})
        self.state['has_media'] = False
        self.assertEqual(self.menu.request('8:set-sub:4'), {'ok': False})
        self.pm.put_task.assert_not_called()

    def test_browsing_disables_media_but_keeps_settings_and_updates(self):
        self.state['has_media'] = False
        rows = list(entries(self.menu.model()['menus']))
        self.assertFalse(next(row for row in rows if row.get('command') == '7:pause')['enabled'])
        self.menu.request('settings')
        self.ui._open_settings.assert_called_once_with('general')
        self.menu.request('updates')
        self.updater.assert_called_once_with()
        self.menu.request('show')
        self.ui.on_second_launch.assert_called_once_with()

    def test_playback_header_is_draggable_with_native_chrome_and_no_scrim(self):
        from jellyfin_mpv_shim.mpvtk.widgets import Row, Stack, Text, Button
        from jellyfin_mpv_shim.mpvtk.layout import layout
        header = Row([Text('Monk'), Button('Back', on_click=lambda: None)],
                     id='hud-topbar', w=800, h=80, window_drag=False)
        tree = Stack([header])
        patch_title_header(tree)
        nodes, _ = layout(tree, 800, 600)
        self.assertTrue(next(n for n in nodes if n['id'] == 'hud-topbar')['wdrag'])

    def test_loading_player_does_not_block_menu_polling_or_queue_stale_actions(self):
        locked, release = threading.Event(), threading.Event()
        def busy():
            with self.pm._lock:
                locked.set()
                release.wait(5)
        worker = threading.Thread(target=busy)
        worker.start()
        self.assertTrue(locked.wait(2))
        try:
            self.assertFalse(self.menu.model()['ready'])
            self.assertEqual(self.menu.request('settings'), {'ok': False})
            self.pm.put_task.assert_not_called()
        finally:
            release.set()
            worker.join(2)

    def test_track_action_cannot_cross_a_playback_change_while_queued(self):
        queued = []
        self.pm.put_task.side_effect = queued.append
        self.menu.request(self.command('Danish'))
        self.pm._play_epoch += 1
        queued.pop()()
        self.pm.osc_bridge.handle_action.assert_not_called()

    def test_close_stops_playback_and_closes_window_without_quitting(self):
        self.engine.command = Mock(return_value={})
        self.menu.request('close')
        self.pm.stop_for_window_close.assert_called_once_with()
        self.engine.command.assert_called_with('set_property', 'user-data/jellyfin-window-action', {'action': 'close'})
        self.ui._quit.assert_not_called()

    def test_editing_disables_seek_shortcuts_and_routes_undo(self):
        self.engine.command = Mock(return_value={'focused': True, 'undo': True, 'redo': False, 'selection': True})
        rows = list(entries(self.menu.model()['menus']))
        self.assertFalse(next(row for row in rows if row.get('title') == 'Skip Forward 10 Seconds')['enabled'])
        self.assertFalse(next(row for row in rows if row.get('title') == 'Redo')['enabled'])
        self.menu.request('edit-z')
        self.engine.command.assert_called_with('script-message', 'jellyfin-native-edit', 'UNDO')
        self.assertEqual(self.menu.request('edit-Z'), {'ok': False})

    def test_boost_preset_and_volume_keys_reach_200_with_a_normal_reset(self):
        self.pm.get_volume.return_value = 198
        self.menu.request('7:volume-up')
        self.pm.set_volume.assert_called_with(200)
        self.menu.request('7:volume-200')
        self.pm.set_volume.assert_called_with(200)
        self.pm.get_volume.return_value = 200
        rows = list(entries(self.menu.model()['menus']))
        self.assertTrue(next(row for row in rows if row.get('title') == '200%')['checked'])
        self.menu.request('7:volume-100')
        self.pm.set_volume.assert_called_with(100)

    def test_system_play_and_pause_are_explicit_and_seek_is_bounded(self):
        self.engine.duration = 120
        self.menu.request('7:system-play')
        self.pm.set_paused.assert_called_with(False)
        self.menu.request('7:system-pause')
        self.pm.set_paused.assert_called_with(True)
        self.assertTrue(self.menu.request('7:system-seek:35.5')['ok'])
        self.pm.seek.assert_called_once_with(35.5, absolute=True)
        for command in ('7:system-seek:nan', '7:system-seek:-1', '7:system-seek:121', '6:system-seek:30'):
            self.assertFalse(self.menu.request(command)['ok'])

    def test_queued_system_seek_cannot_cross_a_playback_change(self):
        self.engine.duration = 120
        queue = []
        self.pm.put_task.side_effect = queue.append
        self.assertTrue(self.menu.request('7:system-seek:30')['ok'])
        self.pm._play_epoch += 1
        queue.pop()()
        self.pm.seek.assert_not_called()


if __name__ == '__main__':
    unittest.main()
