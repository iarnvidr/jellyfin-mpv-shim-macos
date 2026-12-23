"""Mac integration kept outside the updateable upstream application."""
from pathlib import Path
import hashlib
from mac_volume import MAX_VOLUME, adjust_volume, patch_sliders


def patch_title_header(element):
    # Native window controls disable upstream CSD, but the hovering playback
    # header still needs a drag/double-click hit area, including no-scrim themes.
    if getattr(element, 'id', None) == 'hud-topbar':
        element.window_drag = True
    elif getattr(element, 'id', None) == 'hud-back':
        element.tip = 'Stop and return to library (⌘L)'
    elif getattr(element, 'id', None) == 'hud-fs':
        element.tip = 'Toggle full screen (⌃⌘F)'
    elif getattr(element, 'id', None) == 'hud-pp':
        icons = [getattr(child, 'name', '') for child in element.children]
        element.tip = 'Pause (Space)' if 'pause' in icons else 'Play (Space)'
    elif getattr(element, 'id', None) == 'hud-settings':
        element.tip = 'Playback settings'
    elif getattr(element, 'id', None) == 'hud-vol':
        element.tip = 'Volume'
    elif getattr(element, 'id', None) == 'hud-seek':
        element.tip = 'Playback position'
    for child in getattr(element, 'children', ()):
        patch_title_header(child)
    child = getattr(element, 'child', None)
    if child is not None:
        patch_title_header(child)


def chrome_height(width):
    return 120 if width < 880 else 60


