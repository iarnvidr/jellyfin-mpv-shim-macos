"""Mac presentation for the upstream schema. Values stay in the original units."""

# Options fixed by launch.py, the IPC adapter or Sparkle cannot be saved here.
HOST_MANAGED = {
    'check_updates', 'notify_updates', 'update_skip_version', 'close_to_tray',
    'allow_background', 'start_minimized', 'mpv_ext', 'mpv_ext_path', 'enable_gui',
    'mpv_ext_start_retries', 'mpv_ext_start_retry_delay_ms',
}

# Title, unit, guidance. The unit stays visible beside the editable value.
NUMBERS = {
    'library_image_cache_mb': ('Artwork memory cache', 'MB',
        'More memory keeps recently viewed covers ready as you browse. This does not limit offline movies.'),
    'scroll_wheel_pixels': ('Scroll distance per wheel step', 'px',
        'Larger numbers scroll farther. Grid views round the distance to fit whole rows.'),
    'reader_font_size': ('Book text size', 'px',
        'Text size before interface scaling. The reader’s A− and A+ buttons change this too.'),
    'auto_download_next_up_limit': ('Next Up items to check', 'items',
        'Checks this many suggestions. Only eligible episodes enter the queue.'),
    'auto_download_lookahead': ('Episodes to keep ahead', 'episodes',
        'Applies per followed show. Enter 0 to turn off this rule.'),
    'auto_download_max_gb': ('Automatic download limit', 'GiB',
        'Lowering this may remove older automatic copies. Enter 0 for no separate limit. '
        'The overall limit in Downloads still applies.'),
    'auto_download_interval_mins': ('Check for new episodes every', 'min',
        '60 minutes checks once an hour. Checks wait while the player is busy.'),
    'auto_download_keep_watched_hours': ('Keep watched episodes for', 'hours',
        'When cleanup is enabled, 24 keeps a watched copy for a day. Enter 0 to remove it at the next cleanup.'),
    'auto_download_keep_days': ('Remove unwatched copies after', 'days',
        'Counts from the download date. Enter 0 to keep unwatched copies without an age limit.'),
    'hud_hide_secs': ('Hide playback controls after', 'sec',
        'How long controls stay visible. Enter 0 to show them only while the pointer is over them.'),
    'local_kbps': ('Home network bitrate limit', 'kbps',
        'The high default allows almost any original file. Lower values can make Jellyfin convert the video.'),
    'remote_kbps': ('Remote streaming bitrate limit', 'kbps',
        '10,000 kbps equals 10 Mbps. Lower this if video stalls away from home. Picture quality may decrease.'),
    'playback_timeout': ('Wait for playback to start', 'sec',
        'How long to wait before giving up. Increase this if the server needs more time to prepare a video.'),
    'subtitle_size': ('Subtitle size', '%',
        '100 is the original size. Try 125 for larger text. Subtitles embedded in the picture cannot be resized.'),
    'connect_retry_mins': ('Retry connecting for', 'min',
        'If no server responds at startup, try again every 30 seconds for this long. Enter 0 to skip retries.'),
    'health_check_interval': ('Check server connections every', 'sec',
        '300 seconds is 5 minutes. Clear the field to turn off periodic connection checks.'),
    'idle_cmd_delay': ('Idle delay', 'sec',
        'How long the player must be inactive before idle actions run.'),
    'mpv_idle_quit_secs': ('Release the idle player after', 'sec',
        '300 seconds is 5 minutes. Applies when idle shutdown is enabled and no library window needs the player.'),
    'music_volume': ('Music volume', '%',
        '0 mutes music. 100 is the original level. Boosting above 100 can distort the sound.'),
    'video_volume': ('Video volume', '%',
        '0 mutes video. 100 is the original level. Boosting above 100 can distort the sound.'),
    'photo_display_secs': ('Show each photo for', 'sec',
        'How long each image stays on screen during a slideshow.'),
    'sync_attempts': ('Position correction attempts', 'tries',
        'How many times SyncPlay tries to jump to the group’s position before giving up.'),
    'sync_max_delay_skip': ('Jump to catch up after', 'ms',
        'When speed correction is unavailable, jump if the gap exceeds this much. 300 ms is 0.3 seconds.'),
    'sync_max_delay_speed': ('Adjust speed above', 'ms',
        'Ignore smaller timing differences during group playback. 50 ms is 0.05 seconds.'),
    'sync_method_thresh': ('Switch from speed changes to jumps', 'ms',
        'SyncPlay corrects smaller gaps by changing speed. For larger gaps it can jump ahead or back. 2,000 ms is 2 seconds.'),
    'sync_speed_attempts': ('Speed correction attempts', 'tries',
        'How many speed adjustments SyncPlay tries before switching to position jumps.'),
    'sync_speed_time': ('Speed adjustment duration', 'ms',
        '1,000 ms is 1 second. A longer correction changes playback speed more gently.'),
    'thumbnail_preferred_size': ('Preview image width', 'px',
        'Preferred width of timeline previews from the server. Larger images can take longer to load.'),
    'thumbnail_scale': ('Preview display scale', '×',
        '1 shows the original size. 1.5 makes previews 50% larger. Leave blank for automatic sizing.'),
    'auto_download_lookahead_min': ('Refill below', 'episodes',
        'When fewer than this many upcoming episodes remain, download up to the target below. '
        'Leave both fields blank to use Episodes to keep ahead.'),
    'auto_download_lookahead_max': ('Refill target', 'episodes',
        'Set both refill fields together. For example, refill below 2 and target 5 to replenish a batch at a time.'),
    'auto_download_max_per_pass': ('New downloads per check', 'items',
        'Maximum number added to the queue at once. Leave blank for 20.'),
}

