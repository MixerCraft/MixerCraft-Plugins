#!/usr/bin/env python3
"""Checks every plugin package in plugins/. No dependencies, Python 3.8+.

    python scripts/validate.py [package-or-folder ...]

Exit code 1 if anything is wrong. In GitHub Actions, problems are shown as annotations on the files.

A package is a `.mc` (a zip, with plugin.json at its top level) or a `.midiMixerPlugin` (an `npm pack` tarball).

Errors (must fix): not a zip/tarball, an unsafe path inside (.., absolute, links), too large or too many
files, no or invalid plugin.json, a Node plugin whose `main` file is missing, a duplicate plugin id, a file name
the store cannot use, a `minVersion` that is not x.y.z.
Warnings (should fix): no PAGE.md information page, no icon, no store description or tags, an id that is not in
reverse-domain form.

Plugins run code on people's computers. These checks only prove a package is well formed; a maintainer
still reads the code before merging.
"""
import json
import os
import re
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(os.environ.get("PLUGINS_ROOT") or Path(__file__).resolve().parent.parent)
PLUGINS = ROOT / "plugins"

MAX_PACKAGE = 100 * 1024 * 1024        # the file as uploaded
MAX_UNPACKED = 600 * 1024 * 1024
MAX_FILES = 40_000
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.\-+]+)?$")
SETTING_TYPES = {"text", "password", "integer", "slider", "toggle", "select", "status", "button", "hidden", "filepath", "folderpath"}


def is_package(p):
    return p.suffix.lower() in (".mc", ".midimixerplugin")


def safe_name(n):
    return bool(n) and len(n) <= 100 and not n.startswith(".") and all(c.isalnum() or c in " ._-" for c in n)


def safe_member(name):
    n = name.replace("\\", "/")
    parts = [x for x in n.split("/") if x not in ("", ".")]
    return not (n.startswith("/") or ":" in n.split("/")[0] or ".." in parts or any(ord(c) < 32 for c in n))


def read_members(path):
    """-> (names, read_fn, errors). Names are file paths only (no folders)."""
    errors = []
    with open(path, "rb") as f:
        magic = f.read(4)
    if magic == b"PK\x03\x04":
        z = zipfile.ZipFile(path)
        infos = [i for i in z.infolist() if not i.is_dir()]
        total = 0
        for i in infos:
            if not safe_member(i.filename):
                errors.append(f"unsafe path inside the package: {i.filename!r}")
            if (i.external_attr >> 16) & 0o170000 == 0o120000:
                errors.append(f"a link inside the package: {i.filename!r}")
            total += i.file_size
        if len(infos) > MAX_FILES:
            errors.append(f"{len(infos)} files; the limit is {MAX_FILES}")
        if total > MAX_UNPACKED:
            errors.append(f"unpacks to {total // 2**20} MB; the limit is {MAX_UNPACKED // 2**20} MB")
        return [i.filename for i in infos], (lambda n: z.read(n)), errors
    if magic[:2] == b"\x1f\x8b":
        t = tarfile.open(path, "r:gz")
        members = [m for m in t.getmembers() if not m.isdir()]
        total = 0
        for m in members:
            if not safe_member(m.name):
                errors.append(f"unsafe path inside the package: {m.name!r}")
            if not m.isreg():
                errors.append(f"a link or special file inside the package: {m.name!r}")
            total += m.size
        if len(members) > MAX_FILES:
            errors.append(f"{len(members)} files; the limit is {MAX_FILES}")
        if total > MAX_UNPACKED:
            errors.append(f"unpacks to {total // 2**20} MB; the limit is {MAX_UNPACKED // 2**20} MB")
        return [m.name for m in members], (lambda n: t.extractfile(n).read()), errors
    raise ValueError("it is neither a .mc (zip) nor a .midiMixerPlugin (tarball), or it is damaged")


def find_root(names):
    """The folder prefix holding plugin.json: top level, `package/`, or one wrapping folder."""
    names = [n.replace("\\", "/") for n in names]
    if "plugin.json" in names:
        return ""
    for n in sorted(names):
        parts = n.split("/")
        if len(parts) == 2 and parts[1] == "plugin.json":
            return parts[0] + "/"
    return None


