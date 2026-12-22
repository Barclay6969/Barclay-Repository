#!/usr/bin/env python3
"""Build a metadata-only xShip release when the approved module ZIP is present."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
from copy import copy
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
ZIPS = ROOT / "zips"
XSHIP = "plugin.video.xship"
MODULE = "script.module.autocompletion"
BASE = "2026.12.11.182"
VERSION = "2026.12.22.183"
MODULE_VERSION = "2.1.5"
MODULE_SHA256 = "5f75b4b565c018add510059b569f9bfc57652e50d384fbd0356fafda4ee62e85"
BASE_BLOB = "9c1419e15444a343d5819a457e302b5b665384f1"
NOTE = VERSION + "\n- AutoCompletion 2.1.5: TMDb wird bei der ersten Suchanfrage einmalig als Standard gesetzt.\n- Google bleibt als Alternative verfuegbar.\n- Keine Aenderungen an der xShip-Such- oder Wiedergabelogik.\n\n"

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def clean_entry(text):
    return re.sub(r"^\s*<\?xml[^?]*\?>\s*", "", text.lstrip("\ufeff")).strip()

def replace_entry(index, addon_id, manifest, allow_missing=False):
    pattern = r'<addon\b[^>]*\bid="' + re.escape(addon_id) + r'"[^>]*>.*?</addon>'
    out, count = re.subn(pattern, lambda _: clean_entry(manifest), index, flags=re.S)
    if count == 0 and allow_missing:
        require("</addons>" in index, "Malformed catalogue")
        return index.replace("</addons>", clean_entry(manifest) + "\n</addons>", 1)
    require(count == 1, "Unexpected number of entries for " + addon_id)
    return out

def verify_manifest(text, addon_id, version):
    root = ET.fromstring(text)
    require(root.tag == "addon" and root.get("id") == addon_id and root.get("version") == version,
            "Unexpected manifest: " + addon_id)
    return root

def main():
    module_dir = ZIPS / MODULE
    module_zip = module_dir / (MODULE + "-" + MODULE_VERSION + ".zip")
    require(module_zip.is_file(), "Approved AutoCompletion package missing; nothing published.")
    require(hashlib.sha256(module_zip.read_bytes()).hexdigest() == MODULE_SHA256,
            "AutoCompletion ZIP differs from approved package.")
    with ZipFile(module_zip) as module:
        require(module.testzip() is None, "Damaged AutoCompletion ZIP")
        module_xml = module.read(MODULE + "/addon.xml").decode("utf-8")
        verify_manifest(module_xml, MODULE, MODULE_VERSION)
        module_icon = module.read(MODULE + "/icon.png")
        module_changelog = module.read(MODULE + "/changelog.txt")
    index_path = ZIPS / "addons.xml"
    checksum_path = ZIPS / "addons.xml.md5"
    index_bytes = index_path.read_bytes()
    require(hashlib.md5(index_bytes).hexdigest() == checksum_path.read_text().strip(),
            "Existing catalogue checksum mismatch")
    index = index_bytes.decode("utf-8")
    before = ET.fromstring(index)
    current = before.find("addon[@id='" + XSHIP + "']")
    require(current is not None, "Current xShip entry missing")
    base_zip = ZIPS / XSHIP / (XSHIP + "-" + BASE + ".zip")
    target_zip = ZIPS / XSHIP / (XSHIP + "-" + VERSION + ".zip")
    if current.get("version") == VERSION:
        require(target_zip.is_file(), "Existing release ZIP missing")
        with ZipFile(target_zip) as target:
            require(target.testzip() is None, "Existing release ZIP damaged")
            root = verify_manifest(target.read(XSHIP + "/addon.xml").decode("utf-8"), XSHIP, VERSION)
            dep = root.find("requires/import[@addon='" + MODULE + "']")
            require(dep is not None and dep.get("version") == MODULE_VERSION, "Existing dependency mismatch")
        entry = before.find("addon[@id='" + MODULE + "']")
        require(entry is not None and entry.get("version") == MODULE_VERSION, "Module index mismatch")
        print("Already published and verified.")
        return
    require(current.get("version") == BASE, "xShip changed since preparation; refusing to overwrite newer release.")
    require(not target_zip.exists(), "Target ZIP exists; inspect manually.")
    old_module = before.find("addon[@id='" + MODULE + "']")
    require(old_module is None or old_module.get("version") == MODULE_VERSION,
            "A different module version is already indexed")
    raw = base_zip.read_bytes()
    require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == BASE_BLOB,
            "Base xShip ZIP differs from verified repository blob")
    manifest_name = XSHIP + "/addon.xml"
    changelog_name = XSHIP + "/changelog.txt"
    tmp = target_zip.with_suffix(".tmp")
    try:
        with ZipFile(base_zip) as source:
            require(source.testzip() is None, "Base xShip ZIP damaged")
            old = source.read(manifest_name).decode("utf-8-sig")
            root = verify_manifest(old, XSHIP, BASE)
            require(root.find("requires/import[@addon='" + MODULE + "']") is None,
                    "AutoCompletion dependency already present")
            manifest, n = re.subn(r'(<addon\b[^>]*\bversion=")' + re.escape(BASE) + r'(")',
                                   lambda m: m.group(1) + VERSION + m.group(2), old, count=1)
            require(n == 1 and manifest.count("</requires>") == 1, "Unexpected manifest layout")
            manifest = manifest.replace("</requires>", '  <import addon="' + MODULE + '" version="' + MODULE_VERSION + '" />\n  </requires>', 1)
            require(manifest.count("<news>") == 1, "Unexpected news layout")
            manifest = manifest.replace("<news>", "<news>" + NOTE, 1)
            root = verify_manifest(manifest, XSHIP, VERSION)
            dep = root.find("requires/import[@addon='" + MODULE + "']")
            require(dep is not None and dep.get("version") == MODULE_VERSION and dep.get("optional") != "true",
                    "Required dependency missing")
            changelog = NOTE.encode("utf-8") + source.read(changelog_name)
            require(len(source.namelist()) == len(set(source.namelist())), "Duplicate ZIP paths")
            with ZipFile(tmp, "w", ZIP_DEFLATED) as dest:
                for item in source.infolist():
                    data = manifest.encode("utf-8") if item.filename == manifest_name else changelog if item.filename == changelog_name else source.read(item.filename)
                    dest.writestr(copy(item), data)
            with ZipFile(tmp) as dest:
                require(dest.testzip() is None and dest.namelist() == source.namelist(), "Output ZIP integrity failure")
                changed = [name for name in source.namelist() if source.read(name) != dest.read(name)]
                require(set(changed) == {manifest_name, changelog_name}, "Unexpected changes in xShip ZIP")
        updated = replace_entry(index, XSHIP, manifest)
        updated = replace_entry(updated, MODULE, module_xml, allow_missing=True)
        after = ET.fromstring(updated)
        before_other = {a.get("id"): ET.tostring(a) for a in before if a.get("id") not in {XSHIP, MODULE}}
        after_other = {a.get("id"): ET.tostring(a) for a in after if a.get("id") not in {XSHIP, MODULE}}
        require(before_other == after_other, "Unrelated repository entries changed")
        require(after.find("addon[@id='" + XSHIP + "']").get("version") == VERSION, "Index xShip mismatch")
        require(after.find("addon[@id='" + MODULE + "']").get("version") == MODULE_VERSION, "Index module mismatch")
        tmp.replace(target_zip)
        (ZIPS / XSHIP / "changelog.txt").write_bytes(changelog)
        (module_dir / "icon.png").write_bytes(module_icon)
        (module_dir / "changelog.txt").write_bytes(module_changelog)
        index_path.write_bytes(updated.encode("utf-8"))
        checksum_path.write_text(hashlib.md5(index_path.read_bytes()).hexdigest(), encoding="ascii")
        print("Verified release:", VERSION, "AutoCompletion:", MODULE_VERSION)
    finally:
        if tmp.exists():
            tmp.unlink()

if __name__ == "__main__":
    main()