# Non-numeric overrides for labels or explanations that are specific to the Mac.
HELP = {
    'input_gamepad': ('Game controller', 'Use a connected controller to browse the library and control playback.'),
    'scroll_mode': ('Library scrolling', 'Continuous follows your scrolling. Choose a row-based mode to keep posters aligned.'),
    'logo_legibility_live_tv': ('Live TV logo background', 'Choose a contrasting background if channel logos blend into the guide.'),
    'osc_style': ('Playback controls', 'Choose which controls appear over video. With controls off, use keyboard shortcuts or the menu bar.'),
    'thumbnail_enable': ('Show timeline previews', 'See a preview while dragging the timeline when Jellyfin provides preview images.'),
    'trickplay_fast_mode': ('Load previews ahead of time', 'Use more memory and bandwidth to display previews sooner when jumping around.'),
    'hwdec': ('Hardware video decoding', 'Use the graphics hardware to reduce processor load. Try turning this off if video flickers or freezes.'),
    'network_buffer': ('Buffer ahead', 'Read more video in advance to reduce interruptions on slow connections. Larger buffers use more memory.'),
    'audio_device': ('Sound output', 'Leave on Default to follow the Mac’s current output, or select a specific device.'),
    'language_preference': ('Audio and subtitle preference', 'Subbed keeps the original audio and adds subtitles. Dubbed prefers audio in your language.'),
    'deband': ('Smooth color gradients', 'Reduce visible stripes in skies and dark scenes. Stronger smoothing can soften fine details.'),
    'tone_mapping': ('HDR brightness mapping', 'Adjust how HDR video looks on a standard display. Has no effect when HDR passes through unchanged.'),
    'deinterlace_auto': ('Smooth interlaced video', 'Reduce comb-like edges on older TV recordings marked as interlaced.'),
    'headless': ('Cast-only mode', 'Hides the library and shows only media sent from another device. Leave off to browse on this Mac.'),
    'player_name': ('Device name', 'The name other Jellyfin devices see when choosing a player.'),
    'raise_mpv': ('Bring the player forward', 'Show the player in front of other apps when playback starts.'),
    'fullscreen': ('Start videos in full screen', 'Applies when starting video from a windowed library.'),
    'browser_fullscreen': ('Full-screen library', 'Open the library in full screen. This also controls how videos open.'),
    'remember_window_size': ('Remember window size and position',
                             'Reopen on the same display in the same place. Turn this off to start centered.'),
    'window_controls': ('Player window buttons', 'Show extra controls in the player toolbar alongside the Mac window controls.'),
    'window_controls_fullscreen': ('Window buttons in full screen', 'Keep the player’s window controls available in full screen.'),
    'hide_title_bar': ('Hide the title bar', 'Request a borderless player window. Use the Window menu for window actions.'),
    'display_mirror_summon': ('Show the library when casting', 'Bring up the library when another device asks this Mac to display a title.'),
    'detail_poster': ('Show posters on detail pages', 'Turn off to leave more room for the description.'),
    'ui_scale': ('Interface size', 'Resize artwork, controls and text together. Follow display uses the Mac display scale.'),
    'ui_text_scale': ('Text size', 'Enlarge labels without resizing artwork. For more room, increase Interface size.'),
    'ui_text_min': ('Minimum text size', 'Raise the smallest labels without making headings larger.'),
    'poster_scale': ('Cover size', 'Smaller covers fit more titles on each row. Theme default follows the selected theme.'),
    'reader_theme': ('Reading colors', 'Choose the text and background colors for books.'),
    'reader_justify': ('Align book text on both sides', 'Adjust spacing between words so both margins line up.'),
    'sync_path': ('Download folder', 'Moving the folder also moves saved copies.'),
    'prefer_downloaded': ('Play downloaded copies first', 'Use the local file when one is available, even while connected.'),
    'auto_download_enable': ('Download upcoming episodes', 'Save episodes in the background. Review the cleanup rules below.'),
    'auto_download_next_up': ('Include Next Up', 'Also consider the episodes Jellyfin recommends watching next.'),
    'auto_download_delete_watched': ('Remove watched downloads', 'Only automatic copies are eligible. Manually saved copies stay on this Mac.'),
    'hud_grab_keys': ('Use arrow keys for player controls', 'Let the playback controls handle arrow keys even when hidden.'),
    'hud_wake_key': ('Show playback controls', 'Key that brings up the controls. The default is Enter.'),
    'auto_play': ('Play the next item automatically', 'Continue to the next item when playback ends.'),
    'always_transcode': ('Always convert video on the server', 'Can help with incompatible files, but increases server load.'),
    'direct_paths': ('Play from shared folders', 'Use this only if this Mac can read the original file paths on the server.'),
    'remote_direct_paths': ('Allow shared folders away from home', 'Requires access to the same file paths when connecting remotely.'),
    'skip_intro_on_seek': ('Skip intros after seeking', 'Apply the intro skip rule even when you jump into an intro.'),
    'audio_night_mode': ('Night mode', 'Reduce the difference between loud effects and quiet dialogue. Turns off audio passthrough.'),
    'subtitle_color': ('Subtitle color', 'Enter a hex color. For example, #FFFFFFFF is opaque white.'),
    'subtitle_position': ('Subtitle position', 'Choose where text subtitles appear on the video.'),
    'remember_audio_track': ('Remember audio track', 'Reuse the last audio choice when available.'),
    'remember_subtitle_track': ('Remember subtitle track', 'Reuse the last subtitle choice when available.'),
    'lang_filter': ('Languages to show', 'Enter comma-separated language codes such as eng,jpn. Enable a filter below to shorten the track lists.'),
    'lang_filter_sub': ('Filter subtitle tracks', 'Show subtitles in the listed languages and the selected track.'),
    'lang_filter_audio': ('Filter audio tracks', 'Show audio in the listed languages and the selected track.'),
    'allow_transcode_to_h265': ('Allow HEVC output', 'Let Jellyfin convert video to HEVC (H.265) to use less bandwidth.'),
    'prefer_transcode_to_h265': ('Prefer HEVC output', 'Ask for HEVC first when the server converts video.'),
    'force_video_codec': ('Video format override', 'Leave blank for automatic selection. Use a codec name such as h264 only for compatibility.'),
    'force_audio_codec': ('Audio format override', 'Leave blank for automatic selection. Use a codec name such as aac only for compatibility.'),
    'shader_pack_enable': ('Enable picture profiles', 'Make video processing presets available during playback.'),
    'shader_pack_remember': ('Remember picture profile', 'Reuse the last selected picture profile.'),
    'force_set_played': ('Mark finished videos as watched', 'Explicitly tell Jellyfin when a video plays to the end.'),
    'idle_when_paused': ('Count paused time as idle', 'Allow the idle timer to run while playback is paused.'),
    'ignore_ssl_cert': ('Skip server certificate checks', 'Leave off to verify the identity of your Jellyfin server.'),
    'log_decisions': ('Log playback decisions', 'Record why the player chose to stream or convert a file.'),
    'media_key_seek': ('Seek with media keys', 'Use media controls to move within a track where supported.'),
    'media_keys': ('Media key support', 'Allow playback control from media keys where supported.'),
    'menu_mouse': ('Mouse control in playback menus', 'Use the pointer to interact with the classic player menu.'),
    'mpv_ext_ipc': ('Playback connection path', 'Advanced connection to the playback engine. Leave blank for the automatically assigned socket.'),
    'mpv_ext_no_ovr': ('Use your own mpv configuration', 'Read your own mpv settings and key bindings. These can override player controls.'),
    'mpv_ext_start': ('Launch the playback engine', 'Keep on unless you manage a separate mpv instance and its connection.'),
    'mpv_idle_quit': ('Release the player when idle', 'Free playback resources when neither playback nor the library needs them.'),
    'mpv_log_level': ('Playback log detail', 'More detail helps diagnose playback problems but produces larger logs.'),
    'sanitize_output': ('Hide sensitive details in logs', 'Keep on to reduce the personal information recorded in logs.'),
    'screenshot_dir': ('Screenshot folder', 'Folder where playback screenshots are saved.'),
    'screenshot_menu': ('Show screenshot action', 'Make screenshots available from the playback menu.'),
    'shader_pack_custom': ('Custom picture profiles', 'Use your own video processing profiles.'),
    'shader_pack_profile': ('Picture profile name', 'Name of the video processing preset to use.'),
    'stop_idle': ('Stop paused playback when idle', 'End playback after the idle delay if paused time counts as idle.'),
    'svp_enable': ('SmoothVideo Project integration', 'Enable only if you use the separate SVP motion smoothing app.'),
    'svp_socket': ('SVP connection socket', 'Local socket path for SmoothVideo Project.'),
    'svp_url': ('SVP service address', 'Address of the SmoothVideo Project control service.'),
    'sync_osd_message': ('Show SyncPlay messages', 'Display timing corrections during group playback.'),
    'tls_client_cert': ('Client certificate file', 'Only needed if your server requires a client certificate.'),
    'tls_client_key': ('Client private key file', 'Path to the key file matching the client certificate.'),
    'tls_server_ca': ('Trusted server certificate file', 'Use a certificate file for a privately managed server.'),
    'transcode_warning': ('Warn when converting remote video', 'Show a notice in classic controls when the server converts a remote stream.'),
    'use_web_seek': ('Use Jellyfin seek distances', 'Use the skip durations set in Jellyfin where supported.'),
    'work_offline': ('Work offline', 'Browse local copies without a connection to the server.'),
    'write_logs': ('Save logs to disk', 'Keep diagnostic logs for troubleshooting.'),
}

