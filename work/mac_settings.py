"""Schema-backed preferences for the AppKit Settings window."""
import json
import math
import os
import signal
import threading
from pathlib import Path
from mac_setting_help import HOST_MANAGED, advanced_group, describe

_relocation_lock = threading.Lock()
_relocation = None


_destination = None
_categories = {
    'general': 'General', 'browse': 'Library', 'downloads': 'Downloads',
    'playback': 'Playback', 'audio': 'Audio', 'subtitles': 'Subtitles',
    'video': 'Video', 'advanced': 'Advanced',
}


def open_settings(destination=None):
    global _destination
    pid = int(os.environ.get('JELLYFIN_PLAYER_HOST_PID', '0'))
    if pid > 1:
        _destination = destination
        os.kill(pid, signal.SIGURG)


def snapshot(browser):
    cfg = browser._config()
    values, schema = cfg.get_settings(), cfg.settings_schema()
    sections = {key: [] for key in _categories}
    advanced = {}
    for tab in cfg.FORM_TABS:
        for title, keys in cfg.sections(tab):
            fields = []
            for key in keys:
                # The host owns Sparkle and forces these startup options.
                if key not in schema or key in HOST_MANAGED:
                    continue
                options = cfg.LABELED_ENUMS.get(key)
                if not options and callable(getattr(browser, '_dynamic_enum', None)):
                    dynamic = browser._dynamic_enum(key)
                    if isinstance(dynamic, (list, tuple)):
                        options = dynamic
                if options is None and key in cfg.ENUMS:
                    options = [(str(value), value) for value in cfg.ENUMS[key]]
                if options and values.get(key) not in [option[1] for option in options]:
                    options = [*options, (str(values.get(key)), values.get(key))]
                old_title = cfg.label_for(key)
                label, unit, note = describe(key, old_title, cfg.NOTES.get(key, ''))
                default = getattr(type(getattr(cfg, 'settings', None)), key, None) if unit else None
                fields.append(dict(key=key, title=label, kind='directory' if key == 'sync_path' else schema[key],
                                   value=values.get(key), nullable=cfg.is_nullable(key),
                                   options=options or [], restart=key in cfg.RESTART_REQUIRED,
                                   note=note, unit=unit, default=default,
                                   aliases=old_title + ' ' + getattr(cfg, 'SEARCH_ALIASES', {}).get(key, ''),
                                   enabled=not (key == 'fullscreen' and values.get('browser_fullscreen'))))
            if fields:
                # Group names are translated. Route by stable schema keys.
                category = tab
                if title in getattr(cfg, 'ADVANCED_GROUPS', ()):
                    for field in fields:
                        advanced.setdefault(advanced_group(field['key']), []).append(field)
                    continue
                elif tab == 'browse' and 'sync_path' in keys:
                    groups = {'Storage': [], 'Automatic downloads': [], 'Cleanup': []}
                    for field in fields:
                        key = field['key']
                        if key in ('sync_path', 'prefer_downloaded'):
                            groups['Storage'].append(field)
                        elif key in ('auto_download_delete_watched', 'auto_download_keep_watched_hours',
                                    'auto_download_keep_days'):
                            groups['Cleanup'].append(field)
                        else:
                            groups['Automatic downloads'].append(field)
                    sections['downloads'].extend(dict(title=name, fields=rows)
                                                 for name, rows in groups.items() if rows)
                    continue
                elif tab == 'playback':
                    if 'audio_device' in keys:
                        category = 'audio'
                    elif 'subtitle_size' in keys:
                        category = 'subtitles'
                    elif 'deband' in keys or 'allow_transcode_to_h265' in keys:
                        category = 'video'
                sections.setdefault(category, []).append(dict(title=title, fields=fields))
    sections['advanced'] = [dict(title=name, fields=rows) for name, rows in advanced.items()]
    tabs = [dict(id=key, title=_categories.get(key, key.title()), groups=groups)
            for key, groups in sections.items() if groups]
    return dict(ok=True, tabs=tabs)


def request(command, browser, player):
    global _relocation, _destination
    if command == 'settings-relocation-state':
        with _relocation_lock:
            return dict(_relocation or {'ok': False, 'error': 'No download move is running.'})
    if command == 'settings-state':
        destination, _destination = _destination, None
        return dict(snapshot(browser), destination=destination)
    try:
        payload = json.loads(command.removeprefix('settings-set:'))
        key, value = payload['key'], payload['value']
        cfg = browser._config()
        allowed = {field['key']: field for tab in snapshot(browser)['tabs']
                   for group in tab['groups'] for field in group['fields']}
        field = allowed[key]
        if not field['enabled']:
            raise ValueError('Turn off browser fullscreen before changing playback fullscreen.')
        if key == 'sync_path':
            if value is not None and (not isinstance(value, str) or not Path(value).is_absolute()):
                raise ValueError('Choose an absolute folder path.')
            with _relocation_lock:
                if _relocation and _relocation.get('busy'):
                    return dict(ok=False, error='A download move is already running.')
                _relocation = dict(ok=True, busy=True)
            def move():
                global _relocation
                try:
                    ok, message = cfg.relocate_downloads(value)
                    result = dict(ok=ok, busy=False, message=message)
                except Exception as error:
                    result = dict(ok=False, busy=False, error=str(error))
                with _relocation_lock:
                    _relocation = result
            threading.Thread(target=move, name='native-download-relocation', daemon=True).start()
            return dict(ok=True, busy=True)
        if value is None:
            if not field['nullable']:
                raise ValueError('This setting cannot be empty.')
        else:
            if field['kind'] == 'bool' and not isinstance(value, bool):
                raise ValueError('Choose an enabled or disabled value.')
            try:
                value = cfg.coerce(field['kind'], value)
            except (TypeError, ValueError):
                if field['kind'] in ('int', 'float'):
                    raise ValueError('Enter a whole number.' if field['kind'] == 'int' else 'Enter a number.')
                raise
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError('Enter a finite number.')
            if field['unit']:
                positive = key in ('sync_speed_time', 'playback_timeout', 'health_check_interval',
                                   'photo_display_secs', 'reader_font_size', 'auto_download_interval_mins',
                                   'subtitle_size', 'local_kbps', 'remote_kbps', 'auto_download_next_up_limit')
                if key in ('music_volume', 'video_volume') and not 0 <= value <= 200:
                    raise ValueError('Enter a volume between 0 and 200 percent.')
                if positive and value <= 0:
                    raise ValueError('Enter a value greater than zero.')
                if value < 0 and key != 'auto_download_max_gb':
                    raise ValueError('Enter zero or a positive value.')
        if field['options'] and value not in [option[1] for option in field['options']]:
            raise ValueError('Choose a value from the list.')
    except (ValueError, TypeError, KeyError) as error:
        return dict(ok=False, error=str(error))
    completed, result = threading.Event(), {}

    def save():
        try:
            browser._set_setting(key, value)
            result.update(ok=cfg.get_settings().get(key) == value,
                          restart=field['restart'])
        except Exception as error:
            result.update(ok=False, error=str(error))
        finally:
            completed.set()
    player.put_task(save)
    if not completed.wait(2):
        return dict(ok=False, error='The player is busy. Check the saved value before retrying.')
    return result
