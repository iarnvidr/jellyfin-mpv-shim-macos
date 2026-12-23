"""Keep mpv's app identity and native driver discovery inside this bundle."""
from pathlib import Path
import subprocess
import threading
import time


class EngineLifetime:
    """Own only the playback children created by this core."""

    def __init__(self):
        self.closing = threading.Event()
        self._lock = threading.Lock()
        self._children = []

    def spawn(self, process, start):
        with self._lock:
            if self.closing.is_set():
                raise OSError('Jellyfin Player is quitting')
            start()
            self._children = [p for p in self._children if p.poll() is None]
            self._children.append(process)

    def reap(self):
        self.closing.set()
        with self._lock:
            children, self._children = self._children, []
        # Upstream already asked its current engine to quit. Catch any older
        # handle or concurrent launch that the player no longer references.
        deadline = time.monotonic() + 1.5
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=1)

    def install(self, watchdog, window):
        # arm() precedes player teardown. finish() uses os._exit, so ordinary
        # atexit handlers would never run, even on a normal Command-Q.
        arm, register = watchdog.arm, watchdog.set_final_action
        browse = window.set_browse_window

        def begin(*args, **kwargs):
            self.closing.set()
            return arm(*args, **kwargs)

        def final(action):
            def cleanup():
                try:
                    self.reap()
                finally:
                    action()
            return register(cleanup)

        def set_browse_window(player, enabled):
            if enabled and self.closing.is_set():
                return
            return browse(player, enabled)

        watchdog.arm = begin
        watchdog.set_final_action = final
        window.set_browse_window = set_browse_window


def player_environment(player, resources, inherited):
    # These are loader overrides, not playback preferences. Inheriting them can
    # inject a second MoltenVK or code from an unrelated Homebrew installation.
    env = {key: value for key, value in inherited.items()
           if not key.startswith(('DYLD_', 'VK_', 'MVK_'))}
    contents = Path(player).parent.parent
    icd = contents / 'Resources/vulkan/icd.d/MoltenVK_icd.json'
    env.update(MPVBUNDLE='true',
               VK_DRIVER_FILES=str(icd), VK_ICD_FILENAMES=str(icd),
               VK_LOADER_SEARCH_ONLY_IN_BUNDLE='1',
               DYLD_INSERT_LIBRARIES=str(Path(resources) / 'native-scroll.dylib'))
    return env
