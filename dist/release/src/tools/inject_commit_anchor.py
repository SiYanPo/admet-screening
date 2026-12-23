# -*- coding: utf-8 -*-
"""A3-续：把当前 git commit 注入 adt/__init__.py 的 __git_commit__。

不硬编码假哈希；每次构建镜像/归档前运行一次。
"""
from __future__ import annotations

import io
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT = os.path.join(ROOT, "adt", "__init__.py")
PLACEHOLDER = "@GIT_COMMIT_PLACEHOLDER@"


def current_commit():
    p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("git rev-parse HEAD 失败: %s" % p.stderr.strip())
    return p.stdout.strip()


def inject(commit=None):
    sha = commit or current_commit()
    src = io.open(INIT, encoding="utf-8").read()
    # 已是真实哈希时可直接替换（幂等）
    new = re.sub(
        r'__git_commit__\s*=\s*["\'][^"\']*["\']',
        '__git_commit__ = "%s"' % sha,
        src, count=1,
    )
    if new == src:
        return False, sha
    io.open(INIT, "w", encoding="utf-8", newline="\n").write(new)
    return True, sha


if __name__ == "__main__":
    changed, sha = inject()
    print("commit anchor:", sha, "(injected)" if changed else "(already set)")
