# Changes

## 0.2.14

- Keep the Dock host from reopening a minimized player. Start the video window as an accessory and use AppKit's actual title bar height across display changes.
- Restore the previous window when leaving full screen. Keep small videos large enough to restore after Zoom and disable Minimize and Zoom in full screen.
- Add visible Back and Forward controls, library shortcuts and a second toolbar row for narrow windows. Label playback actions and keep navigation out of dialogs and text editing shortcuts.

## 0.2.13

- Fix macOS windowing: stop rebuilding native menus on every poll, keep the host window from hiding when the player is minimized, clear stale player-closed state on reopen, and route the player close button correctly.

## 0.2.12

- Add **Copy Diagnostics** to the existing native Settings footer, reachable from the browser without the macOS menu bar.
- Automatically retain bounded local host/player menu-state history before opening Settings, including presentation flags, activation, window/display geometry, and two menu preferences. Reports exclude screenshots, server/media details, and telemetry.
- The reported disappearance of the entire macOS menu bar remains unresolved. This update adds evidence collection; it does not claim to fix that disappearance.
