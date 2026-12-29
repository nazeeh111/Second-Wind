"""Durable runner for the locked follow-up. A completed input can be verified and reused."""

import json
import sqlite3
import zlib
from hashlib import sha256
from pathlib import Path
from struct import pack

from secondwind import codec, retry, transfer

from . import followup


def lock():
    files = [Path(m.__file__) for m in (followup, codec, retry, transfer)]
    files.extend([retry.WEIGHTS / "signal.json", followup.CONFIRM, followup.ROOT / "test.i16"])
    stamp = sha256(zlib.ZLIB_RUNTIME_VERSION.encode())
    for file in files:
        stamp.update(file.read_bytes())
    return stamp.hexdigest()


def run():
    folder = Path(".work")
    folder.mkdir(exist_ok=True)
    key = lock()
    target = folder / ("follow-" + key[:12] + ".sqlite")
    db = sqlite3.connect(target)
    old = followup.score
    try:
        db.execute(
            "CREATE TABLE IF NOT EXISTS scores(words BLOB PRIMARY KEY, answer TEXT NOT NULL)"
        )
        row = db.execute("SELECT words,answer FROM scores ORDER BY rowid DESC LIMIT 1").fetchone()
        if row:
            from struct import unpack

            if old(unpack("<128h", row[0])) != json.loads(row[1]):
                raise ValueError("Last completed measurement no longer reproduces.")
        committed = db.execute("SELECT count(*) FROM scores").fetchone()[0]
        print("Checked", key, "completed inputs", committed, flush=True)

        def remember(seq):
            bits = pack("<128h", *seq)
            cache = db.execute("SELECT answer FROM scores WHERE words=?", (bits,)).fetchone()
            if cache:
                return json.loads(cache[0])
            result = old(seq)
            db.execute("INSERT INTO scores VALUES(?,?)", (bits, json.dumps(result)))
            if db.total_changes % 32 == 0:
                db.commit()
            return result

        followup.score = remember
        followup.run()
        db.commit()
    finally:
        followup.score = old
        db.close()


if __name__ == "__main__":
    run()
