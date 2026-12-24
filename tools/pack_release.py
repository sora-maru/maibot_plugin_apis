from __future__ import annotations
import argparse, hashlib, json, subprocess, zipfile
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--out-dir', default='dist'); args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    subprocess.run(['python', str(root / 'tools/build_webui.py')], check=True)
    version = json.loads((root / '_manifest.json').read_text(encoding='utf-8'))['version']
    files = [p for p in root.rglob('*') if p.is_file() and '.git' not in p.parts and p.name != 'CONTENTS.sha256']
    content = '\n'.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.relative_to(root).as_posix() for p in sorted(files)) + '\n'
    (root / 'CONTENTS.sha256').write_text(content, encoding='utf-8', newline='\n')
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True); archive = out / ('maibot_plugin_apis-' + version + '.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for path in files + [root / 'CONTENTS.sha256']: bundle.write(path, path.relative_to(root).as_posix())
    with zipfile.ZipFile(archive) as bundle:
        for item in bundle.infolist(): assert item.CRC == zipfile.crc32(bundle.read(item))
    (out / (archive.name + '.sha256')).write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + '  ' + archive.name + '\n', encoding='utf-8')

if __name__ == '__main__': main()
