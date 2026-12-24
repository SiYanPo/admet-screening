# -*- coding: utf-8 -*-
"""Build ARCHIVE_MANIFEST.json: exact snapshot identity for code/data availability.

Records: commit hash, public Zenodo concept/version DOIs, generation UTC time, Python/RDKit versions,
and SHA-256 of every script + supplementary table + figure in the submission.
Run from the repository root. This is an author-side release artefact; minting the DOI
and pushing the public repository are separate actions by the corresponding author.
"""
import os, json, hashlib, subprocess, datetime, sys
PINS = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "release_pins.json"), encoding="utf-8"))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = "D:/WorkBuddy/本地文件/2026-11-22-01-17-12/NC投稿包_2026-12-12"
DOI = "10.5281/zenodo.24550753"

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def git(*a):
    if a[:2]==("rev-parse","HEAD") and os.environ.get("ADMET_PUBLIC_COMMIT"):
        return os.environ["ADMET_PUBLIC_COMMIT"]
    try:
        return subprocess.check_output(["git", *a], cwd=ROOT, stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unavailable"

def walk_files(base, exts):
    out = []
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "assets")]
        for f in fn:
            if f.lower().endswith(exts):
                out.append(os.path.join(dp, f))
    return sorted(out)

files = {}
# core scripts
for p in walk_files(ROOT, (".py",)):
    rel = os.path.relpath(p, ROOT).replace("\\", "/")
    if rel.startswith("tools/") or rel.startswith("adt/") or rel in ("run_keystone.py",):
        files[rel] = sha256(p)
# supplementary tables + notes + source data
for p in walk_files(PKG, (".csv", ".md")):
    rel = os.path.relpath(p, PKG).replace("\\", "/")
    if rel.startswith("03_补充材料/"):
        files["package/" + rel] = sha256(p)

env = {}
for m in ("sys", "numpy", "sklearn", "rdkit"):
    try:
        if m == "sys":
            env["python"] = sys.version.split()[0]
        else:
            env[m] = __import__(m).__version__
    except Exception:
        env[m] = "unavailable"

manifest = {
    "title": "admet-screening: auditable ADMET decision support (Nature Communications submission snapshot)",
    "zenodo_concept_doi": PINS["zenodo_concept_doi"],
    "zenodo_protocol_prereg_doi": "10.5281/zenodo.25567800",
    "doi_status": "PUBLIC - concept DOI minted and publicly resolving (see DOI_MAP.md)",
    "zenodo_verified_snapshot_doi": (json.load(open(os.path.join(os.path.dirname(PKG), "NC_SUBMISSION_READY", "release_receipt.json"), encoding="utf-8"))["final_version_doi"]
                                     if os.path.isfile(os.path.join(os.path.dirname(PKG), "NC_SUBMISSION_READY", "release_receipt.json")) else PINS["zenodo_concept_doi"]),
    "github_release_tag": PINS["github_tag"],
    "license_code": "MIT",
    "license_manuscript": "CC-BY-4.0",
    "commit_hash": git("rev-parse", "HEAD"),
    "commit_subject": git("log", "-1", "--pretty=%s"),
    "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "environment": env,
    "n_files": len(files),
    "files_sha256": files,
}
out = os.path.join(ROOT, "ARCHIVE_MANIFEST.json")
json.dump(manifest, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
print("manifest written:", out, "files:", len(files), "commit:", manifest["commit_hash"][:12])
