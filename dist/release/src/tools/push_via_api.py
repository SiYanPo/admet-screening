# -*- coding: utf-8 -*-
"""Push the working tree through the Git Data API, driving curl directly.

Why curl and not requests
-------------------------
With requests the same POST to /git/trees returned 404 while curl against the
same endpoint returned 201, despite identical URL, SNI, headers and body. Rather
than keep chasing that difference this script shells out to curl, which is
known-good here (repo creation, initial commit, blobs and tree creation were all
verified with it).

Address pinning uses --resolve so TLS SNI and Host stay api.github.com; an
IP-based URL gets "no anonymous write access" because GitHub routes by Host.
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
BASE = "https://api.github.com"
BRANCH = "main"
SKIP = set()  # upload everything; the tree is built without base_tree

TOKEN = None


def curl(method, path, payload=None, timeout=180, retries=5):
    cmd = ["curl", "-sS", "--noproxy", "*",
           "--resolve", "api.github.com:443:%s" % API_IP,
           "-X", method,
           "-H", "Authorization: Bearer %s" % TOKEN,
           "-H", "Accept: application/vnd.github+json",
           "-H", "Content-Type: application/json",
           "--max-time", str(timeout), "-w", "\\n%{http_code}"]
    tmp = None
    if payload is not None:
        fd, tmp = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        cmd += ["--data", "@" + tmp]
    cmd.append(BASE + path)
    last = ("ERR", "none")
    try:
        for i in range(retries):
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 30)
            out = (p.stdout or "").rsplit("\n", 1)
            if len(out) == 2 and out[1].strip().isdigit():
                code = int(out[1].strip())
                body = out[0]
                if code < 500:
                    try:
                        return code, json.loads(body) if body.strip() else {}
                    except Exception:
                        return code, {"raw": body[:300]}
                last = (code, body[:200])
            else:
                last = ("ERR", ((p.stderr or "") + (p.stdout or ""))[:200])
            time.sleep(1.5 * (i + 1))
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return last


def tracked():
    p = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True)
    return [f.decode("utf-8") for f in p.stdout.split(b"\0") if f]


def main():
    global TOKEN
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--message", default="Add the analysis pipeline, results and deposit documents")
    a = ap.parse_args()
    TOKEN = a.token

    code, ref = curl("GET", "/repos/%s/%s/git/ref/heads/%s" % (OWNER, REPO, BRANCH))
    if code != 200:
        print("cannot read ref:", code, str(ref)[:200]); return 2
    head = ref["object"]["sha"]
    code, commit = curl("GET", "/repos/%s/%s/git/commits/%s" % (OWNER, REPO, head))
    if code != 200:
        print("cannot read commit:", code, str(commit)[:200]); return 2
    base_tree = commit["tree"]["sha"]
    print("head %s  base_tree %s" % (head[:10], base_tree[:10]))

    files = [f for f in tracked() if f not in SKIP]
    if a.limit:
        files = files[:a.limit]
    print("uploading %d blobs" % len(files))

    entries, failed = [], []
    t0 = time.time()
    for i, rel in enumerate(files, 1):
        path = os.path.join(ROOT, rel.replace("/", os.sep))
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError as exc:
            failed.append((rel, "read: %s" % exc)); continue
        code, resp = curl("POST", "/repos/%s/%s/git/blobs" % (OWNER, REPO),
                          {"content": base64.b64encode(raw).decode(), "encoding": "base64"},
                          timeout=240)
        if code in (200, 201) and isinstance(resp, dict) and resp.get("sha"):
            entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": resp["sha"]})
        else:
            failed.append((rel, "%s %s" % (code, str(resp)[:100])))
        if i % 25 == 0 or i == len(files):
            print("  %d/%d  %.0fs  failed=%d" % (i, len(files), time.time() - t0, len(failed)),
                  flush=True)

    if failed:
        print("failed %d:" % len(failed))
        for rel, why in failed[:8]:
            print("   ", rel, "->", why)
        if len(failed) > len(files) * 0.2:
            print("abort: failure rate too high"); return 3

    print("creating tree (%d entries)" % len(entries))
    code, tree = curl("POST", "/repos/%s/%s/git/trees" % (OWNER, REPO),
                      {"tree": entries}, timeout=240)
    if code not in (200, 201):
        print("tree failed:", code, str(tree)[:300]); return 4
    print("tree", tree["sha"][:10])

    code, nc = curl("POST", "/repos/%s/%s/git/commits" % (OWNER, REPO),
                    {"message": a.message, "tree": tree["sha"], "parents": [head]})
    if code not in (200, 201):
        print("commit failed:", code, str(nc)[:300]); return 5
    print("commit", nc["sha"][:10])

    code, upd = curl("PATCH", "/repos/%s/%s/git/refs/heads/%s" % (OWNER, REPO, BRANCH),
                     {"sha": nc["sha"], "force": True})
    if code != 200:
        print("ref update failed:", code, str(upd)[:300]); return 6
    print("branch ->", nc["sha"][:10])

    code, t = curl("GET", "/repos/%s/%s/git/trees/%s?recursive=1" % (OWNER, REPO, tree["sha"]))
    if code == 200:
        n = len([x for x in t.get("tree", []) if x.get("type") == "blob"])
        print("remote blobs: %d / local %d" % (n, len(files) + len(SKIP)))
    print("\nDONE: https://github.com/%s/%s" % (OWNER, REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
