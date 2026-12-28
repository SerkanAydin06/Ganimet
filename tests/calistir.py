"""Bütün testleri ayrı süreçlerde aynı anda çalıştırır. İnternete çıkmaz, kullanıcı verisine dokunmaz."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    env = {**os.environ, "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "NO_PROXY": "127.0.0.1,localhost"}
    runs = {}
    for f in sorted(HERE.glob("*.py")):
        if f.name != Path(__file__).name:
            folder = Path(tmp) / f.stem
            folder.mkdir()
            runs[f.stem] = subprocess.Popen([sys.executable, "-X", "utf8", str(f), str(HERE.parent), str(folder)], env=env,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
    failed = []
    for name, p in runs.items():
        try:
            out = p.communicate(timeout=90)[0]
        except subprocess.TimeoutExpired:
            p.kill()
            out = p.communicate()[0] + "\nzaman aşımı"
        ok = p.returncode == 0
        print("GEÇTİ" if ok else "KALDI", name, flush=True)
        if not ok:
            failed.append(name)
            print(out)
sys.exit(1 if failed else 0)