SHORTCUTS = {
    'stop': 'Stop', 'prev': 'Previous item', 'next': 'Next item', 'watched': 'Mark watched',
    'unwatched': 'Mark unwatched', 'menu': 'Open player menu', 'menu_esc': 'Close menu',
    'nav_back': 'Go back', 'menu_ok': 'Confirm selection', 'menu_left': 'Move left',
    'menu_right': 'Move right', 'menu_up': 'Move up', 'menu_down': 'Move down',
    'pause': 'Play or pause', 'fullscreen': 'Toggle full screen', 'kill_shader': 'Disable picture effects',
}
COMMANDS = {
    'idle_cmd': 'When the player becomes idle', 'idle_ended_cmd': 'When activity resumes',
    'media_ended_cmd': 'When a video finishes', 'play_cmd': 'When playback starts',
    'pre_media_cmd': 'Before loading media', 'stop_cmd': 'When playback stops',
}
for key, name in SHORTCUTS.items():
    HELP['kb_' + key] = (name, 'Enter a player key name such as space or esc. Clear to remove this shortcut.')
for key, name in COMMANDS.items():
    HELP[key] = (name, 'Optional shell command that runs on this Mac. Leave blank if unused.')
for key in ('intro', 'outro', 'commercial', 'preview', 'recap'):
    HELP['segment_' + key] = (None, 'Applies when Jellyfin provides timing markers for this part of a video.')
