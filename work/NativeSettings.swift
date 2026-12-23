import AppKit

// AppKit controls provide native text editing, keyboard navigation, appearance
// and accessibility. The core remains the sole owner of preference validation.
final class NativeSettings: NSWindowController, NSTextFieldDelegate, NSWindowDelegate, NSTableViewDelegate, NSTableViewDataSource {
    typealias Transport = (String, @escaping ([String: Any]?) -> Void) -> Void
    private let request: Transport
    private let copyDiagnostics: () -> Void
    typealias Model = [String: Any]
    private let sidebar = NSTableView()
    private let search = NSSearchField()
    private let heading = NSTextField(labelWithString: "Settings")
    private let scroll = NSScrollView()
    private let status = NSTextField(wrappingLabelWithString: "Loading settings…")
    private var pages: [Model] = []
    private var fields: [String: Model] = [:]
    private var errors: [String: String] = [:]
    private var visibleControls: [String: NSControl] = [:]
    private var messages: [String: NSTextField] = [:]
    private var saving = Set<String>()
    private var selected = "general"
    private var offsets: [String: CGFloat] = [:]
    private var editingMonitor: Any?
    private var updateState: Model = [:]
    private var updateTimer: Timer?
    private var updateChecks: NSButton?
    private var updateDownloads: NSButton?
    private var updateNow: NSButton?
    private var updateLastCheck: NSTextField?
    private var selecting = false
    private var needsRestart = false
    private let symbols = ["general": "gearshape", "browse": "rectangle.stack", "downloads": "arrow.down.circle",
                           "playback": "play.circle", "audio": "speaker.wave.2", "subtitles": "captions.bubble",
                           "video": "tv", "advanced": "slider.horizontal.3", "updates": "arrow.triangle.2.circlepath"]

