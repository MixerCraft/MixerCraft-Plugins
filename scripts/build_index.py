#!/usr/bin/env python3
"""Builds the plugin store site: index.json (what MixerCraft reads), index.html (the search gallery) and
a copy of every package.

    python scripts/build_index.py --out site

Runs the same checks as validate.py first and refuses to build if any package has an error.
"""
import argparse
import datetime
import hashlib
import html
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402

INDEX_FORMAT, INDEX_VERSION = "mixercraft-plugin-index", 1


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_site(out_dir):
    results, errors, _ = validate.check_all()
    if errors:
        for p, errs, _, _ in results:
            for m in errs:
                print(f"ERROR: {p.name}: {m}")
        sys.exit("not building: fix the errors above")
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    (out / "plugins").mkdir(parents=True)
    entries = []
    for path, _, _, entry in results:
        shutil.copy2(path, out / "plugins" / path.name)
        entry["sha256"] = sha256(path)
        entries.append(entry)
    entries.sort(key=lambda e: (e["name"].lower(), e["id"]))
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", datetime.datetime.now(datetime.timezone.utc).timestamp()))
    stamp = datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index = {"format": INDEX_FORMAT, "version": INDEX_VERSION, "generated": stamp, "count": len(entries), "plugins": entries}
    (out / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # The page carries its own copy of the data, so it also works when opened straight from disk.
    data = json.dumps(index, ensure_ascii=False).replace("</", "<\\/")
    page = (Path(__file__).resolve().parent / "gallery.html").read_text(encoding="utf-8")
    (out / "index.html").write_text(page.replace("__DATA__", data).replace("__TITLE__", html.escape("MixerCraft Plugins")), encoding="utf-8")
    (out / ".nojekyll").write_text("")
    print(f"site: {len(entries)} plugin(s) -> {out}/")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="build the site into this folder")
    build_site(ap.parse_args().out)


if __name__ == "__main__":
    main()
