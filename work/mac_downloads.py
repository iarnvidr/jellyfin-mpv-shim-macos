"""Mac offline controls. Keep the upstream catalog, account routing and worker."""
import json
import os
from pathlib import Path
import re
import shutil
import threading

GB = 1_000_000_000
LIMITS = (0, 1, 2, 5, 10, 20, 50, 100, 200, 500)
VIDEO = ('Movie', 'Episode', 'Season', 'Series')
ACTIVE = ('pending', 'downloading')


def title(item):
    name = item.get('Name') or 'Untitled'
    if item.get('Type') == 'Episode':
        season = item.get('ParentIndexNumber')
        number = item.get('IndexNumber')
        if number is not None:
            return f'S{season if season is not None else "?"} E{number}  {name}'
    return name


def sources(item):
    """Offer the original and addressable local versions, never a streaming URL."""
    options = item.get('MediaSources') or [{}]
    result = [options[0]]
    for source in options[1:]:
        key = source.get('Id') or ''
        if (re.fullmatch(r'[a-fA-F0-9]{32}', key)
                and source.get('Protocol', 'File') == 'File'
                and not source.get('IsRemote') and source.get('Size', 0)
                and all(previous.get('Id') != key for previous in result)):
            result.append(source)
    return result


def variant(item, choice):
    options = sources(item)
    sized = [opt for opt in options if opt.get('Size')]
    if choice in ('smallest', 'largest') and sized:
        return (min if choice == 'smallest' else max)(sized, key=lambda opt: opt['Size'])
    return next((opt for opt in options if opt.get('Id') == choice), options[0])


def quality(source):
    stream = next((s for s in source.get('MediaStreams') or [] if s.get('Type') == 'Video'), {})
    height = stream.get('Height') or source.get('Height')
    return ' · '.join(str(x) for x in (f'{height}p' if height else None,
                      (stream.get('Codec') or '').upper(),
                      (source.get('Container') or '').split(',')[0].upper()) if x) or 'Original'


def prepare(item, choice):
    item = dict(item)
    item.pop('_mac_download_version', None)
    source = variant(item, choice)
    if not item.get('MediaSources') or source is item['MediaSources'][0]:
        return item
    # Keep the canonical episode ID for offline playback, progress and ownership.
    # The download endpoint itself takes the alternate file's Jellyfin ID.
    return dict(item, MediaSources=[source], _mac_download_version=source['Id'])


def size(row):
    return max(row.get('downloaded_bytes') or 0, row.get('size_bytes') or 0)


def reserved(rows):
    return sum(size(row) if row['status'] in ACTIVE else row.get('downloaded_bytes') or 0
               for row in rows)


def available(manager, cap):
    rows = manager.db.list(strict=True)
    used = sum(row.get('downloaded_bytes') or 0 for row in rows)
    free = shutil.disk_usage(manager.root).free
    budget = min(free + used, cap * GB) if cap else free + used
    return rows, free, max(0, budget - reserved(rows))


def row_key(row):
    return (row.get('content_server_id'), row['item_id'], row.get('added_at'))


