"""Check Python syntax and the actual integration contract with pinned upstream."""
import ast
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
for directory in ('work', 'scripts'):
    for path in (ROOT / directory).glob('*.py'):
        ast.parse(path.read_text(), filename=str(path))
sys.path.insert(0, str(ROOT / 'work'))
import local_compat
import release_notes
release_notes.bullets((ROOT / 'VERSION').read_text().strip())
import jellyfin_mpv_shim

local_compat.verify(Path(jellyfin_mpv_shim.__file__).parent)
if sys.platform == 'darwin':
    import json
    import os
    import time
    import subprocess
    import tempfile
    from types import SimpleNamespace
    from jellyfin_mpv_shim.mpvtk_browser import config
    import mac_settings
    with tempfile.TemporaryDirectory() as directory:
        placement = Path(directory) / 'verify-placement'
        subprocess.run(['xcrun', 'clang', '-fobjc-arc', '-fblocks', ROOT / 'work/NativeScroll.m',
                        ROOT / 'tests/native/VerifyWindowPlacement.m', '-framework', 'Cocoa',
                        '-framework', 'MediaPlayer', '-o', placement], check=True)
        for enabled in ('1', '0'):
            subprocess.run([placement], check=True, timeout=10, env={
                **os.environ, 'JELLYFIN_PLAYER_MENU_LOCK': str(Path(directory) / 'instance.lock'),
                'JELLYFIN_PLAYER_REMEMBER_WINDOW': enabled})
        helper = Path(directory) / 'verify-core-exit'
        subprocess.run(['xcrun', 'clang', '-fobjc-arc', '-fblocks', ROOT / 'work/NativeScroll.m',
                        ROOT / 'tests/native/VerifyCoreExit.m', '-framework', 'Cocoa',
                        '-framework', 'MediaPlayer', '-o', helper], check=True)
        # stderr is shared with the child. EOF means both have exited.
        check = subprocess.run([helper], capture_output=True, text=True, timeout=10, check=True)
        if 'orphan survived' in check.stderr:
            raise RuntimeError('Playback helper survived the loss of its core')
        pid = int(check.stdout.strip())
        for _ in range(20):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(.05)
        else:
            raise RuntimeError('Playback helper still running after parent exit')
        binary = Path(directory) / 'verify-settings'
        subprocess.run(['xcrun', 'swiftc', ROOT / 'work/NativeSettings.swift',
                        ROOT / 'tests/native/VerifySettingsLayout.swift', '-o', binary], check=True)
        data = mac_settings.snapshot(SimpleNamespace(_config=lambda: config))
        subprocess.run([binary], input=json.dumps(data), text=True, check=True, timeout=60)
print('Python syntax and pinned upstream integration contract passed.')
