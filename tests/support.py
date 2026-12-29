"""Use isolated files and check cleanup even where directory removal is restricted."""

import tempfile
import warnings
from pathlib import Path


def scratch(case):
    root = Path(tempfile.mkdtemp(prefix="second-wind-check-"))

    def cleanup():
        for f in root.rglob("*"):
            if f.is_file() or f.is_symlink():
                f.unlink()
        if any(p.is_file() or p.is_symlink() for p in root.rglob("*")):
            raise AssertionError("A scratch file was not removed")
        for p in sorted([root, *root.rglob("*")], reverse=True):
            try:
                p.rmdir()
            except PermissionError:
                warnings.warn(
                    "Empty test directories retained because the filesystem blocks rmdir.",
                    RuntimeWarning,
                )

    case.addCleanup(cleanup)
    return root
