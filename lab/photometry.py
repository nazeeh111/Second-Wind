"""Extract numeric Hipparcos measurements from pinned, public NStED tables."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "inputs"
REVISION = "85dd29136c942f40d510575999dfa69c215849c9"
ORIGIN = "https://raw.githubusercontent.com/lordbadri/hipparcos_star_data/" + REVISION + "/hip_planet_host_data/"


def catalogue():
    with (INPUT / "orbits.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def generate(folder, download=False):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["hip", "bjd", "magnitude", "flag", "accepted"])
    manifest = {"origin": ORIGIN, "source": "ESA SP-1200 (1997) via NStED", "files": {}}
    names = (INPUT / "photometry.json", INPUT / "photometry.csv")
    prior = json.loads(names[0].read_text()) if names[0].exists() else {}
    for solution in catalogue():
        hip = solution["hip"]
        name = f"HIP{int(hip):07d}_1.tbl"
        path = folder / name
        if download and not path.is_file():
            folder.mkdir(parents=True, exist_ok=True)
            with urlopen(ORIGIN + name, timeout=60) as r:
                raw = r.read(100_000)
            if prior and prior["files"][hip]["sha256"] != sha256(raw).hexdigest():
                raise ValueError("Downloaded table differs from the pinned source.")
            path.write_bytes(raw)
        raw = path.read_bytes()
        rows = []
        fields = {}
        for line in raw.decode("ascii").splitlines():
            line = line.strip()
            if line.startswith("\\") and "=" in line:
                key, val = line[1:].split("=", 1)
                fields[key.strip()] = val.strip().strip('"')
            if line and line[0].isdigit():
                t, m, e, flag, accepted = line.split()
                if accepted not in ("0", "1") or int(flag) < 0:
                    raise ValueError("Unexpected quality flag.")
                rows.append((t, m, flag, accepted))
        expected = dict(STAR_ID="HIP "+hip, PUBLIC="Y", NUMBER_OF_POINTS=str(len(rows)),
                        TELESCOPE="Hipparcos Satellite", TIME_REFERENCE_FRAME="BJD",
                        Y_AXIS="Magnitude", Y_AXIS_UNITS="mag")
        if any(fields.get(k) != v for k, v in expected.items()):
            raise ValueError("Unexpected data in " + name)
        for row in rows:
            writer.writerow([hip, *row])
        manifest["files"][hip] = dict(filename=name, sha256=sha256(raw).hexdigest(), total=len(rows),
                                      accepted=sum(r[-1] == "1" for r in rows))
    payload = out.getvalue().encode("ascii")
    manifest["extracted_sha256"] = sha256(payload).hexdigest()
    saved = [(names[0],(json.dumps(manifest, indent=2)+"\n").encode()), (names[1],payload)]
    for path, blob in saved:
        if path.exists() and path.read_bytes() != blob:
            raise ValueError(f"Rebuilt {path.name} differs from archive")
    for path, blob in saved:
        if not path.exists():
            path.write_bytes(blob)
    print("Host tables", len(manifest["files"]), manifest["extracted_sha256"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=ROOT/".work"/"sky")
    cli.add_argument("--download", action="store_true")
    options = cli.parse_args()
    generate(options.folder, options.download)