class Downloads:
    def __init__(self, manager):
        self.manager = manager
        self.local = threading.local()
        self.lock = threading.RLock()
        self.paused = False
        self.limit = 0
        self.path = None
        self.blocked = None

    def load(self, path):
        self.path = Path(path).with_name('mac-downloads.json')
        if self.path.is_file():
            try:
                opts = json.loads(self.path.read_text())
                self.paused = opts['paused'] is True
                self.limit = int(opts['limit'])
                if self.limit not in LIMITS:
                    raise ValueError()
            except (OSError, KeyError, TypeError, ValueError):
                self.limit = 0
                self.paused = True
                self.blocked = 'Check your download limit before resuming.'

    def configure(self, paused, limit):
        if limit not in LIMITS:
            raise ValueError('Unknown storage limit')
        with self.lock:
            if self.path is None:
                raise OSError('No settings folder')
            tmp = self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(paused=paused, limit=limit)))
            os.replace(tmp, self.path)
            self.limit, self.paused = limit, paused
            self.blocked = None
            self.manager._wake.set()

    def plan(self, server, item):
        manager = self.manager
        client = manager.get_client(server)
        if not client or manager.db is None or manager._relocating:
            raise ValueError('Downloads unavailable')
        items = manager._expand(client.jellyfin, item['Id'], item['Type'])
        rows, free, room = available(manager, self.limit)
        existing = {row['item_id']: row for row in rows}
        unique = {i['Id']: i for i in items if i.get('Id') and i.get('Type') in ('Movie', 'Episode')
                  and not i.get('IsPlaceHolder') and i.get('LocationType') != 'Virtual'}
        return dict(items=list(unique.values()), existing=existing, room=room, free=free,
                    server=server, item=item, client=client)

    def enqueue(self, plan, selected, choice):
        manager = self.manager
        with self.lock:
            if manager._relocating or manager.get_client(plan['server']) is not plan['client']:
                raise ValueError('Account changed')
            rows, _, room = available(manager, self.limit)
            existing = {r['item_id'] for r in rows}
            picks = [prepare(i, choice) for i in plan['items']
                     if i['Id'] in selected and i['Id'] not in existing]
            if not picks:
                return 0
            if sum(variant(i, 'original').get('Size') or 0 for i in picks) > room:
                raise ValueError('Not enough storage')
            self.local.selection = picks
            try:
                item = plan['item']
                return manager.enqueue(plan['server'], item['Id'], item['Type'], include_watched=True)
            finally:
                del self.local.selection

    def snapshot(self):
        manager = self.manager
        if not manager.db or manager._relocating:
            raise ValueError('Downloads unavailable')
        rows, free, room = available(manager, self.limit)
        watched = {key[0] for key, data in manager.db.all_userdata().items() if data['played']}
        result = []
        for row in rows:
            try:
                source = json.loads(row.get('source_json') or '{}')
            except ValueError:
                source = {}
            name = title(dict(Name=row.get('name'), Type=row.get('type'),
                             ParentIndexNumber=row.get('parent_index'), IndexNumber=row.get('index_number')))
            if row.get('series_name'):
                name = row['series_name'] + ' · ' + name
            result.append(dict(key=row_key(row), title=name, size=size(row),
                               done=row.get('downloaded_bytes') or 0, status=row['status'],
                               watched=row['item_id'] in watched, quality=quality(source or {}),
                               waiting=manager.waiting_for(row) if row['status'] == 'pending' else None))
        return dict(rows=result, free=free, room=room, path=manager.root,
                    used=sum(r['done'] for r in result))

    def change(self, entries, retry=False):
        manager = self.manager
        changed = 0
        for entry in entries:
            if manager._relocating:
                break
            key = entry['key']
            row = manager.db.get(key[1])
            if not row or row_key(row) != key:
                continue
            if retry:
                if row['status'] != 'error' or key[1] in manager._active_ids():
                    continue
                manager._short_read_stalls.pop(key[1], None)
                manager.db.update(key[1], status='pending')
                changed += 1
            elif (row['status'] == entry['status'] or
                  (row['status'] in ACTIVE and entry['status'] in ACTIVE)):
                changed += bool(manager.delete(item_id=key[1]))
        if changed:
            self.blocked = None
            manager._wake.set()
            manager._notify_change()
        return changed

    def hook_worker(self):
        # Patch only this profile's manager. Automatic downloads keep their
        # normal expansion, account validation, watched rules and cleanup.
        from jellyfin_mpv_shim import conf
        from jellyfin_mpv_shim.sync.manager import _Stopped
        m = self.manager
        start, expand, next_row = m.start, m._expand, m._next_runnable
        download, stream, request = m._download, m._stream, m._stream_request
        sweep, playback = m._auto_after_sweep, m._playback_source

        def startup(*args, **kwargs):
            if conf.config_path:
                self.load(conf.config_path)
            return start(*args, **kwargs)

        def selection(*args, **kwargs):
            picks = getattr(self.local, 'selection', None)
            return picks if picks is not None else expand(*args, **kwargs)

        def runnable():
            if self.paused or self.blocked:
                return None
            return next_row()

        def auto(now, row, stopping=None):
            if self.paused or self.blocked:
                return None
            return sweep(now, row, stopping=stopping)

        def playback_source(client, iid, row):
            source = playback(client, iid, row)
            if (source and source.get('Id') != row.get('media_source_id')
                    and json.loads(row.get('item_json') or '{}').get('_mac_download_version')):
                return None  # Keep the selected version's manifest.
            return source

        def guarded(row, stopping=None, gen=None):
            self.local.row = row
            try:
                return download(row, stopping=lambda: self.paused or
                                (stopping() if stopping else m._stop), gen=gen)
            finally:
                del self.local.row

        def transfer(url, dest, item_id, name, expected, **kwargs):
            row = self.local.row
            item = json.loads(row.get('item_json') or '{}')
            alt = item.get('_mac_download_version')
            if alt:
                if alt != row['media_source_id'] or not re.fullmatch(r'[a-fA-F0-9]{32}', alt):
                    raise ValueError('Invalid alternate version')
                client = m._client_for_row(row)
                url = client.jellyfin.download_url(alt, include_apikey=False)
                kwargs['headers'] = m._headers_for(client, url)
            return stream(url, dest, item_id, name, expected, **kwargs)

        def bounded(url, tmp, iid, name, expected, resume, stopping=None, headers=None, on_headers=None):
            def check(response):
                offset = resume if response.get('Content-Range') else 0
                length = int(response.get('Content-Length') or 0)
                total = length + offset
                row = m.db.get(iid) or {}
                if expected and length and total != expected and json.loads(
                        row.get('item_json') or '{}').get('_mac_download_version'):
                    raise ValueError('Server returned a different version')
                used = m.db.total_size() - (row.get('downloaded_bytes') or 0)
                if self.limit and (not length or used + total > self.limit * GB):
                    self.blocked = ('Size unknown. Remove the limit to continue.' if not length
                                    else 'Storage limit reached. Free space or raise the limit.')
                    raise _Stopped()
                if length > shutil.disk_usage(m.root).free:
                    self.blocked = 'Disk full. Free space, then resume.'
                    raise _Stopped()
                if on_headers:
                    on_headers(response)
            try:
                return request(url, tmp, iid, name, expected, resume, stopping, headers, check)
            except _Stopped:
                # The worker normally checkpoints every 4 MiB. Count the last
                # partial block too when pausing, so disk usage stays accurate.
                if os.path.isfile(tmp):
                    m.db.update(iid, downloaded_bytes=os.path.getsize(tmp))
                raise

        m.start, m._expand, m._next_runnable = startup, selection, runnable
        m._auto_after_sweep, m._playback_source = auto, playback_source
        m._download, m._stream, m._stream_request = guarded, transfer, bounded
