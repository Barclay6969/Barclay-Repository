import ast
import hashlib
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

addon_id = 'plugin.video.xship'
previous = '2026.11.12.174'
version = '2026.11.28.175'
note = 'MeineCloud verwendet die neue Domain devideosrc.co. Die bisherige Adresse wird automatisch umgestellt.'
folder = Path('zips') / addon_id
base = folder / f'{addon_id}-{previous}.zip'
assert hashlib.sha256(base.read_bytes()).hexdigest() == '29acdcc14b2ac4dced103f80ae72ff89987aef6a8fd3fd634087b283600d938b'
with zipfile.ZipFile(base) as archive:
    entries = {name: archive.read(name) for name in archive.namelist()}

def replace(path, old, new, count=1):
    key = f'{addon_id}/{path}'
    data = entries[key]
    assert data.count(old.encode()) == count, path
    entries[key] = data.replace(old.encode(), new.encode())

for path, count in [('resources/settings.xml', 1), ('scrapers/scrapers_source/de/meinecloud.py', 1),
                    ('scrapers/modules/meinecloud_shared.py', 5)]:
    replace(path, 'meinecloud.click', 'devideosrc.co', count)
replace('resources/lib/domain_manager.py', '_KNOWN_MIGRATIONS = {',
        "_KNOWN_MIGRATIONS = {\n    'meinecloud': {\n        'meinecloud.click': 'devideosrc.co',\n    },")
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
        info = zipfile.ZipInfo(name, (2026, 11, 28, 12, 0, 0))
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
