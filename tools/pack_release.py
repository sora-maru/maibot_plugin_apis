from __future__ import annotations
import argparse, hashlib, json, subprocess, sys, zipfile
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="dist")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, str(root / "tools/build_webui.py")], check=True)
    version = json.loads((root / "_manifest.json").read_text(encoding="utf-8"))["version"]
    out = Path(args.out_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    excluded = {".git", "__pycache__", ".pytest_cache"}
    files = [p for p in root.rglob("*") if p.is_file() and not excluded.intersection(p.parts) and p.name not in {".gitattributes", "CONTENTS.sha256"} and p.suffix != ".pyc" and not p.is_relative_to(out)]
    manifest = "\n".join(hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.relative_to(root).as_posix() for p in sorted(files)) + "\n"
    (root / "CONTENTS.sha256").write_text(manifest, encoding="utf-8", newline="\n")
    archive = out / ("maibot_plugin_apis-" + version + ".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in files + [root / "CONTENTS.sha256"]: bundle.write(path, "maibot_plugin_apis/" + path.relative_to(root).as_posix())
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        for item in bundle.infolist(): assert bundle.read(item) == (root / item.filename.removeprefix("maibot_plugin_apis/")).read_bytes()
    (out / (archive.name + ".sha256")).write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n", encoding="utf-8", newline="\n")

if __name__ == "__main__": main()
