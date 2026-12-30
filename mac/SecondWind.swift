import AppKit
import Foundation
import WebKit

// The view only exchanges JSON with its own child. No socket, navigation or page scripts
// from outside this project are needed to run the notebook.
enum Failure: LocalizedError {
    case message(String)
    var errorDescription: String? {
        switch self { case .message(let text): return text }
    }
}

final class Notebook {
    private let child = Process()
    private let input = Pipe()
    private let output = Pipe()
    private let queue = DispatchQueue(label: "SecondWind.requests")
    private var buffer = Data()

    init(root: String) throws {
        child.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        child.arguments = ["python3", "-u", "-B", "-m", "secondwind.desktop",root]
        child.standardInput = input
        child.standardOutput = output
        try child.run()
    }

    func call(_ message: Any) throws -> String {
        var payload = try JSONSerialization.data(withJSONObject: message)
        payload.append(10)
        try input.fileHandleForWriting.write(contentsOf: payload)
        while buffer.firstIndex(of: 10) == nil {
            let next = output.fileHandleForReading.availableData
            if next.isEmpty { throw Failure.message("Notebook process stopped. Check the startup window.") }
            buffer.append(next)
        }
        let end = buffer.firstIndex(of: 10)!
        let reply = String(decoding: buffer.prefix(upTo: end), as: UTF8.self)
        buffer.removeSubrange(buffer.startIndex...end)
        return reply
    }

    func request(_ body: Any, _ done: @escaping (Any?, String?) -> Void) {
        queue.async {
            do {
                let response = try self.call(body)
                DispatchQueue.main.async { done(response,nil) }
            } catch {
                let reason = error.localizedDescription
                DispatchQueue.main.async { done(nil,reason) }
            }
        }
    }

    func close() {
        try? input.fileHandleForWriting.close()
        if child.isRunning { child.terminate() }
    }
}

final class App: NSObject, NSApplicationDelegate, WKScriptMessageHandlerWithReply, WKNavigationDelegate, WKUIDelegate {
    let book: Notebook
    let checkPath: String?
    var window: NSWindow!
    var view: WKWebView!
    var tries = 0
    init(_ book: Notebook, checkPath: String?) {
        self.book = book
        self.checkPath = checkPath
    }

