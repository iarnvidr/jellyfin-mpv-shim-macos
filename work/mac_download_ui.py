"""Download selection and management inside Jellyfin's existing browser window."""
from jellyfin_mpv_shim.mpvtk.widgets import (
    Button, Checkbox, Column, Dialog, Dropdown, Progress, Row, Text,
    TextBox, VScroll,
)
from jellyfin_mpv_shim.mpvtk_browser import theme
from jellyfin_mpv_shim.mpvtk_browser.components.chrome import wrap_row
from mac_downloads import ACTIVE, GB, LIMITS, VIDEO, Downloads, quality, sources, title, variant

PAGE = 30
VIEWS = ('All', 'Queue', 'Saved', 'Watched', 'Failed', 'By show')
SORT = ('Recent', 'Largest', 'Title')


def note(text, **kw):
    return Text(text, size='small', color=theme.SUBTLE_FG, **kw)


def button(key, label, action, enabled=True, **kw):
    return Button(label, id='offline-' + key, size='small', h=40, on_click=action,
                  disabled=not enabled, **kw)


def dropdown(key, labels, selected, change, **kw):
    return Dropdown('offline-' + key, labels, selected=selected, force=True,
                    on_select=lambda i, _: change(i), **kw)


def pages(rows, state, update):
    last = max(0, (len(rows)-1)//PAGE)
    page = min(last, state.get('page', 0))
    controls = []
    if last:
        controls.append(Row([
            button('prev', 'Previous', lambda: update(page=page-1), page > 0),
            note(f'{page+1} / {last+1}'),
            button('next', 'Next', lambda: update(page=page+1), page < last),
        ], gap=8, align='center'))
    return rows[page*PAGE:(page+1)*PAGE], controls


def open_picker(b, downloads, item):
    server = b.route.get('server') or b.server
    if not server or b._locked or not b.controller:
        return
    state = {'item': item}
    b._dl = state

    def close():
        b._dl = None
        b._close_dialog()

    def update(**changes):
        state.update(changes)
        b.invalidate()

    def ready(plan):
        if b._dl is not state:
            return
        candidates = [i for i in plan['items'] if i['Id'] not in plan['existing']]
        selected = {i['Id'] for i in candidates if item['Type'] in ('Episode', 'Movie')
                    or (item['Type'] == 'Season' and not (i.get('UserData') or {}).get('Played'))}
        update(plan=plan, selected=selected, choice=0, season=0)

    def failed(_exc):
        if b._dl is state:
            message = 'Could not load versions. Check your connection and try again.'
            if isinstance(_exc, ValueError) and str(_exc) in (
                    'Not enough storage', 'Downloading is disabled on this server', 'Account changed'):
                message = str(_exc)
            update(error=message, busy=False)

    def submit(choice):
        if state.get('busy') or b._dl is not state or b._locked:
            return
        selected = set(state['selected'])
        update(busy=True)
        def done(count):
            if b._dl is state:
                close()
            b.set_status(f'{count} queued. Open Downloads with ⌘D.' if count else
                         'Nothing added. Check Downloads with ⌘D.')
            b._refresh_downloaded()
        def work():
            if not b._actions.can_download(server):
                raise ValueError('Downloading is disabled on this server')
            return downloads.enqueue(state['plan'], selected, choice)
        b.run_async(work, done, b._epoch, on_error=failed)

    def dialog():
        width, height = b._size
        w = min(660, width-24)
        head = Text(item.get('Name') or 'Download', size='title', bold=True, tip=item.get('Name'))
        body = []
        footer = [button('cancel', 'Cancel', close)]
        if state.get('error'):
            body = [note(state['error'], wrap=True)]
            footer.append(button('retry', 'Try again', lambda: open_picker(b, downloads, item)))
        elif not state.get('plan'):
            body = [note('Checking available versions and storage…')]
        elif state.get('busy'):
            body = [note('Adding to the download queue…')]
            footer = [button('close', 'Close', close)]
        else:
            body, summary, choice, enabled = picker_rows(b, state, w-32, update)
            footer = [note(summary, flex=1, tip=summary), *footer,
                      button('add', 'Download', lambda: submit(choice), enabled)]
        height = max(54, min(height-144, 460, 92 + len(body)*52))
        return Dialog('offline-picker', Column([
            head, VScroll(Column(body, gap=8, align='stretch'), id='offline-options', h=height),
            Row(footer, gap=8, align='center')], w=w, pad=16, gap=10, align='stretch',
            bg=theme.PANEL_BG, radius=12, border=theme.BORDER), on_dismiss=close)

    b._show_dialog(dialog)
    b.run_async(lambda: downloads.plan(server, item), ready, b._epoch, on_error=failed)


def picker_rows(b, state, width, update):
    fmt = b._human_size
    plan, selected = state['plan'], state['selected']
    items = plan['items']
    single = plan['item']['Type'] in ('Episode', 'Movie')
    options = [('original', 'Original')]
    if single and items:
        versions = sources(items[0])
        options = [(v.get('Id') or 'original', ('Original · ' if n == 0 and quality(v) != 'Original' else '') +
                    quality(v) + (' · ' + fmt(v['Size']) if v.get('Size') else ''))
                   for n, v in enumerate(versions)]
    elif any(len(sources(i)) > 1 for i in items):
        options.extend([('smallest', 'Smallest available'), ('largest', 'Largest available')])
    choice = options[state['choice']][0]
    rows = [Row([Text('Quality', size='normal'),
                 dropdown('quality', [v for _, v in options], state['choice'],
                          lambda i: update(choice=i), flex=1, tip='Download quality')],
                gap=12, align='center') if len(options) > 1
            else note('Quality · ' + options[0][1] + ' (only version)' if single
                      else 'Quality · Original files from the server', wrap=True)]
    sizes = {i['Id']: variant(i, choice).get('Size') or 0 for i in items}
    amount = sum(sizes[key] for key in selected)
    unknown = sum(not sizes[key] for key in selected)
    rows.append(note(f'{fmt(plan["room"])} available for new downloads', wrap=True))
    if unknown:
        rows.append(note(f'{unknown} with unknown size. The total is an estimate.', wrap=True))
    if amount > plan['room']:
        rows.append(Text('Not enough space. Select fewer items or manage storage in Downloads.',
                         color=theme.FAV_RED, size='small', wrap=True))
    if not items:
        rows.append(note('No downloadable videos found.'))
    elif single and not selected:
        rows.append(note('Already saved or queued. Manage this copy in Downloads (⌘D).', wrap=True))
    elif not single:
        seasons = sorted({i['ParentIndexNumber'] for i in items if i.get('ParentIndexNumber') is not None})
        visible = items
        if len(seasons) > 1:
            rows.append(dropdown('season', ['All seasons'] + [f'Season {s}' for s in seasons],
                                 state['season'], lambda i: update(season=i, page=0), tip='Filter episodes'))
            if state['season']:
                visible = [i for i in items if i.get('ParentIndexNumber') == seasons[state['season']-1]]
        eligible = {i['Id'] for i in visible if i['Id'] not in plan['existing']}
        unwatched = {i['Id'] for i in visible if not (i.get('UserData') or {}).get('Played')} & eligible
        rows.append(wrap_row([
            button('all', 'Select all', lambda: update(selected=selected | eligible)),
            button('new', 'Unwatched', lambda: update(selected=(selected - eligible) | unwatched)),
            button('none', 'Clear', lambda: update(selected=selected - eligible)),
        ], width))
        other = len(selected - eligible)
        if other:
            rows.append(note(f'{other} selected in other seasons', wrap=True))
        visible, pager = pages(visible, state, update)
        rows.extend(pager)
        for i in visible:
            key = i['Id']
            existing = plan['existing'].get(key)
            meta = ('Saved' if existing['status'] == 'complete' else 'In Downloads') if existing else (
                fmt(sizes[key]) if sizes[key] else 'Size unknown')
            if (i.get('UserData') or {}).get('Played'):
                meta = 'Watched · ' + meta
            check = Checkbox(title(i), key in selected, id='offline-pick-' + key, tip=title(i),
                             disabled=bool(existing), flex=1, h=42,
                             on_toggle=lambda key=key: update(selected=selected ^ {key}))
            check.children[-1].flex = 1
            if width < 400:
                rows.extend([Row([check]), note(meta)])
            else:
                rows.append(Row([check, note(meta)], align='center', gap=6))
    summary = f'{len(selected)} · {fmt(amount)}' + (' +' if unknown else '')
    return rows, summary, choice, bool(selected) and amount <= plan['room']


def filtered(snapshot, state):
    view = state.get('view', 0)
    query = state.get('query', '').strip().casefold()
    rows = [r for r in snapshot['rows'] if query in r['title'].casefold() and
            (view == 0 or (view == 1 and r['status'] in ACTIVE)
             or (view == 2 and r['status'] == 'complete')
             or (view == 3 and r['status'] == 'complete' and r['watched'])
             or (view == 4 and r['status'] == 'error'))]
    ordering = state.get('sort', 0)
    rows.sort(key=(lambda r: -(r['key'][2] or 0), lambda r: -r['size'],
                   lambda r: r['title'].casefold())[ordering])
    if view == 1:
        rows.sort(key=lambda r: (r['status'] != 'downloading', r['key'][2] or 0)
                  if ordering == 0 else r['status'] != 'downloading')
    return rows


def refresh(b, route, downloads):
    state = route.setdefault('_offline_state', {})
    if state.get('loading') or b._locked:
        return
    state['loading'] = True

    def loaded(snapshot):
        state.update(snapshot=snapshot, error=False)

    def failed(_exc):
        state['error'] = True

    b.run_async(downloads.snapshot, loaded, b._epoch, on_error=failed,
                always=lambda: state.update(loading=False))


def manage(b, route, size, downloads, grouped):
    from mac_settings import open_settings
    state = route.setdefault('_offline_state', {})
    width = size[0] - 42  # padding and scroll bar
    fmt = b._human_size

    def update(**changes):
        if 'view' in changes or 'query' in changes:
            changes.update(page=0, selected=set())
        state.update(changes)
        b.invalidate()

    def reload():
        refresh(b, route, downloads)

    def configure(paused, limit):
        try:
            downloads.configure(paused, limit)
        except OSError:
            b.set_status('Could not save your download settings.')
        reload()
        b.invalidate()

    def act(entries, retry=False):
        if state.get('busy') or b._locked or not entries or b.route is not route:
            return

        def submit():
            if b._locked or b.route is not route or state.get('busy'):
                return
            update(busy=True)

            def done(count):
                update(selected=set())
                b.set_status(f'{count} of {len(entries)} ' + ('queued.' if retry else 'removed from this Mac.'))
                b._refresh_downloaded()
                reload()

            def failed(_exc):
                b.set_status('Could not update downloads. Refresh to check which copies remain.')
                reload()

            b.run_async(lambda: downloads.change(entries, retry), done, b._epoch,
                        on_error=failed, always=lambda: state.update(busy=False))

        if retry:
            submit()
            return
        subject = entries[0]['title'] if len(entries) == 1 else f'{len(entries)} items'
        amount = fmt(sum(r['done'] for r in entries))
        b._confirm(f'Remove {subject} from this Mac?', submit, title='Remove downloads',
                   yes='Remove', detail=f'This cancels selected transfers and removes local files ({amount}). '
                   'Your Jellyfin server keeps the originals.')

    if state.get('view') == VIEWS.index('By show'):
        return Column([button('overview', 'All downloads', lambda: update(view=0)),
                       grouped(b, route, size)], gap=8, align='stretch', flex=1)
    if state.get('error'):
        return wrap_row([note('Downloads unavailable. Check the storage folder.'),
                         button('refresh', 'Try again', reload)], width)
    snap = state.get('snapshot')
    if snap is None:
        reload()
        return b._busy()

    paused = downloads.paused or bool(downloads.blocked)
    limit = downloads.limit
    rows = [wrap_row([
        Text('Downloads', size='heading', bold=True),
        button('pause', 'Resume queue' if paused else 'Pause queue',
               lambda: configure(not paused, limit)),
        button('refresh', 'Refresh', reload),
    ], width)]
    if paused:
        rows.append(note(downloads.blocked or 'Queue paused. Resume to continue partial downloads.', wrap=True))
    saved = sum(r['status'] == 'complete' for r in snap['rows'])
    queued = sum(r['status'] in ACTIVE for r in snap['rows'])
    failed = sum(r['status'] == 'error' for r in snap['rows'])
    summary = f"{saved} saved · {queued} in queue"
    if failed:
        summary += f" · {failed} failed"
    rows.append(note(f"{summary} · {fmt(snap['used'])} on this Mac", wrap=True))
    if limit:
        rows.append(Progress(snap['used'] / (limit * GB), w=None))
    expanded = state.get('storage', False)
    rows.append(wrap_row([
        button('storage', 'Hide storage' if expanded else 'Storage' + (f' · {limit} GB' if limit else ''),
               lambda: update(storage=not expanded), tip='Space available and download limit'),
        button('folder', 'Download settings…', lambda: open_settings('downloads'),
               tip='Change the folder or automatic downloads'),
    ], width))
    if expanded:
        rows.append(wrap_row([
            Text('Storage limit', size='small'),
            dropdown('limit', [f'{n} GB' if n else 'No limit' for n in LIMITS], LIMITS.index(limit),
                     lambda i: configure(downloads.paused, LIMITS[i]), w=130, tip='Limit new media transfers'),
        ], width))
        rows.append(note(f"{fmt(snap['room'])} available after queued items · {fmt(snap['free'])} free on disk",
                         wrap=True))
        rows.append(note(str(snap['path']), tip=str(snap['path']), wrap=True))

    view = state.get('view', 0)
    rows.append(wrap_row([
        dropdown('view', VIEWS, view, lambda i: update(view=i), w=126, tip='Filter downloads'),
        dropdown('sort', SORT, state.get('sort', 0), lambda i: update(sort=i, page=0), w=126, tip='Sort downloads'),
        TextBox('offline-search', text=state.get('query', ''), placeholder='Search downloads',
                w=min(260, width), on_change=lambda s: update(query=s)),
    ], width))
    if view == 3:
        rows.append(note('Watched by at least one profile on this Mac.', wrap=True))

    matches = filtered(snap, state)
    selected = state.get('selected', set()) & {r['key'] for r in matches}
    chosen = [r for r in matches if r['key'] in selected]
    errors = [r for r in chosen if r['status'] == 'error']
    enabled = not state.get('busy')
    if matches:
        controls = [button('select', f'Select all ({len(matches)})',
                           lambda: update(selected={r['key'] for r in matches}))]
        if chosen:
            controls += [button('clear', 'Clear', lambda: update(selected=set())),
                         button('remove', f'Remove {len(chosen)} · {fmt(sum(r["done"] for r in chosen))}',
                                lambda: act(chosen), enabled)]
        if errors:
            controls.append(button('retry', f'Retry {len(errors)}', lambda: act(errors, True), enabled))
        rows.append(wrap_row(controls, width))
    else:
        rows.append(note('No matches.' if snap['rows'] else
                         'No downloads yet. Choose Download on a movie, show or episode to save it here.',
                         wrap=True))
    visible, pager = pages(matches, state, update)
    rows.extend(pager)
    for entry in visible:
        key, status = entry['key'], entry['status']
        suffix = key[1]
        active = status in ACTIVE
        label = {'complete': 'Saved', 'pending': 'Queued', 'error': 'Failed',
                 'downloading': 'Downloading'}.get(status, status)
        if active and paused:
            label = 'Paused'
        elif entry['waiting'] is not None:
            label = 'Sign in to resume'
        progress = fmt(entry['size']) if entry['size'] else 'Size unknown'
        if active or status == 'error':
            progress = fmt(entry['done']) + ' / ' + progress
        meta = ' · '.join([label, progress, entry['quality']] + (['Watched'] if entry['watched'] else []))
        actions = [button('delete-' + suffix, 'Cancel' if active else 'Remove',
                          lambda e=entry: act([e]), enabled)]
        if status == 'error':
            actions.insert(0, button('retry-' + suffix, 'Retry', lambda e=entry: act([e], True), enabled))
        check = Checkbox(entry['title'], key in selected, id='offline-check-' + suffix,
                         tip=entry['title'], flex=1, h=42,
                         on_toggle=lambda k=key: update(selected=selected ^ {k}))
        check.children[-1].flex = 1
        rows.append(Row([check] + (actions if width >= 480 else []), gap=8, align='center'))
        rows.append(note(meta, wrap=True))
        if active and entry['size']:
            rows.append(Progress(entry['done'] / entry['size'], w=None))
        if width < 480:
            rows.append(Row(actions, gap=8))
    return VScroll(Column(rows, pad=16, gap=8, align='stretch'), id='settings-downloads', flex=1,
                   on_scroll=lambda off, mx: b._on_scroll('settings-downloads', off, mx))


def install(browser, manager):
    downloads = Downloads(manager)
    downloads.hook_worker()
    original = browser._open_download
    grouped = browser._settings_downloads
    status = browser.set_download_status

    def choose(b, item):
        if item.get('Type') in VIDEO:
            return open_picker(b, downloads, item)
        return original(b, item)

    def poll(b, value):
        status(b, value)
        route = b.route
        if (route.get('kind') == 'settings' and route.get('_tab') == 'downloads'
                and route.get('_offline_state', {}).get('view') != VIEWS.index('By show')):
            refresh(b, route, downloads)

    browser._open_download = choose
    browser._settings_downloads = lambda b, route, size: manage(b, route, size, downloads, grouped)
    browser.set_download_status = poll
    return downloads
