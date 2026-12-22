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
    import subprocess
    import tempfile
    from types import SimpleNamespace
    from jellyfin_mpv_shim.mpvtk_browser import config
    import mac_settings
    with tempfile.TemporaryDirectory() as directory:
        binary = Path(directory) / 'verify-settings'
        subprocess.run(['xcrun', 'swiftc', ROOT / 'work/NativeSettings.swift',
                        ROOT / 'tests/native/VerifySettingsLayout.swift', '-o', binary], check=True)
        data = mac_settings.snapshot(SimpleNamespace(_config=lambda: config))
        subprocess.run([binary], input=json.dumps(data), text=True, check=True, timeout=60)
print('Python syntax and pinned upstream integration contract passed.')