def install_navigation(chrome):
    """Keep the upstream fit probe, themes, history stack and page callbacks."""
    original_bar = chrome.chrome_bar
    original_chrome = chrome.chrome

    def bar(browser, compact, **kwargs):
        result = original_bar(browser, compact, **kwargs)
        # Gradient themes wrap the row in a stack.
        row = result.children[-1] if isinstance(result, chrome.Stack) else result
        items = row.children
        if not items or items[0].id not in ('nav-back', 'nav-home'):
            return result
        if items[0].id == 'nav-back':
            items.pop(0)
        history = lambda x, y: chrome.open_history_menu(browser, x, y)

        def arrow(name, direction, label, action, enabled):
            return chrome.Button('', id='nav-' + name, icon='chevron_' + direction,
                                 icon_size=22, w=44, h=44, min_w=44, pad=10,
                                 disabled=not enabled, tip=label, on_click=action,
                                 on_context=history if enabled else None,
                                 **chrome.theme.chrome_button_style())

        items[:0] = [
            arrow('back', 'left', 'Back (⌘[)', browser.go_back, browser._nav.can_go_back),
            arrow('forward', 'right', 'Forward (⌘])', browser.go_forward, browser._nav.can_go_forward),
        ]
        settings_index = next((i for i, control in enumerate(items) if control.id == 'nav-settings'), len(items))
        items.insert(settings_index, chrome.Button(
            '' if compact else 'Downloads', id='nav-downloads', icon='file_download',
            tip='Downloads (⌘D)', on_click=lambda: browser.open_settings('downloads'),
            **chrome.theme.chrome_button_style()))
        for control in items:
            if compact and isinstance(control, chrome.Button) and control.id and control.id.startswith('nav-'):
                control.w = control.h = 44
            if control.id == 'nav-home':
                control.tip = 'Home (⇧⌘H)'
            elif control.id == 'nav-search':
                control.tip = 'Find in Library (⌘F)'
                control.min_w = 100
            elif control.id == 'nav-settings':
                control.tip = 'Settings (⌘,)'
        return result

    def responsive(browser, width):
        result = original_chrome(browser, width)
        row = result.children[-1] if isinstance(result, chrome.Stack) else result
        if chrome_height(width) == 60:
            if width < 1040:
                row.gap = 6
                for control in row.children:
                    if control.id in ('nav-server', 'nav-user'):
                        control.max_w = min(180, (width - 610) // 2)
            return result
        # Keep search usable with both the server and profile pickers visible.
        # Preserve the same widget instances, IDs and handlers across sizes.
        second = [c for c in row.children if c.id in
                  ('nav-server', 'nav-user', 'nav-search', 'nav-search-go')]
        row.children = [c for c in row.children if c not in second]
        row.gap = 4
        row.pad = (8, 8)
        if width < 440:
            row.children = [c for c in row.children if c.id]  # drop title and spacers
            if width < 350:
                row.gap = 1
                row.pad = (2, 8)
            row.justify = 'between'
        for control in second:
            if control.id == 'nav-search':
                control.w = None
                control.flex = 1
                control.min_w = 84
            elif control.id in ('nav-server', 'nav-user'):
                control.min_w = 64
                control.max_w = min(170, int(width * .24))
        lower = chrome.Row(second, pad=(8, 8), gap=6, align='center', h=60,
                           bg=chrome.theme.PANEL_BG)
        return chrome.Box([result, lower], h=120, align='stretch')

    chrome.chrome_bar = bar
    chrome.chrome = responsive


def patch_volume_persistence(player):
    # Upstream nests the _mpv_errors tuple inside an except tuple, raising
    # TypeError instead of handling the lost IPC connection.
    def maybe_save_volume(self):
        if self._video is None:
            return
        try:
            vol = int(self._player.volume)
        except player._mpv_errors + (TypeError,):
            return
        key = 'music_volume' if self._current_is_audio() else 'video_volume'
        if getattr(player.settings, key) != vol:
            setattr(player.settings, key, vol)
            player.settings.save()
    player.PlayerManager._maybe_save_volume = maybe_save_volume


def patch_renderer(text):
    replacements = [
        ("local ok, cur = pcall(mp.get_property_bool, 'window-maximized')\n            if ok then\n                pcall(mp.set_property_bool, 'window-maximized', not cur)\n            end",
         "mp.set_property_native('user-data/jellyfin-window-action', {action='zoom', request=tostring(mp.get_time())})"),
        ('function() state.mouse.down = true; on_rclick() end',
         'function() state.mouse.down = nil; if state.active and not state.phud.mode then state.mouse.down = true; on_rclick() end end'),
        ('if scale <= 0 then scale = 1 end', 'if scale <= 0 then return end'),
        ('if wprev then\n        local slot',
         'if wprev and (state.force_snap or state.snapped) then\n        local slot'),
        ('if node.snap and node.snap > 0 then\n        local n',
         'if state.force_snap and node.snap and node.snap > 0 then\n        local n'),
    ]
    for old, new in replacements:
        if old not in text:
            raise ValueError('The scrolling integration needs an update for this release.')
        text = text.replace(old, new, 1)
    sync = 'function state.wheel_sync()'
    if sync not in text or 'local function on_dbl()' not in text:
        raise ValueError('This release needs a newer native scrolling integration.')
    text = text.replace('    state.wheel_on = want\n',
                        "    state.wheel_on = want\n    mp.set_property_native('user-data/mpvtk-native-scroll', want)\n", 1)
    native = '''
mp.register_script_message('mpvtk-native-scroll', function(json)
    if not state.wheel_on then return end
    local event = utils.parse_json(json)
    if not event then return end
    on_mouse_move(event.x or 0, event.y or 0)
    -- AppKit has already applied the user's natural-scroll preference,
    -- trackpad response and momentum. Keep its pixel displacement exactly.
    if event.dy and event.dy ~= 0 then
        on_wheel(event.dy > 0 and 1 or -1, 'y', {scale=math.abs(event.dy) / WHEEL_STEP})
    end
    if event.dx and event.dx ~= 0 then
        on_wheel(event.dx > 0 and 1 or -1, 'x', {scale=math.abs(event.dx) / WHEEL_STEP})
    end
end)

'''
    text = text.replace('local function on_dbl()', native + 'local function on_dbl()', 1)
    return text + '\n' + Path(__file__).with_name('NativeControls.lua').read_text()


def verify(package):
    from jellyfin_mpv_shim.mpvtk_browser.app import MpvtkBrowser
    from jellyfin_mpv_shim.player_window import WindowMixin
    from jellyfin_mpv_shim.mpvtk_browser.settings.general import GeneralTabMixin
    from jellyfin_mpv_shim.update_check import UpdateChecker
    for cls, method in [(MpvtkBrowser, 'build'), (MpvtkBrowser, 'refresh_window_controls'),
                        (WindowMixin, 'window_chrome_state'),
                        (GeneralTabMixin, '_settings_form'), (UpdateChecker, '_check_updates')]:
        if not callable(getattr(cls, method, None)):
            raise ValueError('This release needs a newer Mac integration.')
    patch_renderer((package / 'mpvtk/renderer.lua').read_text())


def apply(resources, package):
    import mac_update
    import os
    import subprocess
    from jellyfin_mpv_shim import mpv_options, exit_watchdog
    from player_runtime import EngineLifetime
    lifetime = EngineLifetime()
    # Change the visible player title without changing upstream profile paths
    # or its client identity on existing Jellyfin servers.
    mpv_options.USER_APP_NAME = 'Jellyfin Player'
    original_popen = subprocess.Popen.__init__
    def popen(self, args, *positional, **keywords):
        if isinstance(args, (list, tuple)) and args and Path(str(args[0])).name == 'mpv':
            from player_runtime import player_environment
            import startup
            keywords['env'] = player_environment(args[0], resources, keywords.get('env') or os.environ)
            keywords['env']['JELLYFIN_PLAYER_REMEMBER_WINDOW'] = (
                '1' if mpv_options.settings.remember_window_size else '0')
            # The upstream default discards terminal output. Keep a bounded,
            # redacted tail, drained continuously, for startup failure reports.
            args = [*args, '--terminal=yes', '--title=Jellyfin Player', f'--volume-max={MAX_VOLUME}',
                    '--input-media-keys=no', '--keepaspect-window=no']
            if keywords['env'].get('JELLYFIN_PLAYER_HOSTED') == '1':
                # Match LSUIElement before AppKit activates. mpv otherwise
                # promotes itself to regular and competes with the Dock host.
                args.append('--macos-app-activation-policy=accessory')
            keywords.update(stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            lifetime.spawn(self, lambda: original_popen(self, args, *positional, **keywords))
            startup.record_engine(self)
            return
        original_popen(self, args, *positional, **keywords)
    subprocess.Popen.__init__ = popen
    import python_mpv_jsonipc
    original_process_init = python_mpv_jsonipc.MPVProcess.__init__
    def process_init(self, *args, **kwargs):
        try:
            original_process_init(self, *args, **kwargs)
        except python_mpv_jsonipc.MPVProcessError as error:
            import startup
            startup.ENGINE_FAILURE = str(error)
            raise
    python_mpv_jsonipc.MPVProcess.__init__ = process_init
    original_mpv_init = python_mpv_jsonipc.MPV.__init__
    def mpv_init(self, *args, **kwargs):
        # One process per construction. Upstream may retry once without OSC;
        # repeating the same killed executable five times obscures the cause.
        kwargs.update(start_retries=1, start_retry_delay_ms=0, diagnose_start_failures=False)
        original_mpv_init(self, *args, **kwargs)
        # PlayerManager constructs mpv while its module is being imported.
        # Patch the defined class at that point; importing player earlier would
        # initialize its singleton before main() loads the bundled engine path.
        import sys
        player = sys.modules.get('jellyfin_mpv_shim.player')
        if player is not None and hasattr(player, 'PlayerManager'):
            patch_volume_persistence(player)
    python_mpv_jsonipc.MPV.__init__ = mpv_init
    from jellyfin_mpv_shim import tray
    def start_tray(self):
        import logging
        self.available = False
        self.ready.set()
        logging.getLogger('tray').info('macOS uses the Jellyfin Player Dock icon. Reopen closed windows from the Dock.')
    tray.TrayManager.start = start_tray
    from jellyfin_mpv_shim import utils
    def get_resource(*parts):
        preferred = package.joinpath(*parts)
        return str(preferred if preferred.exists() else resources.joinpath('jellyfin_mpv_shim', *parts))
    utils.get_resource = get_resource
    verify(package)

    from jellyfin_mpv_shim.mpvtk import app as renderer_app
    from jellyfin_mpv_shim.mpvtk_browser.gateway.transport import TransportMixin
    TransportMixin.adjust_volume = adjust_volume
    original_layout = renderer_app.layout
    def accessible_layout(*args, **kwargs):
        patch_title_header(args[0] if args else kwargs['root'])
        nodes, handlers = original_layout(*args, **kwargs)
        patch_sliders(nodes)
        for node in nodes:
            if not node.get('click'):
                continue
            callback = handlers.get(node['id'], {}).get('click')
            # Poster captions are rasterized into an atlas. Their existing
            # item callbacks retain the metadata that supplies those captions.
            for value in getattr(callback, '__defaults__', ()) or ():
                if isinstance(value, dict) and value.get('Name'):
                    node['ax_label'] = value['Name']
                    break
            if not node.get('ax_label'):
                labels = [n.get('text', '') for n in nodes if n['t'] == 'text'
                          and n.get('sc') == node.get('sc')
                          and node['x'] <= n['x'] < node['x'] + node['w']
                          and node['y'] <= n['y'] < node['y'] + node['h']]
                node['ax_label'] = node.get('tip') or ' '.join(filter(None, labels))
        return nodes, handlers
    renderer_app.layout = accessible_layout
    text = patch_renderer((package / 'mpvtk/renderer.lua').read_text())
    cache = Path.home() / 'Library/Caches/Jellyfin MPV Shim/Mac'
    cache.mkdir(parents=True, exist_ok=True)
    renderer = cache / ('renderer-' + hashlib.sha256(text.encode()).hexdigest()[:16] + '.lua')
    if not renderer.exists():
        renderer.write_text(text)
    renderer_app._RENDERER = str(renderer)
    original_dispatch = renderer_app.MpvtkApp._dispatch
    def dispatch(self, event):
        if event.get('t') == 'mac-inset':
            self._mac_inset = event['pixels']
            self.invalidate()
            return
        return original_dispatch(self, event)
    renderer_app.MpvtkApp._dispatch = dispatch

    from jellyfin_mpv_shim.player_window import WindowMixin
    lifetime.install(exit_watchdog, WindowMixin)
    original_raise = WindowMixin.raise_window
    def raise_window(self):
        if lifetime.closing.is_set():
            return
        import time
        import uuid
        import startup
        original_raise(self)
        # AppKit hide (Command-H) is distinct from window minimization.
        request=uuid.uuid4().hex
        self._player.command('set_property','user-data/jellyfin-window-action',
                             {'action':'show','request':request})
        deadline=time.monotonic()+2
        ack=None
        while time.monotonic()<deadline:
            try:
                ack=self._player.command('get_property','user-data/jellyfin-window-ack')
                if isinstance(ack,dict) and ack.get('request')==request and ack.get('visible') is True:
                    startup.WINDOW_ACTIVATION=request
                    return
            except python_mpv_jsonipc.MPVError:
                pass
            time.sleep(.05)
        import logging
        logging.getLogger('window').warning('Native window activation was not confirmed: %s',ack)
        raise RuntimeError('The native player window did not acknowledge activation')
    WindowMixin.raise_window = raise_window
    from jellyfin_mpv_shim.mpvtk_browser import window_chrome
    install_navigation(window_chrome)
    from jellyfin_mpv_shim.mpvtk_browser.app import MpvtkBrowser
    from jellyfin_mpv_shim.sync.manager import syncManager
    from mac_download_ui import install as install_downloads
    install_downloads(MpvtkBrowser, syncManager)
    from jellyfin_mpv_shim.mpvtk_browser.settings import SettingsMixin
    original_settings = SettingsMixin.open_settings
    def open_settings(self, tab='general'):
        if tab in ('general', 'browse', 'playback'):
            from mac_settings import open_settings as native_settings
            native_settings(None if tab == 'general' else tab)
        else:
            original_settings(self, tab)
    SettingsMixin.open_settings = open_settings
    SettingsMixin.SETTINGS_TABS = ('home', 'servers', 'downloads', 'logs')
    original_page = SettingsMixin._render_settings
    def settings_page(self, route, size):
        if route.get('_tab') == 'downloads':
            return self._settings_downloads(route, size)
        return original_page(self, route, size)
    SettingsMixin._render_settings = settings_page
    from jellyfin_mpv_shim.mpvtk import Box, Column, Row, Text, Button, scaling
    original_build = MpvtkBrowser.build
    def build(self, size):
        inset = scaling.dip(getattr(self.app, '_mac_inset', 0))
        w, h = size
        self.CHROME_H = chrome_height(w)
        content = original_build(self, (w, max(1, h - inset)))
        return Column([Box(h=inset), content], w=w, h=h, align='stretch') if inset else content
    MpvtkBrowser.build = build

    from jellyfin_mpv_shim.mpvtk_browser.settings.general import GeneralTabMixin
    original_form = GeneralTabMixin._settings_form
    def form(self, route, size):
        content = original_form(self, route, size)
        if route.get('_tab', 'general') == 'general':
            bar = Row([Text('Jellyfin Player ' + mac_update.current_version()),
                       Button('Check for Updates…', id='mac-check-updates',
                              on_click=mac_update.show_updater)], gap=16, pad=12, h=64)
            return Column([bar, content], flex=1, align='stretch')
        return content
    GeneralTabMixin._settings_form = form

    from jellyfin_mpv_shim.mpvtk_browser import window_chrome
    original_banner = window_chrome.banner
    def banner(browser):
        tree = original_banner(browser)
        if tree is not None:
            for index, child in enumerate(getattr(tree, 'children', [])):
                if getattr(child, 'id', None) == 'banner-open':
                    tree.children[index] = Button('Install Update…', id='banner-open',
                                                  on_click=mac_update.show_updater)
        return tree
    window_chrome.banner = banner
    from jellyfin_mpv_shim.update_check import UpdateChecker
    def check_updates(self):
        return False
    UpdateChecker._check_updates = check_updates
    UpdateChecker.open = lambda self: mac_update.show_updater()
