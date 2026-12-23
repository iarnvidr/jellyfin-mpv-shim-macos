import AppKit

// Exercise actual AppKit geometry and actions without ordering a window onscreen.
@main
struct VerifySettingsLayout {
    static func main() throws {
        _ = NSApplication.shared
        let data = FileHandle.standardInput.readDataToEndOfFile()
        let model = try JSONSerialization.jsonObject(with: data) as! NativeSettings.Model
        var edits = 0
        let prefs = NativeSettings { command, reply in
            if command == "settings-state" { reply(model) }
            else if command == "updates-state" {
                reply(["ok": true, "version": "0.2.16", "checks": true, "allowsDownloads": true])
            } else {
                edits += 1
                reply(["ok": false, "error": "Try a number."])
            }
        }
        let window = prefs.window!
        let root = window.contentView!
        func views(_ view: NSView) -> [NSView] { [view] + view.subviews.flatMap(views) }
        prefs.loadSettings()
        root.layoutSubtreeIfNeeded()
        let sidebar = views(root).compactMap { $0 as? NSTableView }.first!
        let search = views(root).compactMap { $0 as? NSSearchField }.first!
        let scroll = root.subviews.compactMap { $0 as? NSScrollView }.first { $0.documentView !== sidebar }!
        func query(_ value: String) {
            search.stringValue = value
            search.sendAction(search.action!, to: search.target)
            root.layoutSubtreeIfNeeded()
        }
        func controls() -> [NSControl] {
            views(scroll.documentView!).compactMap { $0 as? NSControl }.filter { $0.identifier != nil }
        }
        var issues = [String]()
        let expected = ["general", "browse", "downloads", "playback", "audio", "subtitles", "video", "advanced"]
        let sections = model["tabs"] as! [NativeSettings.Model]
        precondition(sections.map { $0["id"] as! String } == expected && sidebar.numberOfRows == 9)
        for (width, appearance) in [(684, NSAppearance.Name.aqua), (864, .darkAqua), (1200, .aqua)] {
            window.appearance = NSAppearance(named: appearance)
            window.setContentSize(NSSize(width: width, height: 500))
            for index in 0..<sidebar.numberOfRows {
                sidebar.selectRowIndexes(IndexSet(integer: index), byExtendingSelection: false)
                root.layoutSubtreeIfNeeded()
                let page = scroll.documentView!
                if let path = ProcessInfo.processInfo.environment["SETTINGS_PREVIEW"],
                   index == 2, width == 864, let bitmap = root.bitmapImageRepForCachingDisplay(in: root.bounds) {
                    root.cacheDisplay(in: root.bounds, to: bitmap)
                    try bitmap.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: path))
                }
                let items = controls()
                if page.frame.height < 50 || items.isEmpty { issues.append("empty page \(index)") }
                for control in items {
                    let frame = control.convert(control.bounds, to: page)
                    if frame.minX < -1 || frame.maxX > page.bounds.width + 1 || frame.width < 18 ||
                        frame.minY < -1 || frame.maxY > page.bounds.height + 1 || frame.height < 14 {
                        issues.append("\(width) \(control.identifier!.rawValue) \(frame) page \(page.frame)")
                    }
                }
            }
        }
        query("subtitle size")
        if !controls().contains(where: { $0.identifier?.rawValue == "subtitle_size" }) { issues.append("subtitle search") }
        if !views(scroll.documentView!).compactMap({ $0 as? NSTextField }).contains(where: {
            $0.stringValue == "%" && $0.frame.width > 0
        }) { issues.append("missing subtitle unit") }
        query("kbps")
        for key in ["local_kbps", "remote_kbps"] {
            if !controls().contains(where: {
                $0.identifier?.rawValue == key && $0.frame.width >= 92 && $0.toolTip?.contains("Default") == true
            }) { issues.append("bitrate units or defaults") }
        }
        query("sync_path")
        if !controls().contains(where: { $0.identifier?.rawValue == "sync_path" }) { issues.append("folder search") }
        query("unknown setting zzqq")
        if controls().contains(where: { $0 is NSSwitch }) { issues.append("empty results") }
        query("")
        if sidebar.selectedRow != 8 { issues.append("selection lost") }
        sidebar.selectRowIndexes(IndexSet(integer: 0), byExtendingSelection: false)
        if let toggle = controls().compactMap({ $0 as? NSSwitch }).first {
            let old = toggle.state
            toggle.state = old == .on ? .off : .on
            toggle.sendAction(toggle.action!, to: toggle.target)
            if toggle.state != old || edits != 1 { issues.append("rejected save") }
        } else { issues.append("missing general switch") }
        precondition(!window.isVisible)
        print("Offscreen layout issues \(issues.count)", issues.prefix(4))
        if !issues.isEmpty { exit(1) }
    }
}
