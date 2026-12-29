// Read text streams only. No hyperlinks, actions, attachments or layouts are opened.
import Foundation
import PDFKit

func reject(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(2)
}

let input = FileHandle.standardInput.readDataToEndOfFile()
guard input.count <= 8_000_000, let document = PDFDocument(data: input),
      !document.isEncrypted, (1...120).contains(document.pageCount)
else {reject("Choose an unencrypted PDF of 1 to 120 pages.")}
var total=0
var pages: [String] = []
for i in 0..<document.pageCount {
    guard let page=document.page(at: i) else {reject("Unreadable page.")}
    let text=page.string ?? ""
    total+=text.utf8.count
    if total>1_500_000 {reject("Export a smaller selection of pages.")}
    pages.append(text)
}
do {
    let encoded = try JSONSerialization.data(withJSONObject: pages)
    try FileHandle.standardOutput.write(contentsOf: encoded)
} catch {
    reject("Could not read embedded PDF text.")
}
