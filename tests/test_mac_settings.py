import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
import threading
import time
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'work'))
import mac_settings


class NativeSettingsTests(unittest.TestCase):
    def setUp(self):
        self.values = dict(enabled=True, speed=1.0, choice='a', sync_path='/downloads', secret='token')
        self.cfg = SimpleNamespace(
            FORM_TABS=['general'], LABELED_ENUMS={'choice': [('A', 'a'), ('B', 'b')]},
            ENUMS={}, RESTART_REQUIRED={'speed'}, NOTES={'speed': 'Restart required'},
            sections=lambda tab: [('Player', list(self.values))],
            get_settings=lambda: self.values,
            settings_schema=lambda: {'enabled': 'bool', 'speed': 'float', 'choice': 'str', 'sync_path': 'str'},
            label_for=lambda key: key.title(), is_nullable=lambda key: key == 'speed',
            coerce=lambda kind, value: float(value) if kind == 'float' else value)
        self.browser = Mock()
        self.browser._config.return_value = self.cfg
        self.browser._set_setting.side_effect = self.values.__setitem__
        self.player = Mock()
        self.player.put_task.side_effect = lambda task: task()

    def save(self, key, value):
        return mac_settings.request('settings-set:' + json.dumps(dict(key=key, value=value)), self.browser, self.player)

    def test_schema_excludes_private_and_download_relocation_fields(self):
        model = mac_settings.snapshot(self.browser)
        fields = model['tabs'][0]['groups'][0]['fields']
        self.assertEqual([field['key'] for field in fields], ['enabled', 'speed', 'choice', 'sync_path'])
        self.assertEqual(fields[-1]['kind'], 'directory')
        self.assertNotIn('token', json.dumps(model))

    def test_categories_and_search_preserve_schema_and_skip_host_overrides(self):
        from jellyfin_mpv_shim.mpvtk_browser import config
        self.browser._config.return_value = config
        self.browser._dynamic_enum.return_value = None
        tabs = mac_settings.snapshot(self.browser)['tabs']
        categories = {tab['id']: [field['key'] for group in tab['groups'] for field in group['fields']]
                      for tab in tabs}
        self.assertIn('subtitle_size', categories['subtitles'])
        self.assertIn('sync_path', categories['downloads'])
        self.assertIn('audio_device', categories['audio'])
        self.assertIn('transcode_4k', categories['video'])
        all_keys = sum(categories.values(), [])
        self.assertEqual(len(set(all_keys)), len(all_keys))
        self.assertFalse({'allow_background', 'start_minimized', 'close_to_tray'} & set(all_keys))
        self.assertTrue(any(f['aliases'] for t in tabs for g in t['groups'] for f in g['fields']))
        for tab in tabs:
            for group in tab['groups']:
                for field in group['fields']:
                    self.assertTrue(field['note'], field['key'])
                    if field['kind'] in ('int', 'float') and not field['options']:
                        self.assertTrue(field['unit'], field['key'])
        self.assertFalse({'mpv_ext_path', 'mpv_ext_start_retries', 'enable_gui'} & set(all_keys))

    def test_units_do_not_change_storage_format(self):
        self.values.update(subtitle_size=100, sync_speed_time=1000, health_check_interval=300,
                           remote_kbps=10000, music_volume=100)
        self.cfg.settings_schema = lambda: {key: 'int' for key in self.values}
        self.cfg.coerce = lambda kind, value: int(value)
        self.cfg.is_nullable = lambda key: key == 'health_check_interval'
        fields = mac_settings.snapshot(self.browser)['tabs'][0]['groups'][0]['fields']
        units = {field['key']: field['unit'] for field in fields}
        self.assertEqual(units['subtitle_size'], '%')
        self.assertEqual(units['sync_speed_time'], 'ms')
        self.assertEqual(units['remote_kbps'], 'kbps')
        for key, value in [('sync_speed_time', '0'), ('health_check_interval', '0'),
                           ('music_volume', '201'), ('subtitle_size', '-1')]:
            self.assertFalse(self.save(key, value)['ok'])
        self.browser._set_setting.assert_not_called()
        self.assertTrue(self.save('health_check_interval', None)['ok'])
        self.assertTrue(self.save('remote_kbps', '7000')['ok'])
        self.assertEqual(self.values['remote_kbps'], 7000)

    def test_saves_use_existing_side_effect_handler_and_coercion(self):
        self.assertEqual(self.save('speed', '1.25'), {'ok': True, 'restart': True})
        self.browser._set_setting.assert_called_once_with('speed', 1.25)
        self.assertTrue(self.save('speed', None)['ok'])

    def test_retired_upstream_update_settings_are_hidden_and_rejected(self):
        self.values.update(check_updates=True, notify_updates='auto')
        schema = dict(self.cfg.settings_schema(), check_updates='bool', notify_updates='str')
        self.cfg.settings_schema = lambda: schema
        encoded = json.dumps(mac_settings.snapshot(self.browser))
        self.assertNotIn('check_updates', encoded)
        self.assertNotIn('notify_updates', encoded)
        self.assertFalse(self.save('check_updates', False)['ok'])

    def test_invalid_values_cannot_reach_save_handler(self):
        for key, value in [('secret', 'new'), ('sync_path', 'relative-path'), ('enabled', 'false'),
                           ('enabled', None), ('choice', 'unknown'), ('speed', 'nan'), ('speed', 'bad')]:
            with self.subTest(key=key, value=value):
                self.assertFalse(self.save(key, value)['ok'])
        self.browser._set_setting.assert_not_called()

    def test_download_move_runs_existing_relocator_and_rejects_parallel_moves(self):
        started, release = threading.Event(), threading.Event()
        def relocate(path):
            started.set()
            release.wait(3)
            return True, 'Downloads moved'
        self.cfg.relocate_downloads = Mock(side_effect=relocate)
        try:
            self.assertTrue(self.save('sync_path', '/new-downloads')['busy'])
            self.assertTrue(started.wait(1))
            self.assertFalse(self.save('sync_path', '/other-downloads')['ok'])
        finally:
            release.set()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            result = mac_settings.request('settings-relocation-state', self.browser, self.player)
            if not result.get('busy'):
                break
            time.sleep(.01)
        self.assertEqual(result, {'ok': True, 'busy': False, 'message': 'Downloads moved'})
        self.cfg.relocate_downloads.assert_called_once_with('/new-downloads')
        self.browser._set_setting.assert_not_called()
