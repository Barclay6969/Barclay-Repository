import hashlib
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

addon = 'plugin.video.xship'
folder = Path('zips') / addon
base = folder / f'{addon}-2026.12.01.176.zip'
version = '2026.12.02.178'
assert hashlib.sha256(base.read_bytes()).hexdigest() == 'ec5291f491e534b6acbd48e1a7eafc55d41f3e7558c4e2dc64b6ae615255e867'
patch = Path(__file__).with_name('xship-178.patch').resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    with ZipFile(base) as archive:
        archive.extractall(root)
    subprocess.run(['patch', '-p1', '--batch', '--fuzz=0', '-i', str(patch)], cwd=root, check=True)
    manifest = (root / addon / 'addon.xml').read_text()
    assert ET.fromstring(manifest).get('version') == version
    changelog = (root / addon / 'changelog.txt').read_bytes()
    assert changelog.startswith(version.encode())
    out = folder / f'{addon}-{version}.zip'
    with ZipFile(out, 'w', ZIP_DEFLATED) as archive:
        for file in sorted((root / addon).rglob('*')):
            if file.is_file():
                archive.write(file, file.relative_to(root))
    with ZipFile(out) as archive:
        assert archive.testzip() is None
    (folder / 'changelog.txt').write_bytes(changelog)
index = Path('zips/addons.xml')
before = index.read_text()
assert ET.fromstring(before).find("addon[@id='plugin.video.xship']").get('version') == '2026.12.01.176'
entry = re.sub(r'^<\?xml[^>]*>\s*', '', manifest).strip()
after, count = re.subn(r'<addon\b[^>]*\bid="plugin\.video\.xship"[^>]*>.*?</addon>', lambda m: entry, before, flags=re.S)
assert count == 1
assert ET.fromstring(after).find("addon[@id='plugin.video.xship']").get('version') == version
index.write_text(after)
Path('zips/addons.xml.md5').write_text(hashlib.md5(index.read_bytes()).hexdigest())
