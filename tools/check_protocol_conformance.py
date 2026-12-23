# -*- coding: utf-8 -*-
"""A3：协议偏差自动比对。

读 `protocol_manifest.json`（预声明步骤）与实际执行记录，输出偏差表。
偏差本身不是问题——未被机器检出的偏差才是。

用法：
    python tools/check_protocol_conformance.py protocol_manifest.json actual.json
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys


def check(manifest, actual):
    """manifest: {steps:[{id, description, expected}]}
       actual:   {steps:[{id, status, note}]}
    """
    exp = {s["id"]: s for s in manifest.get("steps", [])}
    obs = {s["id"]: s for s in actual.get("steps", [])}
    rows = []
    for sid, s in sorted(exp.items()):
        if sid not in obs:
            rows.append(dict(step=sid, declared=s["description"][:60],
                             status="skipped", note="预声明但无执行记录"))
            continue
        o = obs[sid]
        st = o.get("status", "unknown")
        rows.append(dict(step=sid, declared=s["description"][:60],
                         status=st, note=(o.get("note") or "")[:100]))
    for sid, o in sorted(obs.items()):
        if sid not in exp:
            rows.append(dict(step=sid, declared="(未预声明)", status="undeclared_execution",
                             note=(o.get("note") or "")[:100]))
    n_dev = sum(1 for r in rows if r["status"] != "executed")
    return rows, dict(n_declared=len(exp), n_executed=len(obs), n_deviation=n_dev,
                      ok=(n_dev == 0))


def write_csv(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["step", "declared", "status", "note"])
        w.writeheader()
        for r in rows:
            w.writerow(r)


if __name__ == "__main__":
    m = json.load(io.open(sys.argv[1], encoding="utf-8"))
    a = json.load(io.open(sys.argv[2], encoding="utf-8"))
    rows, summary = check(m, a)
    write_csv(sys.argv[3], rows)
    print("protocol conformance:", summary)
    for r in rows:
        if r["status"] != "executed":
            print("  %s: %s — %s" % (r["step"], r["status"], r["note"][:60]))
