import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

ApplicationWindow {
    id: win
    width: 1280
    height: 760
    minimumWidth: 760
    minimumHeight: 440
    visible: true
    color: Theme.bg
    Binding { target: Theme; property: "classic"; value: backend.classic }
    title: "Cyber Commander"

    property var activePanel: left
    property var fullPanel: null
    property bool quitting: false
    property real progress: 0
    property string progressName: ""
    readonly property bool blocked: modal.visible || finder.visible || renamer.visible || context.visible
                                    || comparer.visible || differ.visible || netDialog.visible || vms.visible
    property var pending: []      // amíg egy ablak nyitva van, a háttérből jövők itt várnak

    readonly property alias leftPanel: left
    readonly property alias rightPanel: right
    readonly property alias dialog: modal

    function other(p) { return p === left ? right : left }
    // fájlműveletek forrása: ha az aktív oldalon néző van, a másik lista
    function source() { return activePanel.view === "" ? activePanel : other(activePanel) }
    function refocus() { activePanel.focusContent() }
    function later(f) { if (modal.visible) pending.push(f); else f() }
    function error(text) { modal.ask({ title: "Hiba", body: text, buttons: [{ label: "OK" }] }) }
    function refreshBoth() { leftModel.refresh(); rightModel.refresh() }

    // mentetlen szöveg esetén előbb kérdez
    function guard(panel, then) {
        if (!panel.dirty) { then(); return }
        modal.ask({ title: "Mented a változásokat?", body: panel.viewPath, buttons: [
            { label: "Mentés", run: () => { if (panel.editor.save()) then() } },
            { label: "Elvetés", accent: Theme.magenta, run: () => { panel.editor.dirty = false; then() } },
            { label: "Mégse" } ] })
    }

    // megnyitás a túloldalon
    function openIn(from, path, forceText, keepFocus) {
        const target = other(from)
        const kind = forceText ? "text" : backend.kindOf(path)
        if (kind === "dir") return
        // az archívum a túloldalon mappaként nyílik meg
        if (kind === "archive" && !forceText && backend.browsable(path)) {
            guard(target, () => {
                if (!target.model.open(path)) { error("Nem tudom megnyitni: " + target.model.error); return }
                target.close()
                if (!keepFocus) { activePanel = target; target.focusContent() }
            })
            return
        }
        const show = () => {
            target.show(path, kind)
            if (!keepFocus) { activePanel = target; target.focusContent() }
        }
        if (target.viewPath === path && target.view === (kind === "other" || kind === "archive" ? "info" : kind)) {
            if (!keepFocus) { activePanel = target; target.focusContent() }
        } else guard(target, show)
    }
    function activate(panel, item) {
        if (item.isDir) panel.model.open(item.path)
        else openIn(panel, item.path, false, false)
    }
    function closeView(panel) {
        guard(panel, () => {
            if (fullPanel === panel) setFull(null)
            panel.close()
            activePanel = other(panel).view === "" ? other(panel) : panel
            refocus()
        })
    }
    // lapozás a forráslista azonos típusú fájljai között
    function step(panel, dir) {
        const src = other(panel)
        const m = src.model
        let row = -1
        const count = src.model.rowCount()
        for (let i = 0; i < count; i++) if (m.get(i).path === panel.viewPath) { row = i; break }
        if (row < 0) return
        for (let n = 1; n < count; n++) {
            const i = ((row + dir * n) % count + count) % count
            const it = m.get(i)
            if (!it.isDir && backend.kindOf(it.path) === panel.view) {
                panel.show(it.path, panel.view)
                src.list.current = i
                return
            }
        }
    }
    function setFull(panel) {
        fullPanel = panel
        visibility = panel ? Window.FullScreen : Window.Windowed
    }

    function view(forceText) {
        const s = source(), it = s.list.currentItem_()
        if (it.path && !it.isDir) openIn(s, it.path, forceText, false)
    }
    function transfer(move, sources, dest) {
        const s = source()
        const paths = sources || s.model.selection(s.list.current)
        if (!paths.length) return
        const single = paths.length === 1
        const what = single ? "„" + paths[0].split("/").pop() + "”" : paths.length + " elem"
        modal.ask({ title: what + (move ? " mozgatása ide:" : " másolása ide:"), input: dest || other(s).model.path, buttons: [
            { label: move ? "Mozgatás" : "Másolás", run: (d) => {
                if (!d.startsWith("/") && !d.startsWith("~")) { error("Teljes útvonalat adj meg."); return }
                enqueue(move ? "move" : "copy", paths, d) } },
            { label: "Mégse" } ] })
    }
    function remove(permanent) {
        const s = source(), paths = s.model.selection(s.list.current)
        if (!paths.length) return
        const packed = paths.some(p => backend.isVirtual(p))
        if (packed) permanent = true
        const list = paths.slice(0, 8).map(p => p.split("/").pop()).join("\n") + (paths.length > 8 ? "\n… és még " + (paths.length - 8) : "")
        modal.ask({ title: packed ? "Törlöd a ZIP-ből? Nem vonható vissza!" : permanent ? "VÉGLEG törlöd? Nem vonható vissza!" : "A Kukába dobod?", body: list, focus: permanent ? 1 : 0, buttons: [
            { label: permanent ? "Végleges törlés" : "Kukába", accent: Theme.magenta, run: () => enqueue(permanent ? "delete" : "trash", paths, "") },
            { label: "Mégse" } ] })
    }
    function pack() {
        const s = source(), paths = s.model.selection(s.list.current)
        if (!paths.length) return
        const first = paths[0].split("/").pop()
        const stem = paths.length === 1 ? first.replace(/(?!^)\.[^.]*$/, "") : s.model.path.split("/").pop() || "csomag"
        const folder = other(s).model.path
        modal.ask({ title: "Becsomagolás (.zip, .7z vagy .tar.gz)", input: (folder === "/" ? "" : folder) + "/" + stem + ".zip", buttons: [
            { label: "Becsomagol", run: (t) => {
                if (!t.startsWith("/") && !t.startsWith("~")) { error("Teljes útvonalat adj meg."); return }
                enqueue("pack", paths, t) } },
            { label: "Mégse" } ] })
    }
    function unpack() {
        const s = source()
        const paths = s.model.selection(s.list.current).filter(p => backend.browsable(p))
        if (!paths.length) { error("Jelölj ki egy archívumot (zip, jar, 7z, rar, tar…). A ZIP-en belüli fájlokat F5-tel másolhatod ki."); return }
        modal.ask({ title: "Kicsomagolás ide (archívumonként új mappába):", input: other(s).model.path, buttons: [
            { label: "Kicsomagol", run: (d) => {
                if (!d.startsWith("/") && !d.startsWith("~")) { error("Teljes útvonalat adj meg."); return }
                enqueue("unpack", paths, d) } },
            { label: "Mégse" } ] })
    }
    function rename() {
        const s = source(), it = s.list.currentItem_()
        if (!it.path || it.name === "..") return
        modal.ask({ title: "Átnevezés", input: it.name, selectStem: !it.isDir, buttons: [
            { label: "Átnevezés", run: (name) => {
                const e = backend.rename(it.path, name)
                if (e) error(e); else s.model.refreshTo(name) } },
            { label: "Mégse" } ] })
    }
    function create(isDir) {
        const s = source()
        modal.ask({ title: isDir ? "Új mappa" : "Új fájl", input: "", buttons: [
            { label: "Létrehozás", run: (name) => {
                const e = backend.create(s.model.path, name, isDir)
                if (e) { error(e); return }
                s.model.refreshTo(name)
                if (!isDir) openIn(s, s.model.path + (s.model.path === "/" ? "" : "/") + name, true, false) } },
            { label: "Mégse" } ] })
    }
    function enqueue(op, paths, dest) {
        leftModel.markAll(false); rightModel.markAll(false)
        backend.start(op, paths, dest, "")
    }
    function askConflict() {
        const info = backend.conflictInfo()
        const buttons = [
            { label: "Kihagy", run: () => backend.resolve("skip", false) },
            { label: "Mind kihagy", run: () => backend.resolve("skip", true) },
            { label: "Felülír", accent: Theme.magenta, run: () => backend.resolve("overwrite", false) },
            { label: "Mind felülír", accent: Theme.magenta, run: () => backend.resolve("overwrite", true) } ]
        if (info.detailed) buttons.push(
            { label: "Mindkettő marad", run: () => backend.resolve("rename", false) },
            { label: "Mind: csak a frissebb", run: () => backend.resolve("newer", true) })
        buttons.push({ label: "Megszakít", run: () => backend.cancel() })
        modal.ask({ title: "Már létezik. Felülírjam?", body: info.text, focus: 0, cancel: () => backend.cancel(), buttons: buttons })
    }
    function compareFolders() { comparer.open(leftModel.path, rightModel.path, source().model.showHidden) }
    function compareFiles() {
        const s = source(), marked = s.model.selection(s.list.current)
        let pair = marked
        if (marked.length !== 2) {
            const a = left.list.currentItem_(), b = right.list.currentItem_()
            pair = a.path && b.path && !a.isDir && !b.isDir ? [a.path, b.path] : []
        }
        if (pair.length !== 2 || pair[0] === pair[1]) { error("Jelölj ki két fájlt egy oldalon, vagy állj mindkét oldalon egy-egy fájlra."); return }
        differ.open(pair[0], pair[1])
    }
    function connectServer() { netDialog.open() }
    function showMachines() {
        const s = source(), it = s.list.currentItem_()
        const iso = it.path && !it.isDir && it.name.toLowerCase().endsWith(".iso") && !backend.isVirtual(it.path) ? it.path : ""
        vms.open(backend.isVirtual(s.model.path) ? "" : s.model.path, iso)
    }
    function sendPhone() {
        const s = source(), paths = s.model.selection(s.list.current)
        if (!paths.length) { error("Jelölj ki fájlt, amit a telefonra küldjek."); return }
        const devices = backend.bluetoothDevices()
        if (!devices.length) { error("Nincs párosított telefon (vagy ki van kapcsolva a Bluetooth). A blueman-manager programmal párosíthatsz."); return }
        const send = (mac) => {
            const e = backend.sendBluetooth(paths, mac)
            if (e) error(e); else s.model.markAll(false)
        }
        if (devices.length === 1) { send(devices[0].mac); return }
        const buttons = devices.map(d => ({ label: d.name, run: () => send(d.mac) }))
        buttons.push({ label: "Mégse" })
        modal.ask({ title: "Melyik eszközre küldjem?", buttons: buttons })
    }
    function newTab() { const s = source(); s.model.newTab(); activePanel = s; s.focusContent() }
    function closeTab() { const s = source(); s.model.closeTab(s.model.tab); refocus() }
    function invertMarks() { source().model.invertMarks(); refocus() }
    function back() { source().model.back(); refocus() }
    function forward() { source().model.forward(); refocus() }
    function favorite(path) { backend.toggleFavorite(path || source().model.path); refocus() }
    function clip(cut) { const s = source(); backend.clip(s.model.selection(s.list.current), cut); refocus() }
    function paste(folder) {
        const e = backend.paste(folder || source().model.path)
        if (e) error(e)
    }
    function copyPaths() {
        const s = source(), paths = s.model.selection(s.list.current)
        if (paths.length) backend.copyText(paths.join("\n"))
        refocus()
    }
    function properties() {
        const s = source(), it = s.list.currentItem_()
        const path = it.path && it.name !== ".." ? it.path : s.model.path
        if (backend.isVirtual(path)) { error("Archívumon belül nincs tulajdonság-ablak."); return }
        const p = backend.properties(path)
        if (p.error) { error(p.error); return }
        const o = { title: path.split("/").pop() || "/", body: p.text, buttons: [{ label: "OK" }] }
        if (p.editable) {
            o.body = p.text + "\n\nJogok számmal (átírhatod):"
            o.input = p.mode
            o.buttons = [{ label: "Mentés", run: (mode) => {
                if (mode === p.mode) return
                const e = backend.chmod(path, mode)
                if (e) error(e); else refreshBoth() } }, { label: "Mégse" }]
        }
        modal.ask(o)
    }
    function markPattern(on) {
        const s = source()
        modal.ask({ title: on ? "Kijelölés minta szerint" : "Kijelölés megszüntetése minta szerint", body: "Például: *.jpg;*.png", input: "*.*", buttons: [
            { label: on ? "Kijelöl" : "Megszüntet", run: (p) => s.model.markPattern(p === "*.*" ? "*" : p, on) },
            { label: "Mégse" } ] })
    }
    function find() {
        const s = source()
        finder.open(s.model.path, s.model.showHidden)
    }
    // találat megmutatása: a mappája az aktív listában, a kurzor rajta
    function reveal(folder, name) {
        const s = source()
        activePanel = s
        if (!s.model.open(folder)) { error("Nem tudom megnyitni: " + s.model.error); return }
        s.model.refreshTo(name)
        s.focusContent()
    }
    function multiRename() {
        const s = source(), paths = s.model.selection(s.list.current)
        if (!paths.length) return
        if (paths.some(p => backend.isVirtual(p))) { error("Archívumon belül nem tudok csoportosan átnevezni."); return }
        renamer.open(paths)
    }
    function dropped(urls, dest, move) {
        if (blocked) return
        const paths = []
        for (const u of urls) {
            const t = u.toString()
            if (!t.startsWith("file://")) continue
            const p = decodeURIComponent(t.slice(7))
            if (p.slice(0, p.lastIndexOf("/")) !== dest && p !== dest) paths.push(p)
        }
        if (paths.length) transfer(move, paths, dest)
    }

    onClosing: (e) => {
        if (quitting) return
        if (backend.busy) {
            e.accepted = false
            modal.ask({ title: "Még dolgozom a háttérben. Megszakítsam és kilépjek?", body: win.progressName, focus: 1, buttons: [
                { label: "Megszakít és kilép", accent: Theme.magenta, run: () => { backend.cancelAll(); win.quitting = true; win.close() } },
                { label: "Folytatja" } ] })
            return
        }
        const dirty = left.dirty ? left : right.dirty ? right : null
        if (dirty) {
            e.accepted = false
            guard(dirty, () => { dirty.close(); win.close() })
        }
    }

    Connections {
        target: backend
        function onJobProgress(v, name) { win.progress = v; win.progressName = name }
        function onJobConflict(path) { win.later(win.askConflict) }
        function onJobDone(message) {
            win.progress = 0; win.progressName = ""
            win.refreshBoth()
            // ha a megnézett fájl eltűnt, zárjuk a nézőt
            for (const p of [left, right]) if (p.view !== "" && !p.dirty && backend.kindOf(p.viewPath) === "other" && p.view !== "info") win.closeView(p)
            if (message) win.later(() => win.error(message))
        }
    }

    // --- billentyűk ---
    component Key: Shortcut { enabled: !win.blocked; context: Qt.WindowShortcut }
    Key { sequence: "Tab"; onActivated: { win.activePanel = win.other(win.activePanel); if (!win.fullPanel) win.refocus() } enabled: !win.blocked && !win.fullPanel }
    Key { sequence: "F1"; onActivated: help.clicked() }
    Key { sequence: "F2"; onActivated: win.rename() }
    Key { sequence: "F3"; onActivated: win.view(false) }
    Key { sequence: "F4"; onActivated: win.view(true) }
    Key { sequence: "F5"; onActivated: win.transfer(false) }
    Key { sequence: "Alt+F5"; onActivated: win.pack() }
    Key { sequence: "Alt+F9"; onActivated: win.unpack() }
    Key { sequence: "F6"; onActivated: win.transfer(true) }
    Key { sequence: "F7"; onActivated: win.create(true) }
    Key { sequence: "Shift+F4"; onActivated: win.create(false) }
    Key { sequence: "F8"; onActivated: win.remove(false) }
    Key { sequence: "Delete"; enabled: !win.blocked && win.activePanel.view === ""; onActivated: win.remove(false) }
    Key { sequence: "Shift+Delete"; enabled: !win.blocked && win.activePanel.view === ""; onActivated: win.remove(true) }
    Key { sequence: "F10"; onActivated: win.close() }
    Key { sequence: "Alt+F7"; onActivated: win.find() }
    Key { sequence: "Shift+F2"; onActivated: win.compareFolders() }
    Key { sequence: "Shift+F3"; onActivated: win.compareFiles() }
    Key { sequence: "Ctrl+N"; onActivated: win.connectServer() }
    Key { sequence: "Ctrl+B"; onActivated: win.sendPhone() }
    Key { sequence: "Ctrl+G"; onActivated: win.showMachines() }
    Key { sequence: "Alt+Left"; onActivated: win.back() }
    Key { sequence: "Alt+Right"; onActivated: win.forward() }
    Key { sequence: "Ctrl+D"; onActivated: win.favorite() }
    Key { sequence: "Alt+Return"; onActivated: win.properties() }
    Key { sequence: "Ctrl+M"; onActivated: win.multiRename() }
    Key { sequence: "Ctrl+J"; onActivated: win.markPattern(true) }
    Key { sequence: "Ctrl+Shift+J"; onActivated: win.markPattern(false) }
    Key { sequence: "Ctrl+I"; onActivated: win.invertMarks() }
    Key { sequence: "Ctrl+T"; onActivated: win.newTab() }
    Key { sequence: "Ctrl+W"; onActivated: win.closeTab() }
    Key { sequence: "Ctrl+Tab"; onActivated: win.source().model.stepTab(1) }
    Key { sequence: "Ctrl+Shift+Tab"; onActivated: win.source().model.stepTab(-1) }
    Key { sequence: "Ctrl+F12"; onActivated: backend.toggleClassic() }
    Key { sequence: "Ctrl+H"; onActivated: win.source().model.toggleHidden() }
    Key { sequence: "Ctrl+R"; onActivated: win.refreshBoth() }
    Key { sequence: "Ctrl+L"; onActivated: { const s = win.source(); win.activePanel = s; s.list.editPath() } }
    Key { sequence: "Ctrl+U"; onActivated: { const a = leftModel.path; leftModel.open(rightModel.path); rightModel.open(a) } }
    Key { sequence: "Ctrl+="; onActivated: { const s = win.source(); win.other(s).model.open(s.model.path) } }
    Key { sequence: "Ctrl+S"; enabled: !win.blocked && win.activePanel.view === "text"; onActivated: win.activePanel.editor.save() }
    Key { sequence: "Ctrl+F"; enabled: !win.blocked && win.activePanel.view === "text"; onActivated: win.activePanel.editor.openFind() }
    Key {
        sequence: "Escape"
        enabled: !win.blocked && win.activePanel.view !== ""
        onActivated: { if (win.fullPanel) { win.setFull(null); win.refocus() } else win.closeView(win.activePanel) }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: win.fullPanel ? 0 : Theme.classic ? 0 : 10
        spacing: Theme.classic ? 2 : 10

        ClassicBar {
            win: win
            visible: Theme.classic && !win.fullPanel
            Layout.fillWidth: true
        }
        Header {
            win: win
            visible: !Theme.classic && !win.fullPanel
            Layout.fillWidth: true
        }

        Item {
            id: panels
            Layout.fillWidth: true
            Layout.fillHeight: true
            property real split: 0.5
            component Side: Panel {
                id: side
                height: panels.height
                active: win.activePanel === side
                full: win.fullPanel === side
                visible: !win.fullPanel || full
                onActiveFocusChanged: if (activeFocus) win.activePanel = side
                onStep: (d) => win.step(side, d)
                onCloseRequested: win.closeView(side)
                onToggleFull: { win.activePanel = side; win.setFull(win.fullPanel ? null : side); side.focusContent() }
                list.onActivated: (item) => win.activate(side, item)
                onPatternRequested: (on) => win.markPattern(on)
                onPasteRequested: win.paste()
                onMenuRequested: (onItem) => { win.activePanel = side; context.show(onItem) }
                list.onDropped: (urls, dest, move) => win.dropped(urls, dest, move)
                // gyorsnézet: nyitott néző követi a kurzort
                list.onCursorMoved: follow.restart()
                property Timer follow: Timer {
                    interval: 180
                    onTriggered: {
                        const o = win.other(side), it = side.list.currentItem_()
                        if (win.activePanel !== side || o.view === "" || o.dirty || win.blocked || !it.path || it.isDir || it.path === o.viewPath) return
                        o.show(it.path, backend.kindOf(it.path))
                    }
                }
            }
            Side { id: left; model: leftModel; accent: Theme.cyan; x: 0; width: full ? panels.width : Math.round(panels.width * panels.split) - 5 }
            Side { id: right; model: rightModel; accent: Theme.magenta; x: full ? 0 : left.width + 10; width: full ? panels.width : panels.width - left.width - 10 }
            MouseArea {
                visible: !win.fullPanel
                x: left.width; width: 10; height: parent.height
                cursorShape: Qt.SplitHCursor
                onPositionChanged: (m) => panels.split = Math.max(0.25, Math.min(0.75, mapToItem(panels, m.x, 0).x / panels.width))
                onDoubleClicked: panels.split = 0.5
            }
        }

        // háttérműveletek
        Rectangle {
            visible: backend.busy && !win.fullPanel
            Layout.fillWidth: true
            implicitHeight: 34
            radius: Theme.classic ? 0 : 8
            color: Theme.surface; border.color: Theme.tint(Theme.cyan, 0.6)
            RowLayout {
                anchors { fill: parent; leftMargin: 12; rightMargin: 3 }
                spacing: 10
                Text { Layout.preferredWidth: 260; text: win.progressName || "Dolgozom…"; textFormat: Text.PlainText; elide: Text.ElideMiddle; color: Theme.text; font.pixelSize: 12 }
                Rectangle { Layout.fillWidth: true; implicitHeight: 6; radius: 3; color: Theme.line; Rectangle { width: parent.width * win.progress; height: 6; radius: 3; color: Theme.cyan } }
                Text { visible: backend.waiting > 0; text: "+" + backend.waiting + " a sorban"; color: Theme.dim; font.pixelSize: 11 }
                NButton { implicitHeight: 28; label: "Megszakít"; accent: Theme.magenta; onClicked: backend.cancel() }
                NButton { implicitHeight: 28; visible: backend.waiting > 0; label: "Mindet"; accent: Theme.magenta; onClicked: backend.cancelAll() }
            }
        }

        // alsó gombsor
        RowLayout {
            visible: !win.fullPanel
            Layout.fillWidth: true
            spacing: Theme.classic ? 1 : 6
            component Fn: NButton { Layout.fillWidth: true }
            Fn { id: help; hint: "F1"; label: Theme.classic ? "Súgó" : "Súgó"; onClicked: modal.ask({ title: "Billentyűk", buttons: [{ label: "OK" }], body:
                "Tab: panelváltás · Enter: megnyitás a túloldalon · Esc: néző bezárása\nBackspace: fel · gépelés: szűrés · Space/Insert: kijelölés · Ctrl+A: mind\nF2 átnevez · F3 néz · F4 szerkeszt · Shift+F4 új fájl · F5 másol · F6 mozgat\nAlt+F5 becsomagol · Alt+F9 kicsomagol · zip/jar: Enter a túloldalon mappaként nyílik meg\nF7 új mappa · F8/Del Kukába · Shift+Del végleges törlés · F10 kilépés\nAlt+F7 keresés · Ctrl+M csoportos átnevezés · Space mappánál méretet is számol\nNum + / − / * vagy Ctrl+J / Ctrl+Shift+J / Ctrl+I: kijelölés minta szerint, megfordítás\nCtrl+T új fül · Ctrl+W fül bezárása · Ctrl+Tab következő fül\nAlt+← / → vissza, előre · Ctrl+D kedvenc (★-on jobbklikk: törlés)\nCtrl+C / X / V vágólap · jobbklikk: menü · Alt+Enter tulajdonságok\nShift+F2 mappák összevetése, szinkron · Shift+F3 két fájl összevetése · Ctrl+N hálózat · Ctrl+B küldés telefonra (Bluetooth) · Ctrl+G virtuális gépek\nCtrl+L útvonal · Ctrl+H rejtett fájlok · Ctrl+U panelcsere · Ctrl+= azonos mappa\nCtrl+F12: cyber / klasszikus kinézet\\nCtrl+Enter: külső app · videó: Space, nyilak, F teljes képernyő, M némítás\nkép: nyilak lapoznak, +/−/0 nagyítás, R forgatás" }) }
            Fn { hint: "F2"; label: Theme.classic ? "Átnevezés" : "Átnevez"; onClicked: win.rename() }
            Fn { hint: "F3"; label: Theme.classic ? "Nézet" : "Néz"; onClicked: win.view(false) }
            Fn { hint: "F4"; label: Theme.classic ? "Szerkesztés" : "Szerkeszt"; onClicked: win.view(true) }
            Fn { hint: "F5"; label: Theme.classic ? "Másolás" : "Másol"; onClicked: win.transfer(false) }
            Fn { hint: "F6"; label: Theme.classic ? "Mozgatás" : "Mozgat"; onClicked: win.transfer(true) }
            Fn { hint: "F7"; label: Theme.classic ? "Új könyvtár" : "Új mappa"; onClicked: win.create(true) }
            Fn { visible: !Theme.classic; hint: "Alt+F5"; label: "Tömörít"; onClicked: win.pack() }
            Fn { visible: !Theme.classic; hint: "Alt+F9"; label: "Kibont"; onClicked: win.unpack() }
            Fn { hint: "F8"; label: Theme.classic ? "Törlés" : "Törlés"; accent: Theme.magenta; onClicked: win.remove(false) }
        }
    }

    ContextMenu { id: context; win: win; onClosed: Qt.callLater(() => { if (!win.blocked) win.refocus() }) }
    SearchDialog {
        id: finder
        anchors.fill: parent
        onClosed: Qt.callLater(win.refocus)
        onPicked: (folder, name) => Qt.callLater(win.reveal, folder, name)
    }
    RenameDialog {
        id: renamer
        anchors.fill: parent
        onClosed: Qt.callLater(win.refocus)
        onApplied: (message) => {
            leftModel.markAll(false); rightModel.markAll(false)
            win.refreshBoth()
            if (message) Qt.callLater(win.error, message)
        }
    }
    CompareDialog {
        id: comparer
        anchors.fill: parent
        onClosed: Qt.callLater(win.refocus)
        onSyncRequested: (pairs) => backend.sync(pairs)
    }
    DiffDialog { id: differ; anchors.fill: parent; onClosed: Qt.callLater(win.refocus) }
    NetDialog {
        id: netDialog
        anchors.fill: parent
        onClosed: Qt.callLater(win.refocus)
        onOpened: (path) => Qt.callLater(() => { const p = win.source(); win.activePanel = p; p.model.open(path); p.focusContent() })
    }
    VmDialog {
        id: vms
        anchors.fill: parent
        onClosed: Qt.callLater(win.refocus)
        onOpenFolder: (path) => Qt.callLater(() => { const p = win.source(); win.activePanel = p; if (!p.model.open(path)) win.error("Nem tudom megnyitni: " + path); else p.focusContent() })
    }
    Modal {
        id: modal
        anchors.fill: parent
        onClosed: Qt.callLater(() => {
            if (modal.visible) return
            if (win.pending.length) win.pending.shift()()
            else if (!win.blocked) win.refocus()
        })
    }

    Component.onCompleted: left.focusContent()
}
