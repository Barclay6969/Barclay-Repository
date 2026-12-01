import ast
import hashlib
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

addon_id = 'plugin.video.xship'
previous = '2026.11.28.175'
version = '2026.12.01.176'
note = 'VixStream: Filme und Serien starten wieder. Der Abruf der HLS-Playlist wurde korrigiert.'
folder = Path('zips') / addon_id
base = folder / f'{addon_id}-{previous}.zip'
assert hashlib.sha256(base.read_bytes()).hexdigest() == 'c3085c4ed7e28e916226da813a69fa41915421f1c76225d820ce3ef2e6cedce5'
with zipfile.ZipFile(base) as archive:
    entries = {name: archive.read(name) for name in archive.namelist()}

def replace(path, old, new):
    key = f'{addon_id}/{path}'
    data = entries[key]
    assert data.count(old.encode()) == 1, path
    entries[key] = data.replace(old.encode(), new.encode())

replace('scrapers/scrapers_source/de/vixstream.py', '        # from window.masterPlaylist.url + params and adds only h/lang. As of\n', '        # from window.masterPlaylist.url + params and appends lang. As of\n')
replace('scrapers/scrapers_source/de/vixstream.py', '        def _playlist_candidate(use_b, use_origin, label):\n', '        def _playlist_candidate(use_b, use_origin, label, use_h=True):\n')
replace('scrapers/scrapers_source/de/vixstream.py', "            query.append(('h', '1'))\n", "            if use_h:\n                query.append(('h', '1'))\n")
replace('scrapers/scrapers_source/de/vixstream.py', "            # 2026-08-20 browser player (movies + TV): default master playlist\n            # has no b=1 and browser GET carries no Origin. Yesterday's movie\n            # flow still used b=1, so preserve it as fallback.\n", '            # The current master playlist request omits h and b.\n            # Preserve the existing legacy variants as fallbacks.\n')
replace('scrapers/scrapers_source/de/vixstream.py', "                _playlist_candidate(False, False, 'Browser masterPlaylist: ohne b=1 / ohne Origin'),\n", "                _playlist_candidate(False, False, 'Masterplaylist', use_h=False),\n")
replace('service.py', previous, version)
replace('addon.xml', f'version="{previous}"', f'version="{version}"')
replace('addon.xml', '<news>' + previous, f'<news>{version}\n- {note}\n\n{previous}')
log_key = f'{addon_id}/changelog.txt'
entries[log_key] = f'{version}\n- {note}\n\n'.encode() + entries[log_key]
manifest = entries[f'{addon_id}/addon.xml'].decode()
assert ET.fromstring(manifest).get('version') == version
for name, data in entries.items():
    if name.endswith('.py'):
        ast.parse(data, filename=name)
out = folder / f'{addon_id}-{version}.zip'
with zipfile.ZipFile(out, 'w') as archive:
    for name, data in sorted(entries.items()):
        info = zipfile.ZipInfo(name, (2026, 12, 1, 12, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        archive.writestr(info, data)
with zipfile.ZipFile(out) as archive:
    assert archive.testzip() is None
(folder / 'changelog.txt').write_bytes(entries[log_key])
index = Path('zips/addons.xml')
before = index.read_text()
entry = re.sub(r'^<\?xml[^>]*>\s*', '', manifest).strip()
after, count = re.subn(r'<addon\b[^>]*\bid="plugin\.video\.xship"[^>]*>.*?</addon>', lambda m: entry, before, flags=re.S)
assert count == 1
assert ET.fromstring(after).find("addon[@id='plugin.video.xship']").get('version') == version
index.write_text(after)
Path('zips/addons.xml.md5').write_text(hashlib.md5(index.read_bytes()).hexdigest())
