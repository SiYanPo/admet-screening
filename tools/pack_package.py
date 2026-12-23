# -*- coding: utf-8 -*-
"""Re-zip the submission package (NC投稿包_2026-12-12) into NC投稿包_2026-12-12.zip."""
import os
import shutil
import zipfile

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12"
SRC = os.path.join(BASE, "NC\u6295\u7a3f\u5305_2026-12-12")
ZIP = os.path.join(BASE, "NC\u6295\u7a3f\u5305_2026-12-12.zip")
TMP = os.path.join(BASE, "_tmp_pack")


def main():
    if os.path.exists(TMP):
        shutil.rmtree(TMP)
    os.makedirs(TMP)
    for root, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d != "NC\u6295\u7a3f\u5305_2026-12-12"]
        for f in files:
            p = os.path.join(root, f)
            dst = os.path.join(TMP, os.path.relpath(p, SRC))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst)
    if os.path.exists(ZIP):
        os.remove(ZIP)
    n = 0
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(TMP):
            for f in sorted(files):
                p = os.path.join(root, f)
                z.write(p, os.path.relpath(p, TMP))
                n += 1
    shutil.rmtree(TMP)
    print("packed", n)


if __name__ == "__main__":
    main()
