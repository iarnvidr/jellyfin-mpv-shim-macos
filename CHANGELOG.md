# Changes

## 0.2.18

- Fixed a launch issue that could leave the player partly offscreen in a corner. The first launch centers the window and keeps it clear of the menu bar and Dock.
- Remember window size and position now restores the window on the display where you left it. If that display is disconnected, the player opens centered on an available display.

## 0.2.17

- Fixed a race during Quit that could reopen the library and leave extra player windows behind. Playback helpers also exit if the app’s core unexpectedly stops.
- Settings now shows units beside numeric fields, explains defaults and gives examples for common changes like subtitle size, bitrate and download limits.
- Advanced settings are grouped by task. Search still recognizes the previous names, and options controlled by the Mac app are hidden.
- Invalid values such as a zero connection check interval now show a clear message and restore the saved value.

## 0.2.16

- Settings has a sidebar with separate categories for Downloads, Audio, Subtitles and Video. Advanced options have their own section.
- Press ⌘F in Settings to search across categories. Clear the search to return to your previous section and scroll position.
- Settings rows resize with the window. If a change fails, the previous value returns and a message appears beside the setting.
- Open Downloads directly from the library toolbar. See saved, queued and failed counts, expand Storage to adjust the limit or choose Download settings to manage the folder and automatic downloads.
- Choose File → Customize Home Screen to arrange the library home page.

## 0.2.15

- Choose individual episodes, a season or unwatched episodes before downloading. Check the estimated size and space available on this Mac.
- Pick a movie or episode version when Jellyfin provides multiple files. For a batch, choose the smallest or largest available version per episode.
- Open File → Downloads (⌘D) in the library to pause or resume the queue, cancel transfers and retry failed downloads.
- Search saved copies, sort by size and filter watched items. Review the total before removing selected files from this Mac. The originals stay on the server.
- Set a storage limit for new manual and automatic transfers. Existing downloads stay in place when you lower the limit.
- GitHub releases and the Mac updater now show the same changelog for each new version.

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
