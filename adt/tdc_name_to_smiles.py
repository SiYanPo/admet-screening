# -*- coding: utf-8 -*-
"""P2 多端点：TDC 化合物名 → SMILES（PubChem PUG REST 批量），
再做真实标签方差 + 距离控制审计。

端点选择：从 tdc_adme_measurements.csv 取有足够样本的二分类/连续端点。
名称→SMILES 用 PubChem POST /compound/name/.../property/ConnectivitySMILES/JSON，
每批 50 个，失败的重试一次。
"""
from __future__ import annotations

import csv
import io
import json
import os
import time
import urllib.parse
import urllib.request

BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
CACHE = "out_audit/p2_multiendpoint/smiles_cache.json"


def _load_cache():
    if os.path.exists(CACHE):
        return json.load(io.open(CACHE, encoding="utf-8"))
    return {}


def _save_cache(c):
    os.makedirs(os.path.dirname(CACHE) or ".", exist_ok=True)
    json.dump(c, io.open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)


def name_to_smiles(names, cache=None):
    """批量：POST 多个 name，返回 {name: smiles}。"""
    cache = cache if cache is not None else _load_cache()
    todo = [n for n in names if n and n not in cache]
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        payload = "\n".join(batch).encode("utf-8")
        url = BASE + "/compound/name/property/ConnectivitySMILES/JSON"
        req = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "text/plain"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8"))
            for item in d.get("PropertyTable", {}).get("Properties", []):
                nm = item.get("Name") or item.get("title")
                sm = item.get("ConnectivitySMILES") or item.get("SMILES")
                if nm and sm:
                    cache[nm] = sm
        except Exception:
            # 整批失败：逐个查询，保证部分成功
            for n in batch:
                if n in cache:
                    continue
                try:
                    u = BASE + "/compound/name/" + urllib.parse.quote(n, safe="") + \
                        "/property/ConnectivitySMILES/JSON"
                    with urllib.request.urlopen(u, timeout=20) as r:
                        d = json.loads(r.read().decode("utf-8"))
                    ps = d.get("PropertyTable", {}).get("Properties", [])
                    if ps:
                        sm = ps[0].get("ConnectivitySMILES") or ps[0].get("SMILES")
                        if sm:
                            cache[n] = sm
                except Exception:
                    cache[n] = None
        _save_cache(cache)
        print("  batch %d/%d cached=%d" % (i // 50 + 1, len(todo) // 50 + 1,
                                            sum(1 for x in cache.values() if x)),
              flush=True)
    return cache


def collect_endpoints(path, endpoints, max_per_endpoint=120):
    rows = list(csv.DictReader(io.open(path, encoding="utf-8-sig")))
    out = {}
    for ep in endpoints:
        er = [r for r in rows if r["endpoint"] == ep]
        # 二分类端点取 y；连续端点按中位数二值化
        vals = []
        for r in er:
            try:
                vals.append(float(r["value"]))
            except Exception:
                pass
        med = sorted(vals)[len(vals) // 2] if vals else 0.0
        rec = []
        for r in er:
            try:
                v = float(r["value"])
            except Exception:
                continue
            rec.append(dict(compound_id=r["compound_id"], value=v,
                            label=1.0 if v >= med else 0.0))
        out[ep] = dict(records=rec[:max_per_endpoint], median=med, n_all=len(er))
    return out


if __name__ == "__main__":
    path = "instances/v350/tdc/tdc_adme_measurements.csv"
    # 取样本量最大的 3 个二分类/可二值化端点
    eps = ["tdc_pgp_substrate", "tdc_caco2_permeability", "tdc_bioavailability"]
    data = collect_endpoints(path, eps)
    all_names = []
    for ep, d in data.items():
        all_names.extend(r["compound_id"] for r in d["records"])
    all_names = list(dict.fromkeys(all_names))
    print("unique names", len(all_names), flush=True)
    cache = name_to_smiles(all_names)
    for ep, d in data.items():
        ok = [r for r in d["records"] if cache.get(r["compound_id"])]
        print(ep, "with_smiles", len(ok), "/", len(d["records"]), flush=True)
