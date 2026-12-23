from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from types import SimpleNamespace
import subprocess
import threading

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'work'))
from player_runtime import EngineLifetime, player_environment
from startup import redact


class RuntimeIsolation(unittest.TestCase):
    def test_quit_blocks_reopen_but_normal_close_allows_it(self):
        state = EngineLifetime()
        browse = Mock()
        window = SimpleNamespace(set_browse_window=browse)
        watchdog = Mock()
        final = watchdog.set_final_action
        state.install(watchdog, window)
        window.set_browse_window('player', False)
        window.set_browse_window('player', True)
        self.assertEqual(browse.call_count, 2)
        watchdog.arm()
        window.set_browse_window('player', True)
        self.assertEqual(browse.call_count, 2)
        launch = Mock()
        with self.assertRaises(OSError):
            state.spawn(Mock(), launch)
        launch.assert_not_called()
        release = Mock()
        watchdog.set_final_action(release)
        final.call_args.args[0]()
        release.assert_called_once()

    def test_quit_reaps_only_live_children_including_in_flight_spawn(self):
        state = EngineLifetime()
        old, stuck, new = (Mock() for _ in range(3))
        for child in (old, stuck, new):
            child.poll.return_value = None
        state.spawn(old, Mock())
        state.spawn(stuck, Mock())
        old.poll.return_value = 0
        stuck.wait.side_effect = [subprocess.TimeoutExpired('mpv', 1), 0]
        started = threading.Event()
        def launch():
            started.set()
            state.closing.wait(2)
        thread = threading.Thread(target=state.spawn, args=(new, launch))
        thread.start()
        self.assertTrue(started.wait(2))
        state.reap()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        old.terminate.assert_not_called()
        stuck.terminate.assert_called_once()
        stuck.kill.assert_called_once()
        new.terminate.assert_called_once()
        new.kill.assert_not_called()
        state.reap()
        new.terminate.assert_called_once()

    def test_bundle_mode_and_drivers_override_inherited_homebrew_discovery(self):
        player=Path('/Applications/Jellyfin Player.app/Contents/Resources/mpv.app/Contents/MacOS/mpv')
        inherited={'HOME':'/Users/test','DYLD_LIBRARY_PATH':'/opt/homebrew/lib',
                   'DYLD_INSERT_LIBRARIES':'bad.dylib','VK_DRIVER_FILES':'bad.json',
                   'VK_ADD_DRIVER_FILES':'extra.json','VK_LAYER_PATH':'/opt/homebrew',
                   'MVK_CONFIG_DEBUG':'1','MPVBUNDLE':'false'}
        env=player_environment(player,Path('/app/Contents/Frameworks'),inherited)
        self.assertEqual(env['MPVBUNDLE'],'true')
        self.assertEqual(env['HOME'],inherited['HOME'])
        self.assertEqual(env['DYLD_INSERT_LIBRARIES'],'/app/Contents/Frameworks/native-scroll.dylib')
        self.assertEqual(env['VK_DRIVER_FILES'],str(player.parent.parent/'Resources/vulkan/icd.d/MoltenVK_icd.json'))
        for name in ('DYLD_LIBRARY_PATH','VK_ADD_DRIVER_FILES','VK_LAYER_PATH','MVK_CONFIG_DEBUG'):
            self.assertNotIn(name,env)
        self.assertEqual(inherited['MPVBUNDLE'],'false')

    def test_diagnostics_remove_server_urls_addresses_and_credentials(self):
        output=redact('failed http://private-server:8096/videos?token=secret 10.1.2.3:8096 AccessToken="abc" password=xyz Authorization: Bearer spaced-secret')
        for secret in ('private-server','10.1.2.3','abc','xyz','Bearer','spaced-secret','token=secret'):
            self.assertNotIn(secret,output)
