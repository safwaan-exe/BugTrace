"""Remove expired disposable workspaces after the engine has been stopped."""

import argparse
import re
import shutil
import time
from backend.app.config import settings

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--older-than-days", type=int, default=7)
args = parser.parse_args()
if args.older_than_days < 1:
    parser.error("Retention must be at least one day")
root = (settings.data / "workspaces").resolve()
if root.is_dir():
    for path in root.iterdir():
        resolved = path.resolve()
        if (
            path.is_symlink()
            or not resolved.is_relative_to(root)
            or not re.fullmatch("[a-f0-9]{32}", path.name)
        ):
            continue
        if path.is_dir() and path.stat().st_mtime < time.time() - args.older_than_days * 86400:
            shutil.rmtree(resolved)
            print(f"Removed expired workspace {path.name}")