for key, name in [('hevc', 'HEVC'), ('av1', 'AV1'), ('4k', '4K'), ('hdr', 'HDR'),
                  ('hi10p', '10-bit H.264'), ('dolby_vision', 'Dolby Vision')]:
    HELP['transcode_' + key] = ('Convert ' + name + ' video',
                                'Ask Jellyfin to convert this format if it plays poorly on this Mac.')


def describe(key, title, note):
    if key in NUMBERS:
        return NUMBERS[key]
    if key.startswith('audio_passthrough_'):
        return title, '', 'Send this audio format directly to your receiver. Enable only if the receiver can decode it.'
    label, explanation = HELP.get(key, (title, note))
    return label or title, '', explanation


def advanced_group(key):
    if key.startswith('kb_') or key == 'ui_select_key':
        return 'Keyboard shortcuts'
    if key.startswith('sync_'):
        return 'SyncPlay timing'
    if key.startswith('auto_download_'):
        return 'Automatic download tuning'
    if key in COMMANDS:
        return 'Shell commands'
    if key.startswith('tls_') or key in ('ignore_ssl_cert', 'connect_retry_mins', 'health_check_interval', 'work_offline'):
        return 'Server connection'
    if key.startswith(('mpv_idle_', 'idle_')) or key == 'stop_idle':
        return 'Idle behavior'
    if key.startswith(('svp_', 'shader_pack_', 'thumbnail_')):
        return 'Picture and previews'
    if key in ('log_decisions', 'write_logs', 'sanitize_output', 'mpv_log_level'):
        return 'Diagnostics'
    return 'Playback and controls'
