#!/usr/bin/env python3
"""Builds the plugin store site: index.json (what MixerCraft reads), index.html (the search gallery) and
a copy of every package.
Each plugin's icon goes into index.json as a small PNG, so MixerCraft can show it in its store without
downloading the package. That needs cairosvg (pip install cairosvg); without it the store is built without icons.

    python scripts/build_index.py --out site

Runs the same checks as validate.py first and refuses to build if any package has an error.
"""
import argparse
import base64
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


ICON_SIZE = 96               # pixels square: sharp on MixerCraft's 44 point tile, even on a high-DPI screen
MAX_ICON_SOURCE = 512 * 1024
MAX_ICON_PNG = 40 * 1024      # keeps index.json small


def store_icon(path):
    """The package's icon as base64 PNG, or None (with a warning) if it has none that can be used."""
    def skip(why):
        print(f"warning: {path.name}: icon not shown in the store: {why}")

    try:
        names, read, _ = validate.read_members(path)
        root = validate.find_root(names)
        icon = json.loads(read(root + "plugin.json").decode("utf-8-sig")).get("icon")
        if not icon:
            return None
        member = root + icon.lstrip("./")
        if member not in {n.replace("\\", "/") for n in names}:
            return None
        data = read(member)
    except Exception as e:
        return skip(f"cannot be read ({e})")
    if len(data) > MAX_ICON_SOURCE:
        return skip("the file is over 512 KB")
    kind = member.rsplit(".", 1)[-1].lower()
    if kind not in ("svg", "png"):
        return skip("it is not a .svg or .png file")
    try:
        import cairosvg
    except ImportError:
        return skip("cairosvg is not installed")
    try:
        if kind == "png":
            # Drawn inside an SVG, which scales it to fit whatever its size or shape.
            inner = "data:image/png;base64," + base64.b64encode(data).decode()
            data = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                    f'width="{ICON_SIZE}" height="{ICON_SIZE}">'
                    f'<image width="{ICON_SIZE}" height="{ICON_SIZE}" xlink:href="{inner}"/></svg>').encode()
        # cairosvg's safe mode (the default) reads no other files and follows no links.
        png = cairosvg.svg2png(bytestring=data, output_width=ICON_SIZE, output_height=ICON_SIZE)
    except Exception as e:
        return skip(f"it could not be drawn ({e})")
    if len(png) > MAX_ICON_PNG:
        return skip("it is too detailed to fit the store")
    return base64.b64encode(png).decode()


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
        icon = store_icon(path)
        if icon:
            entry["icon"] = icon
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