    init(copyDiagnostics: @escaping () -> Void = {}, request: @escaping Transport) {
        self.copyDiagnostics = copyDiagnostics
        self.request = request
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 864, height: 640),
                              styleMask: [.titled, .closable, .miniaturizable, .resizable],
                              backing: .buffered, defer: false)
        window.title = "Jellyfin Player Settings"
        window.isReleasedWhenClosed = false
        window.minSize = NSSize(width: 684, height: 468)
        super.init(window: window)
        window.delegate = self
        let root = window.contentView!
        let rail = NSVisualEffectView()
        rail.material = .sidebar
        rail.blendingMode = .behindWindow
        let column = NSTableColumn(identifier: .init("category"))
        sidebar.addTableColumn(column)
        sidebar.headerView = nil
        sidebar.style = .sourceList
        sidebar.backgroundColor = .clear
        sidebar.rowHeight = 32
        sidebar.delegate = self
        sidebar.dataSource = self
        sidebar.allowsEmptySelection = false
        sidebar.setAccessibilityLabel("Settings categories")
        let nav = NSScrollView()
        nav.drawsBackground = false
        nav.hasVerticalScroller = true
        nav.documentView = sidebar
        search.placeholderString = "Search settings"
        search.identifier = .init("settings-search")
        search.setAccessibilityLabel("Search all settings")
        search.sendsSearchStringImmediately = true
        search.target = self
        search.action = #selector(filterSettings)
        let copy = NSButton(title: "Copy Diagnostics", target: self, action: #selector(copyLocalDiagnostics))
        copy.setAccessibilityIdentifier("copy-diagnostics")
        copy.controlSize = .small
        heading.font = .systemFont(ofSize: 22, weight: .bold)
        heading.setAccessibilityIdentifier("settings-heading")
        status.textColor = .secondaryLabelColor
        status.font = .systemFont(ofSize: 12)
        status.setAccessibilityIdentifier("settings-status")
        scroll.hasVerticalScroller = true
        scroll.drawsBackground = false
        let divider = NSBox()
        divider.boxType = .separator
        for view in [rail, heading, scroll, divider, status] {
            view.translatesAutoresizingMaskIntoConstraints = false
            root.addSubview(view)
        }
        for view in [search, nav, copy] {
            view.translatesAutoresizingMaskIntoConstraints = false
            rail.addSubview(view)
        }
        NSLayoutConstraint.activate([
            rail.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            rail.topAnchor.constraint(equalTo: root.topAnchor),
            rail.bottomAnchor.constraint(equalTo: root.bottomAnchor),
            rail.widthAnchor.constraint(equalToConstant: 188),
            search.topAnchor.constraint(equalTo: rail.topAnchor, constant: 18),
            search.leadingAnchor.constraint(equalTo: rail.leadingAnchor, constant: 12),
            search.trailingAnchor.constraint(equalTo: rail.trailingAnchor, constant: -12),
            nav.topAnchor.constraint(equalTo: search.bottomAnchor, constant: 12),
            nav.leadingAnchor.constraint(equalTo: rail.leadingAnchor),
            nav.trailingAnchor.constraint(equalTo: rail.trailingAnchor),
            nav.bottomAnchor.constraint(equalTo: copy.topAnchor, constant: -12),
            copy.centerXAnchor.constraint(equalTo: rail.centerXAnchor),
            copy.bottomAnchor.constraint(equalTo: rail.bottomAnchor, constant: -16),
            heading.topAnchor.constraint(equalTo: root.topAnchor, constant: 16),
            heading.leadingAnchor.constraint(equalTo: rail.trailingAnchor, constant: 24),
            heading.trailingAnchor.constraint(lessThanOrEqualTo: root.trailingAnchor, constant: -24),
            scroll.topAnchor.constraint(equalTo: heading.bottomAnchor, constant: 8),
            scroll.leadingAnchor.constraint(equalTo: rail.trailingAnchor),
            scroll.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: divider.topAnchor),
            divider.leadingAnchor.constraint(equalTo: scroll.leadingAnchor),
            divider.trailingAnchor.constraint(equalTo: scroll.trailingAnchor),
            divider.bottomAnchor.constraint(equalTo: status.topAnchor, constant: -8),
            status.leadingAnchor.constraint(equalTo: heading.leadingAnchor),
            status.trailingAnchor.constraint(equalTo: root.trailingAnchor, constant: -24),
            status.heightAnchor.constraint(greaterThanOrEqualToConstant: 34),
            status.bottomAnchor.constraint(equalTo: root.bottomAnchor, constant: -8)
        ])
        window.initialFirstResponder = search
        if !window.setFrameUsingName("JellyfinSettingsSidebar") { window.center() }
        window.setFrameAutosaveName("JellyfinSettingsSidebar")
        editingMonitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self, weak window] event in
            guard event.window === window, event.modifierFlags.contains(.command) else { return event }
            if event.charactersIgnoringModifiers?.lowercased() == "f" {
                self?.search.selectText(nil)
                return nil
            }
            guard let editor = window?.firstResponder as? NSTextView else { return event }
            let shift = event.modifierFlags.contains(.shift)
            let actions = ["x": "cut:", "c": "copy:", "v": "paste:", "a": "selectAll:", "z": shift ? "redo:" : "undo:"]
            if let action = actions[event.charactersIgnoringModifiers?.lowercased() ?? ""] {
                NSApp.sendAction(Selector(action), to: editor, from: nil)
                return nil
            }
            return event
        }
        let timer = Timer(timeInterval: 2, repeats: true) { [weak self] _ in
            guard let self = self, self.window?.isVisible == true else { return }
            self.request("updates-state") { [weak self] model in
                if let model = model, model["ok"] as? Bool == true { self?.buildUpdates(model) }
            }
        }
        RunLoop.main.add(timer, forMode: .common)
        updateTimer = timer
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) is not supported") }
    deinit {
        updateTimer?.invalidate()
        if let monitor = editingMonitor { NSEvent.removeMonitor(monitor) }
    }

    @objc private func copyLocalDiagnostics() {
        copyDiagnostics()
        status.stringValue = "Local diagnostics copied. No screenshots or server details are included."
    }

    func open() {
        let visible = window?.isVisible == true
        showWindow(nil)
        NSApp.activate(ignoringOtherApps: true)
        loadSettings(reopening: visible)
    }

    // Also used by the offscreen AppKit tests. No window activation here.
    func loadSettings(reopening: Bool = false) {
        request("settings-state") { [weak self] model in
            guard let self else { return }
            if let sections = model?["tabs"] as? [Model] {
                let destination = model?["destination"] as? String
                if !reopening || self.pages.isEmpty || destination != nil {
                    self.build(sections, destination: destination)
                }
            } else {
                self.report("Settings unavailable. Reopen Settings once the player is ready.", error: true)
            }
        }
        request("updates-state") { [weak self] model in
            if let model, model["ok"] as? Bool == true { self?.buildUpdates(model) }
        }
    }

    private func report(_ message: String, error: Bool = false) {
        status.textColor = error ? .systemRed : .secondaryLabelColor
        status.stringValue = message
    }

    private func build(_ sections: [Model], destination: String? = nil) {
        rememberScroll()
        pages = sections + [["id": "updates", "title": "Updates"]]
        fields.removeAll()
        for section in sections {
            for group in section["groups"] as? [Model] ?? [] {
                for field in group["fields"] as? [Model] ?? [] {
                    if let key = field["key"] as? String { fields[key] = field }
                }
            }
        }
        if let destination { selected = destination }
        if !pages.contains(where: { $0["id"] as? String == selected }) { selected = "general" }
        search.stringValue = ""
        selecting = true
        sidebar.reloadData()
        sidebar.sizeLastColumnToFit()
        selecting = false
        report(needsRestart ? "Restart Jellyfin Player to apply saved changes." : "Changes are saved automatically.")
        render()
        writeDiagnostics()
    }

    private func writeDiagnostics() {
        if let path = ProcessInfo.processInfo.environment["JELLYFIN_PLAYER_MENU_DIAGNOSTICS"] {
            let diagnostic: Model = ["native": true, "windowTitle": window?.title ?? "",
                "visible": window?.isVisible == true, "tabs": pages.compactMap { $0["title"] as? String },
                "fields": fields.count, "fieldKeys": Array(fields.keys).sorted(), "updater": updateState,
                "categories": sidebar.numberOfRows, "search": search.isEnabled]
            if let data = try? JSONSerialization.data(withJSONObject: diagnostic) {
                try? data.write(to: URL(fileURLWithPath: path).appendingPathComponent("settings.json"), options: .atomic)
            }
        }
    }

    func numberOfRows(in tableView: NSTableView) -> Int { pages.count }

    func tableView(_ tableView: NSTableView, viewFor column: NSTableColumn?, row: Int) -> NSView? {
        let page = pages[row]
        let image = NSImageView()
        image.image = NSImage(systemSymbolName: symbols[page["id"] as? String ?? ""] ?? "gearshape",
                              accessibilityDescription: nil)
        image.contentTintColor = .controlAccentColor
        image.imageScaling = .scaleProportionallyUpOrDown
        let label = NSTextField(labelWithString: page["title"] as? String ?? "")
        let cell = NSTableCellView()
        cell.textField = label
        cell.imageView = image
        image.translatesAutoresizingMaskIntoConstraints = false
        label.translatesAutoresizingMaskIntoConstraints = false
        cell.addSubview(image)
        cell.addSubview(label)
        NSLayoutConstraint.activate([
            image.leadingAnchor.constraint(equalTo: cell.leadingAnchor, constant: 4),
            image.centerYAnchor.constraint(equalTo: cell.centerYAnchor),
            image.widthAnchor.constraint(equalToConstant: 18),
            image.heightAnchor.constraint(equalToConstant: 18),
            label.leadingAnchor.constraint(equalTo: image.trailingAnchor, constant: 10),
            label.centerYAnchor.constraint(equalTo: cell.centerYAnchor)
        ])
        return cell
    }

    func tableViewSelectionDidChange(_ notification: Notification) {
        let index = sidebar.selectedRow
        guard !selecting, pages.indices.contains(index), let id = pages[index]["id"] as? String else { return }
        rememberScroll()
        search.stringValue = ""
        selected = id
        render()
    }

    private var searching = false
    private func rememberScroll() {
        if !searching && scroll.documentView != nil { offsets[selected] = scroll.contentView.bounds.minY }
    }

    @objc private func filterSettings() {
        rememberScroll()
        render()
    }

    private func render() {
        let words = search.stringValue.split(whereSeparator: { $0.isWhitespace }).map(String.init)
        searching = !words.isEmpty
        selecting = true
        sidebar.allowsEmptySelection = searching
        if searching {
            sidebar.deselectAll(nil)
        } else if let i = pages.firstIndex(where: { $0["id"] as? String == selected }) {
            sidebar.selectRowIndexes(IndexSet(integer: i), byExtendingSelection: false)
            sidebar.scrollRowToVisible(i)
        }
        selecting = false
        let rows = NSStackView()
        rows.orientation = .vertical
        rows.alignment = .leading
        rows.spacing = 20
        visibleControls.removeAll()
        messages.removeAll()
        var count = 0
        for page in pages where searching || page["id"] as? String == selected {
            let title = page["title"] as? String ?? ""
            if !searching { heading.stringValue = title }
            func matches(_ text: String) -> Bool {
                words.allSatisfy { (title + " " + text).localizedStandardContains($0) }
            }
            if page["id"] as? String == "updates" {
                if matches("app version sparkle check automatic download install updates") {
                    addGroup("Jellyfin Player", items: updateRows(), to: rows)
                    count += 1
                }
                continue
            }
            for group in page["groups"] as? [Model] ?? [] {
                let name = group["title"] as? String ?? ""
                var items: [NSView] = []
                for entry in group["fields"] as? [Model] ?? [] {
                    guard let key = entry["key"] as? String, let field = fields[key] else { continue }
                    if searching {
                        let terms = ["title", "aliases", "note", "unit"].compactMap { field[$0] as? String }
                        let choices = (field["options"] as? [[Any]] ?? []).compactMap { $0.first as? String }
                        if !matches(([name, key] + terms + choices).joined(separator: " ")) { continue }
                    }
                    items.append(makeRow(field, key: key))
                }
                if !items.isEmpty {
                    addGroup(searching && name != title ? "\(title)  ›  \(name)" : name, items: items, to: rows)
                    count += items.count
                }
            }
        }
        if searching { heading.stringValue = count == 1 ? "1 result" : "\(count) results" }
        if count == 0 {
            let empty = NSTextField(wrappingLabelWithString: "No settings found. Try a shorter search or clear the search field.")
            rows.addArrangedSubview(empty)
            empty.widthAnchor.constraint(equalTo: rows.widthAnchor).isActive = true
        }
        let document = FlippedSettingsView()
        rows.translatesAutoresizingMaskIntoConstraints = false
        document.translatesAutoresizingMaskIntoConstraints = false
        document.addSubview(rows)
        scroll.documentView = document
        NSLayoutConstraint.activate([
            document.widthAnchor.constraint(equalTo: scroll.contentView.widthAnchor),
            rows.leadingAnchor.constraint(equalTo: document.leadingAnchor, constant: 24),
            rows.trailingAnchor.constraint(equalTo: document.trailingAnchor, constant: -24),
            rows.topAnchor.constraint(equalTo: document.topAnchor, constant: 10),
            rows.bottomAnchor.constraint(equalTo: document.bottomAnchor, constant: -24)
        ])
        window?.contentView?.layoutSubtreeIfNeeded()
        let offset = searching ? 0 : offsets[selected] ?? 0
        scroll.contentView.scroll(to: NSPoint(x: 0, y: max(0, min(offset, document.frame.height - scroll.contentSize.height))))
        scroll.reflectScrolledClipView(scroll.contentView)
        window?.recalculateKeyViewLoop()
    }

    private func addGroup(_ name: String, items: [NSView], to rows: NSStackView) {
        let heading = NSTextField(labelWithString: name)
        heading.font = .systemFont(ofSize: 13, weight: .semibold)
        let box = NSBox()
        box.boxType = .custom
        box.titlePosition = .noTitle
        box.cornerRadius = 10
        box.borderColor = .separatorColor
        box.borderWidth = 1
        box.fillColor = .controlBackgroundColor
        box.contentViewMargins = .zero
        let stack = NSStackView()
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 0
        let body = box.contentView!
        stack.translatesAutoresizingMaskIntoConstraints = false
        body.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: body.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: body.trailingAnchor),
            stack.topAnchor.constraint(equalTo: body.topAnchor),
            stack.bottomAnchor.constraint(equalTo: body.bottomAnchor)
        ])
        let section = NSStackView(views: !searching && name == self.heading.stringValue ? [box] : [heading, box])
        section.orientation = .vertical
        section.alignment = .leading
        section.spacing = 8
        rows.addArrangedSubview(section)
        section.widthAnchor.constraint(equalTo: rows.widthAnchor).isActive = true
        box.widthAnchor.constraint(equalTo: section.widthAnchor).isActive = true
        for (index, item) in items.enumerated() {
            if index > 0 {
                let line = NSBox()
                line.boxType = .separator
                stack.addArrangedSubview(line)
                line.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true
            }
            stack.addArrangedSubview(item)
            item.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true
        }
    }

    private func makeRow(_ field: Model, key: String) -> NSView {
        let options = field["options"] as? [[Any]] ?? []
        let label = field["title"] as? String ?? key
        let unit = field["unit"] as? String ?? ""
        let control: NSControl
        if !options.isEmpty {
            let popup = NSPopUpButton()
            for option in options {
                let item = NSMenuItem(title: option.first as? String ?? "", action: nil, keyEquivalent: "")
                item.representedObject = option[1]
                popup.menu?.addItem(item)
            }
            popup.cell?.lineBreakMode = .byTruncatingTail
            control = popup
        } else if key == "sync_path" {
            control = NSButton(title: "Move Folder…", target: self, action: #selector(chooseFolder(_:)))
        } else if field["kind"] as? String == "bool" {
            control = NSSwitch()
        } else {
            let text = NSTextField()
            text.placeholderString = field["nullable"] as? Bool == true ? "Automatic" : nil
            if key.hasPrefix("kb_") { text.placeholderString = "Unassigned" }
            if key.hasSuffix("_cmd") { text.placeholderString = "No command" }
            if key == "health_check_interval" { text.placeholderString = "Off" }
            if !unit.isEmpty {
                text.alignment = .right
                text.font = .monospacedDigitSystemFont(ofSize: 13, weight: .regular)
            }
            text.delegate = self
            control = text
        }
        if control is NSSwitch || control is NSPopUpButton {
            control.target = self
            control.action = #selector(changed(_:))
        }
        visibleControls[key] = control
        control.identifier = .init(key)
        control.setAccessibilityLabel(unit.isEmpty ? label : "\(label), \(unit)")
        restore(control, key: key)
        var notes = [String]()
        if key == "sync_path" {
            notes.append((field["value"] as? String ?? "Default download folder") + "\n")
        }
        if let note = field["note"] as? String, !note.isEmpty { notes.append(note) }
        if !unit.isEmpty, let number = field["default"] as? NSNumber {
            let value = NumberFormatter.localizedString(from: number, number: .decimal)
            notes.append("Default \(value) \(unit).")
        }
        if key == "fullscreen" && field["enabled"] as? Bool == false {
            notes.append("Turn off browser full screen to change this option.")
        }
        if field["restart"] as? Bool == true { notes.append("Requires restart.") }
        let help = notes.joined(separator: " ").replacingOccurrences(of: "\n ", with: "\n")
        control.toolTip = help.isEmpty ? label : help
        control.setAccessibilityHelp(help)
        let labels = NSStackView()
        labels.orientation = .vertical
        labels.alignment = .leading
        labels.spacing = 4
        func line(_ value: String, color: NSColor, size: CGFloat) -> NSTextField {
            let text = NSTextField(wrappingLabelWithString: value)
            text.font = .systemFont(ofSize: size)
            text.textColor = color
            text.setContentCompressionResistancePriority(.required, for: .vertical)
            text.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
            labels.addArrangedSubview(text)
            text.widthAnchor.constraint(equalTo: labels.widthAnchor).isActive = true
            return text
        }
        _ = line(label, color: .labelColor, size: 13)
        if !help.isEmpty { _ = line(help, color: .secondaryLabelColor, size: 12) }
        let error = line(errors[key] ?? "", color: .systemRed, size: 12)
        error.isHidden = errors[key] == nil
        messages[key] = error
        let editor: NSView
        if !unit.isEmpty, control is NSTextField {
            let suffix = NSTextField(labelWithString: unit)
            suffix.font = .systemFont(ofSize: 12, weight: .medium)
            suffix.textColor = .secondaryLabelColor
            suffix.setContentHuggingPriority(.required, for: .horizontal)
            suffix.setContentCompressionResistancePriority(.required, for: .horizontal)
            suffix.setAccessibilityIdentifier("unit-" + key)
            let pair = NSStackView(views: [control, suffix])
            pair.alignment = .centerY
            pair.distribution = .fill
            pair.spacing = 6
            control.widthAnchor.constraint(greaterThanOrEqualToConstant: 92).isActive = true
            editor = pair
        } else {
            editor = control
        }
        let row = NSStackView(views: [labels, editor])
        row.distribution = .fill
        row.alignment = .centerY
        row.spacing = 16
        row.edgeInsets = NSEdgeInsets(top: 11, left: 14, bottom: 11, right: 14)
        row.heightAnchor.constraint(greaterThanOrEqualToConstant: 46).isActive = true
        row.heightAnchor.constraint(greaterThanOrEqualTo: labels.heightAnchor, constant: 22).isActive = true
        labels.setContentHuggingPriority(.defaultLow, for: .horizontal)
        editor.trailingAnchor.constraint(equalTo: row.trailingAnchor, constant: -14).isActive = true
        if control is NSTextField || control is NSPopUpButton {
            control.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
            let preferred = editor.widthAnchor.constraint(equalTo: row.widthAnchor, multiplier: 0.39)
            preferred.priority = .defaultHigh
            preferred.isActive = true
            editor.widthAnchor.constraint(lessThanOrEqualToConstant: unit.isEmpty ? 292 : 176).isActive = true
        } else {
            control.setContentHuggingPriority(.required, for: .horizontal)
        }
        return row
    }

    private func restore(_ control: NSControl, key: String) {
        guard let field = fields[key] else { return }
        let value = field["value"]
        control.isEnabled = !saving.contains(key) && field["enabled"] as? Bool != false
        if let popup = control as? NSPopUpButton {
            popup.select(popup.itemArray.first { ($0.representedObject as? NSObject)?.isEqual(value) == true })
        } else if let toggle = control as? NSSwitch {
            toggle.state = value as? Bool == true ? .on : .off
        } else if let text = control as? NSTextField {
            text.stringValue = value.flatMap { $0 is NSNull ? nil : String(describing: $0) } ?? ""
        }
    }

    private func updateRows() -> [NSView] {
        let version = NSTextField(labelWithString: "Version " + (updateState["version"] as? String ?? ""))
        let checks = NSButton(checkboxWithTitle: "Automatically check for updates", target: self, action: #selector(updatePreference(_:)))
        checks.identifier = .init("checks")
        let downloads = NSButton(checkboxWithTitle: "Automatically download and install updates", target: self, action: #selector(updatePreference(_:)))
        downloads.identifier = .init("downloads")
        let check = NSButton(title: "Check for Updates…", target: self, action: #selector(checkForUpdates(_:)))
        let last = NSTextField(labelWithString: "")
        last.textColor = .secondaryLabelColor
        updateChecks = checks
        updateDownloads = downloads
        updateNow = check
        updateLastCheck = last
        applyUpdateState()
        let rows = NSStackView(views: [version, checks, downloads, check, last])
        rows.orientation = .vertical
        rows.alignment = .leading
        rows.spacing = 14
        rows.edgeInsets = NSEdgeInsets(top: 16, left: 16, bottom: 16, right: 16)
        return [rows]
    }

    private func applyUpdateState() {
        updateChecks?.isEnabled = updateState["ok"] as? Bool == true
        updateChecks?.state = updateState["checks"] as? Bool == true ? .on : .off
        updateDownloads?.state = updateState["downloads"] as? Bool == true ? .on : .off
        updateDownloads?.isEnabled = updateState["allowsDownloads"] as? Bool == true
        updateNow?.isEnabled = updateState["canCheck"] as? Bool == true
        updateLastCheck?.stringValue = "Last checked " + (updateState["lastCheck"] as? String ?? "Never")
    }

    private func buildUpdates(_ model: Model) {
        let first = updateState.isEmpty
        updateState = model
        if first && (selected == "updates" || searching) { render() }
        applyUpdateState()
        if first { writeDiagnostics() }
    }

    @objc private func updatePreference(_ sender: NSButton) {
        guard let key = sender.identifier?.rawValue else { return }
        request("updates-\(key):\(sender.state == .on ? "on" : "off")") { [weak self] model in
            if let model = model, model["ok"] as? Bool == true { self?.buildUpdates(model) }
            else {
                self?.applyUpdateState()
                self?.report("Could not save update preferences. Try again.", error: true)
            }
        }
    }

    @objc private func checkForUpdates(_ sender: NSButton) {
        request("updates-check") { _ in }
    }

    func controlTextDidEndEditing(_ notification: Notification) {
        if let control = notification.object as? NSTextField, control !== search { changed(control) }
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        sender.makeFirstResponder(nil)
        return true
    }

    @objc private func changed(_ control: NSControl) {
        guard let key = control.identifier?.rawValue, let field = fields[key] else { return }
        let value: Any
        if let popup = control as? NSPopUpButton, let choice = popup.selectedItem?.representedObject { value = choice }
        else if let toggle = control as? NSSwitch { value = toggle.state == .on }
        else if let text = control as? NSTextField {
            let saved = field["value"].flatMap { $0 is NSNull ? nil : String(describing: $0) } ?? ""
            if saved == text.stringValue { return }
            value = text.stringValue.isEmpty && field["nullable"] as? Bool == true ? NSNull() : text.stringValue
        } else { return }
        save(control, key: key, value: value)
    }

    @objc private func chooseFolder(_ control: NSControl) {
        guard let window = window, let key = control.identifier?.rawValue else { return }
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = true
        panel.prompt = "Move Downloads"
        panel.message = "Existing downloads will move to the selected folder."
        panel.beginSheetModal(for: window) { [weak self, weak control] response in
            if response == .OK, let path = panel.url?.path, let control = control {
                self?.save(control, key: key, value: path)
            }
        }
    }

    private func save(_ control: NSControl, key: String, value: Any) {
        guard let data = try? JSONSerialization.data(withJSONObject: ["key": key, "value": value]),
              let json = String(data: data, encoding: .utf8) else { return }
        saving.insert(key)
        control.isEnabled = false
        report("Saving…")
        request("settings-set:" + json) { [weak self] result in
            guard let self else { return }
            if result?["busy"] as? Bool == true {
                self.report("Moving downloads…")
                self.pollRelocation(control)
                return
            }
            self.saving.remove(key)
            if result?["ok"] as? Bool == true {
                self.fields[key]?["value"] = value
                self.errors[key] = nil
                self.needsRestart = self.needsRestart || result?["restart"] as? Bool == true
                self.report(self.needsRestart ? "Saved. Restart Jellyfin Player to apply changes." : "Saved.")
            } else {
                let error = result?["error"] as? String ?? "Could not save this value. Try again."
                self.errors[key] = error
                self.report((self.fields[key]?["title"] as? String ?? key) + " — " + error, error: true)
            }
            self.messages[key]?.stringValue = self.errors[key] ?? ""
            self.messages[key]?.isHidden = self.errors[key] == nil
            self.restore(control, key: key)
            if let current = self.visibleControls[key], current !== control { self.restore(current, key: key) }
            // Refresh the schema only when a choice reveals or hides other rows.
            if result?["ok"] as? Bool == true && ["audio_mode", "language_preference", "osc_style",
                                                 "thumbnail_enable", "browser_fullscreen"].contains(key) {
                self.refreshFields()
            }
        }
    }

    private func refreshFields() {
        request("settings-state") { [weak self] model in
            guard let self, let tabs = model?["tabs"] as? [Model] else { return }
            let query = self.search.stringValue
            self.build(tabs)
            if !query.isEmpty {
                self.search.stringValue = query
                self.render()
            }
        }
    }

    private func pollRelocation(_ control: NSControl?) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [weak self, weak control] in
            self?.request("settings-relocation-state") { [weak self, weak control] result in
                if result?["busy"] as? Bool == true { self?.pollRelocation(control); return }
                self?.saving.remove("sync_path")
                self?.visibleControls["sync_path"]?.isEnabled = true
                control?.isEnabled = true
                self?.status.stringValue = result?["message"] as? String ?? result?["error"] as? String ?? "Could not check the download move."
                if result?["ok"] as? Bool == true {
                    self?.request("settings-state") { [weak self] model in
                        if let tabs = model?["tabs"] as? [[String: Any]] { self?.build(tabs) }
                    }
                }
            }
        }
    }
}

private final class FlippedSettingsView: NSView {
    override var isFlipped: Bool { true }
}