def check_manifest(m, errors, warnings):
    for key in ("id", "name", "version", "author", "main"):
        if not isinstance(m.get(key), str) or not m[key].strip():
            errors.append(f"plugin.json: `{key}` is required and must be text")
    if errors:
        return
    if not SEMVER.match(m["version"]):
        errors.append(f"plugin.json: version `{m['version']}` is not x.y.z")
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._\-]*$", m["id"]):
        errors.append(f"plugin.json: id `{m['id']}` may only use letters, digits, . _ -")
    elif "." not in m["id"]:
        warnings.append(f"id `{m['id']}` should be in reverse-domain form, like com.example.thing")
    if m.get("type", "node") not in ("node", "local"):
        errors.append(f"plugin.json: type `{m.get('type')}` must be `node` or `local`")
    for k, s in (m.get("settings") or {}).items():
        if not isinstance(s, dict) or s.get("type") not in SETTING_TYPES:
            errors.append(f"plugin.json: setting `{k}` has an unknown type")
    mc = m.get("mixercraft")
    if mc is not None and not isinstance(mc, dict):
        errors.append("plugin.json: `mixercraft` must be an object")
        return
    mc = mc or {}
    if "minVersion" in mc and not (isinstance(mc["minVersion"], str) and SEMVER.match(mc["minVersion"])):
        errors.append("plugin.json: `mixercraft.minVersion` must be x.y.z")
    if not str(mc.get("description", "")).strip():
        warnings.append("no `mixercraft.description`; the store shows it under the plugin's name")
    if not mc.get("tags"):
        warnings.append("no `mixercraft.tags`; they make the plugin findable in the store search")
    if "tags" in mc and not (isinstance(mc["tags"], list) and all(isinstance(t, str) for t in mc["tags"])):
        errors.append("plugin.json: `mixercraft.tags` must be a list of text")
    if mc.get("homepage") and not str(mc["homepage"]).startswith(("http://", "https://")):
        errors.append("plugin.json: `mixercraft.homepage` must be an http(s) link")


def uses_screens(names, read, root):
    for n in names:
        n = n.replace("\\", "/")
        if not n.startswith(root) or "node_modules/" in n or not n.endswith((".js", ".cjs", ".mjs")):
            continue
        try:
            text = read(n)[:2_000_000].decode("utf-8", "replace")
        except Exception:
            continue
        if "mixercraft-plugin" in text or "MixerCraft.screen" in text:
            return True
    return False


def check_package(path):
    """-> (errors, warnings, entry-or-None). Entry is what the store index lists."""
    errors, warnings = [], []
    name = path.name
    if not safe_name(name):
        return ["the file name may only use letters, digits, spaces and . _ -"], [], None
    size = path.stat().st_size
    if size > MAX_PACKAGE:
        return [f"is {size // 2**20} MB; the limit is {MAX_PACKAGE // 2**20} MB"], [], None
    try:
        names, read, errs = read_members(path)
    except Exception as e:
        return [f"cannot be opened: {e}"], [], None
    errors += errs
    root = find_root(names)
    if root is None:
        return errors + ["no plugin.json at the top of the package"], warnings, None
    try:
        manifest = json.loads(read(root + "plugin.json").decode("utf-8-sig"))
        assert isinstance(manifest, dict)
    except Exception as e:
        return errors + [f"plugin.json is not valid JSON: {e}"], warnings, None
    n0 = len(errors)
    check_manifest(manifest, errors, warnings)
    if len(errors) > n0:
        return errors, warnings, None
    files = {n.replace("\\", "/") for n in names}
    if manifest.get("type", "node") == "node" and root + manifest["main"].lstrip("./") not in files:
        errors.append(f"`main` is `{manifest['main']}` but that file is not in the package")
    if root + "PAGE.md" not in files:
        warnings.append("no PAGE.md; it is the plugin's information page in MixerCraft")
    icon = manifest.get("icon")
    if not icon or root + icon.lstrip("./") not in files:
        warnings.append("no icon (set `icon` in plugin.json to a file in the package)")
    mc = manifest.get("mixercraft") or {}
    entry = {
        "id": manifest["id"],
        "name": manifest["name"],
        "author": manifest["author"],
        "description": str(mc.get("description", "")),
        "version": manifest["version"],
        "tags": mc.get("tags", []),
        "homepage": mc.get("homepage"),
        "file": "plugins/" + name,
        "size": size,
        "minVersion": mc.get("minVersion"),
        "screens": uses_screens(names, read, root),
        "format": "mc" if name.lower().endswith(".mc") else "midiMixerPlugin",
    }
    return errors, warnings, entry


def collect(args):
    out = []
    for a in args or [str(PLUGINS)]:
        p = Path(a)
        out += sorted(x for x in p.iterdir() if x.is_file() and is_package(x)) if p.is_dir() else [p]
    return out


def check_all(args=None):
    """-> (results, errors_total, warnings_total); results = [(path, errors, warnings, entry)]."""
    results, seen, e_total, w_total = [], {}, 0, 0
    for p in collect(args):
        errs, warns, entry = check_package(p)
        if entry:
            if entry["id"] in seen:
                errs.append(f"id `{entry['id']}` is already used by {seen[entry['id']]}")
            else:
                seen[entry["id"]] = p.name
        results.append((p, errs, warns, entry))
        e_total += len(errs)
        w_total += len(warns)
    return results, e_total, w_total


def main(argv):
    results, e, w = check_all(argv)
    gha = os.environ.get("GITHUB_ACTIONS") == "true"
    for p, errs, warns, _ in results:
        rel = os.path.relpath(p, ROOT) if str(p).startswith(str(ROOT)) else str(p)
        for m in warns:
            print(f"::warning file={rel}::{m}" if gha else f"warning: {p.name}: {m}")
        for m in errs:
            print(f"::error file={rel}::{m}" if gha else f"ERROR: {p.name}: {m}")
    print(f"{len(results)} package(s) checked: {e} error(s), {w} warning(s)")
    return 1 if e else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
