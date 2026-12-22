# Changes

## 0.2.14

- The player stays minimized until you reopen it. The video window now starts as a helper so Jellyfin has a single Dock icon.
- Leaving full screen restores the previous window size and position. Zoom can restore even a small video, and the controls follow the title bar when you change displays.
- Use the library arrows or ⌘[ and ⌘] to go back and forward. Control-click an enabled arrow to jump through your history.
- Press ⇧⌘H for Home, ⌘F to search the library, or ⌘L during video playback to stop and return to the library.
- In narrow windows, search and the server and profile pickers move to a second row. Playback buttons have clearer labels, and shortcuts respect dialogs and text fields.

## 0.2.13

- Fix macOS windowing: stop rebuilding native menus on every poll, keep the host window from hiding when the player is minimized, clear stale player-closed state on reopen, and route the player close button correctly.

## 0.2.12

- Add **Copy Diagnostics** to the existing native Settings footer, reachable from the browser without the macOS menu bar.
- Automatically retain bounded local host/player menu-state history before opening Settings, including presentation flags, activation, window/display geometry, and two menu preferences. Reports exclude screenshots, server/media details, and telemetry.
- The reported disappearance of the entire macOS menu bar remains unresolved. This update adds evidence collection; it does not claim to fix that disappearance.
