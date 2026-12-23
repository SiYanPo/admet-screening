# -*- coding: utf-8 -*-
"""Create every tracked file through the Contents API.

The Git Data API's tree endpoint answers 404 on this network path even though the
same call succeeds from a shell, and blob creation alone is not enough to form a
commit. The Contents API is verified working here (README and CITATION.cff both
returned 201), so the deposit is assembled file by file.

Trade-off: one commit per file. For an archival deposit that is acceptable; the
history is not the artefact, the tree is.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWNER, REPO = "SiYanPo", "admet-screening"
API_IP = "140.82.116.6"
BRANCH = "main"
DONE = {"README.md", "CITATION.cff"}
SKIP_PREFIX = (".github/workflows/",)  # needs the workflow scope
TOKEN = None


def api(method, path, payload=None, timeout=180, retries=4):
    cmd = ["curl", "-sS", "--noproxy", "*",
           "--resolve", "api.github.com:443:%s" % API_IP,
           "-X", method,
           "-H", "Authorization: Bearer %s" % TOKEN,
           "-H", "Accept: application/vnd.github+json",
           "-H", "Content-Type: application/json",
           "--max-time", str(timeout), "-w", "\n%{http_code}"]
    tmp = None
    if payload is not None:
        fd, tmp = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        cmd += ["--data", "@" + tmp]
    cmd.append("https://api.github.com" + path)
    last = ("ERR", "none")
    try:
        for i in range(retries):
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 40)
            tail = (p.stdout or "").rsplit("\n", 1)
            if len(tail) == 2 and tail[1].strip().isdigit():
                code = int(tail[1].strip())
                if code < 500:
                    return code, tail[0][:200]
                last = (code, tail[0][:150])
            else:
                last = ("ERR", ((p.stderr or "") + (p.stdout or ""))[:150])
            time.sleep(1.2 * (i + 1))
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return last


def main():
    global TOKEN
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    TOKEN = a.token

    p = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True)
    files = [f.decode("utf-8") for f in p.stdout.split(b"\0") if f][: a.limit or None]
    todo = [f for f in files if f not in DONE
            and not f.startswith(SKIP_PREFIX)]
    print("uploading %d files (%d already done)" % (len(todo), len(DONE)), flush=True)

    t0 = time.time()
    failed = []
    for i, rel in enumerate(todo, 1):
        fp = os.path.join(ROOT, rel.replace("/", os.sep))
        try:
            with open(fp, "rb") as fh:
                raw = fh.read()
        except OSError as exc:
            failed.append((rel, "read %s" % exc)); continue
        body = {"message": "Add %s" % rel,
                "content": base64.b64encode(raw).decode(),
                "branch": BRANCH}
        code, txt = api("PUT", "/repos/%s/%s/contents/%s" % (OWNER, REPO, rel),
                        body, timeout=300)
        ok = code in (200, 201)
        if not ok:
            failed.append((rel, "%s %s" % (code, txt[:100])))
        if i % 20 == 0 or i == len(todo):
            print("  %d/%d  %.0fs  failed=%d" % (i, len(todo), time.time() - t0, len(failed)),
                  flush=True)

    if failed:
        print("\nfailed %d:" % len(failed))
        for rel, why in failed[:10]:
            print("   ", rel, "->", why)
    code, txt = api("GET", "/repos/%s/%s" % (OWNER, REPO))
    try:
        size = json.loads(txt + " ") if False else None
    except Exception:
        pass
    print("\nDONE in %.0fs: https://github.com/%s/%s" % (time.time() - t0, OWNER, REPO))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