    private func installMenus() {
        let bar = NSMenu()
        func menu(_ name: String) -> NSMenu {
            let head = NSMenuItem(title: name, action: nil, keyEquivalent: "")
            bar.addItem(head)
            let child = NSMenu(title: name)
            head.submenu = child
            return child
        }
        let app = menu("Second Wind")
        app.addItem(withTitle: "Hide Second Wind", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(.separator())
        app.addItem(withTitle: "Quit Second Wind", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let file = menu("File")
        file.addItem(withTitle: "Close Window", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        let edit = menu("Edit")
        edit.addItem(withTitle: "Undo", action: Selector(("undo:")), keyEquivalent: "z")
        edit.addItem(withTitle: "Redo", action: Selector(("redo:")), keyEquivalent: "Z")
        edit.addItem(.separator())
        for (title, key, action) in [("Cut", "x", "cut:"), ("Copy", "c", "copy:"),
                                     ("Paste", "v", "paste:"), ("Select All", "a", "selectAll:")] {
            edit.addItem(withTitle: title, action: NSSelectorFromString(action), keyEquivalent: key)
        }
        let windowMenu = menu("Window")
        windowMenu.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        NSApp.windowsMenu = windowMenu
        NSApp.mainMenu = bar
    }

    func applicationDidFinishLaunching(_ note: Notification) {
        if checkPath == nil { installMenus() }
        let c = WKWebViewConfiguration()
        c.websiteDataStore = .nonPersistent()
        c.userContentController.addScriptMessageHandler(self,contentWorld:.page,name:"secondwind")
        let width = Double(ProcessInfo.processInfo.environment["SW_WIDTH"] ?? "1360") ?? 1360
        let height = Double(ProcessInfo.processInfo.environment["SW_HEIGHT"] ?? "880") ?? 880
        let size = NSRect(x:0,y:0,width:width,height:height)
        window = NSWindow(contentRect:size,styleMask:[.titled,.closable,.resizable,.miniaturizable],
                          backing:.buffered,defer:false)
        window.title = "Second Wind"
        window.minSize = NSSize(width:340,height:480)
        view = WKWebView(frame:size,configuration:c)
        view.navigationDelegate = self
        view.uiDelegate = self
        window.contentView = view
        window.center()
        if checkPath == nil {
            window.makeKeyAndOrderFront(nil)
            NSApp.activate(ignoringOtherApps:true)
        }
        book.request(["url":"document"]) { raw,error in
            guard let json = raw as? String,
                  let object = try? JSONSerialization.jsonObject(with:Data(json.utf8)) as? [String:Any],
                  let html = object["value"] as? String else {
                self.fail(error ?? "Cannot load the notebook document.")
                return
            }
            self.view.loadHTMLString(html,baseURL:nil)
        }
    }

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?,String?) -> Void) {
        guard message.frameInfo.isMainFrame,let object = message.body as? [String:Any],
              let route = object["url"] as? String else {
            replyHandler(nil,"Invalid notebook message.")
            return
        }
        if route == "save",let data = object["text"] as? String {
            let panel = NSSavePanel()
            let file = object["file"] as? String ?? ""
            let allowed = ["project-brief.md", "second-wind.json", "selected-packets.json", "second-wind-project.json",
                           "study.screen.csv", "study.readings.csv", "study.proof.json"]
            panel.nameFieldStringValue = allowed.contains(file) ? file : "second-wind.json"
            panel.beginSheetModal(for: window) { response in
                guard response == .OK,let url = panel.url else { replyHandler("cancelled",nil);return }
                do {
                    try data.write(to:url,atomically:true,encoding:.utf8)
                    replyHandler("saved",nil)
                } catch {
                    replyHandler(nil,error.localizedDescription)
                }
            }
            return
        }
        guard route.hasPrefix("/api/") else { replyHandler(nil,"Unsupported request.");return }
        book.request(object,replyHandler)
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo,completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.beginSheetModal(for:window) { result in completionHandler(result == .OK ? panel.urls:nil) }
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url else { decisionHandler(.cancel);return }
        if url.scheme == "about" { decisionHandler(.allow);return }
        if navigationAction.navigationType == .linkActivated && ["https","http"].contains(url.scheme ?? "") {
            NSWorkspace.shared.open(url)
        }
        decisionHandler(.cancel)
    }

    func webView(_ webView: WKWebView,didFinish navigation:WKNavigation!) {
        if checkPath != nil { capture() }
    }

    func capture() {
        guard let path = checkPath else {return}
        tries += 1
        if tries > 120 { fail("The notebook never became ready."); return }
        DispatchQueue.main.asyncAfter(deadline:.now()+0.2) {
            self.view.evaluateJavaScript("document.body.dataset.ready === 'true' && document.fonts.status === 'loaded'") { ready, error in
                guard ready as? Bool == true else { self.capture(); return }
                self.view.takeSnapshot(with:nil) { image,error in
                    guard let tiff = image?.tiffRepresentation, let bitmap = NSBitmapImageRep(data:tiff),
                          let png = bitmap.representation(using:.png,properties:[:]) else {
                        self.fail(error?.localizedDescription ?? "Empty snapshot.");return
                    }
                    do {
                        try png.write(to:URL(fileURLWithPath:path))
                        print("Saved",path)
                        NSApp.terminate(nil)
                    } catch {self.fail(error.localizedDescription)}
                }
            }
        }
    }

    func fail(_ message: String) {
        FileHandle.standardError.write(Data((message+"\n").utf8))
        if checkPath == nil {
            let dialog=NSAlert()
            dialog.messageText="Could not open Second Wind"
            dialog.informativeText=message
            dialog.runModal()
        }
        book.close()
        exit(1)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool {true}
    func applicationWillTerminate(_ notification: Notification) {book.close()}
}

do {
    let args=CommandLine.arguments
    let test = ["--check","--snapshot"].contains(args.dropFirst().first ?? "")
    let book = try Notebook(root:test ? ".work/native-check-v2" : ".state")
    if args.dropFirst().first == "--check" {
        let response=try book.call(["url":"/api/state?space=examples"])
        let object=try JSONSerialization.jsonObject(with:Data(response.utf8)) as? [String:Any]
        guard let value=object?["value"] as? [String:Any],let ids=value["ideas"] as? [[String:Any]],
              ids.contains(where: { item in
                 let record = item["idea"] as? [String: Any]
                 return record?["id"] as? String == "stars" && item["status"] as? String == "passed"
              }) else {
            throw Failure.message("The desktop check did not recover the interferometry example.")
        }
        print("Desktop bridge read",ids.count,"projects")
        book.close()
    } else {
        let snapshot=(args.count==3 && args[1]=="--snapshot") ? args[2]:nil
        let app=NSApplication.shared
        let delegate=App(book,checkPath:snapshot)
        app.setActivationPolicy(snapshot == nil ? .regular:.accessory)
        app.delegate=delegate
        app.run()
    }
} catch {
    FileHandle.standardError.write(Data((error.localizedDescription+"\n").utf8))
    exit(1)
}
