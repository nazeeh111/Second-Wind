"""Local, page-preserving reading of text PDFs. Page text can only propose a lead."""

import base64
import json
import os
import re
import subprocess
import sys
from datetime import date
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from .schema import check, string, validate

SIZE_LIMIT = 8_000_000
TEXT_LIMIT = 1_500_000
PAGE_LIMIT = 120


def decode_pdf(text):
    check(
        isinstance(text, str) and len(text) <= 4 * ((SIZE_LIMIT + 2) // 3),
        "Supply a PDF up to 8 MB.",
    )
    try:
        return base64.b64decode(text, validate=True)
    except ValueError as exc:
        raise ValueError("Invalid PDF upload.") from exc


def python_pages(data):
    """Optional extraction backend where pypdf is installed."""
    from pypdf import PdfReader

    doc = PdfReader(BytesIO(data))
    check(
        not doc.is_encrypted and 1 <= len(doc.pages) <= PAGE_LIMIT, "Use a short, unencrypted PDF."
    )
    total = 0
    pages = []
    for page in doc.pages:
        text = page.extract_text() or ""
        total += len(text.encode("utf-8"))
        check(total <= TEXT_LIMIT, "Too much page text.")
        pages.append(text)
    return pages


def worker():
    try:
        data = sys.stdin.buffer.read(SIZE_LIMIT + 1)
        check(len(data) <= SIZE_LIMIT, "File too large.")
        print(json.dumps(python_pages(data), ensure_ascii=False))
    except ImportError:
        sys.exit(3)
    except Exception:
        sys.exit(2)


def extract_pages(data):
    check(
        isinstance(data, bytes) and 0 < len(data) <= SIZE_LIMIT and data.startswith(b"%PDF-"),
        "Choose a readable PDF up to 8 MB.",
    )
    try:
        cmd = [sys.executable, "-B", "-m", "secondwind.papers"]
        if sys.platform == "darwin" and Path("/usr/bin/swift").is_file():
            cmd = ["/usr/bin/swift"]
            cache = os.environ.get("SWIFT_MODULECACHE_PATH")
            if cache:
                cmd.extend(["-module-cache-path", cache])
            cmd.append(str(Path(__file__).with_name("PageText.swift")))
        run = subprocess.run(cmd, input=data, capture_output=True, timeout=240)
        # Only a missing backend can select a fallback. Do not try to work around
        # an encrypted document or an extraction size limit.
        unavailable = (
            run.returncode and cmd[0] == "/usr/bin/swift" and b"xcode-select:" in run.stderr
        )
        if unavailable:
            run = subprocess.run(
                [sys.executable, "-B", "-m", "secondwind.papers"],
                input=data,
                capture_output=True,
                timeout=90,
            )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("PDF extraction timed out. Export fewer pages or use plain text.") from exc
    check(
        run.returncode != 3, "Use macOS Swift with PDFKit, install pypdf, or import a text export."
    )
    check(
        run.returncode == 0,
        "Could not read the PDF. Use 1 to 120 unencrypted pages containing text.",
    )
    pages = json.loads(run.stdout)
    check(
        isinstance(pages, list)
        and 1 <= len(pages) <= PAGE_LIMIT
        and all(isinstance(p, str) for p in pages)
        and sum(len(p.encode("utf-8")) for p in pages) <= TEXT_LIMIT,
        "Too much extracted text. Choose a shorter paper.",
    )
    return pages


def records(name, data, pages):
    label = Path(name).name
    string(label, "a PDF filename", 400)
    digest = sha256(data).hexdigest()
    result = []
    empty = []
    today = date.today().isoformat()
    for page, text in enumerate(pages, 1):
        text = " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", text).split())
        if not text:
            empty.append(page)
            continue
        # Preserve long pages in multiple records without dropping an equation or a digit.
        chunks = []
        while len(text) > 16000:
            cut = text.rfind(" ", 0, 16001)
            if cut <= 0:
                cut = 16000
            chunks.append(text[:cut])
            text = text[cut:].lstrip()
        if text:
            chunks.append(text)
        for j, piece in enumerate(chunks, 1):
            where = f"p. {page} of {len(pages)}" + (
                f" · part {j} of {len(chunks)}" if len(chunks) > 1 else ""
            )
            result.append(
                validate(
                    dict(
                        id=f"feed.pdf.{digest}.{page}.{j}",
                        type="evidence",
                        grade="lead",
                        field="Paper",
                        date=today,
                        title=label[:330] + " · " + where,
                        text=piece,
                        source=f"Local PDF · {label} · {where} · SHA-256 {digest}",
                    )
                )
            )
    check(result, "No embedded text found. Use a searchable PDF or a checked text export.")
    return result, empty


def import_pdf(book, name, data, expected=None):
    pages = extract_pages(data)
    batch, empty = records(name, data, pages)
    # A renamed byte-identical PDF retains the first name and arrival on each page.
    previous = {record["id"]: record for record in book.all()}
    for j, new in enumerate(batch):
        old = previous.get(new["id"])
        if old is not None and old.get("text") == new["text"] and old.get("grade") == "lead":
            batch[j] = old
    receipt = book.add(batch, expected, imported=True)
    receipt["paper"] = dict(pages=len(pages), no_text=empty, sha256=sha256(data).hexdigest())
    return receipt


if __name__ == "__main__":
    worker()
