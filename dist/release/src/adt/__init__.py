# -*- coding: utf-8 -*-
"""ADMET 决策支持工具包（长表契约 + 适配器 + 饱和扫描）。

版本从 `adt/_version.py` 单一源导入（D3）。此前这里是硬编码的 "0.1.0"，
与 pyproject 的 3.2.1、SKILL.md 的 4.0-dev 构成第四轨分歧，已消除。
"""

from ._version import __version__, CAPABILITY_LEVEL, DOC_REVISION  # noqa: F401

# A3-续（2026-12-08）：固定 commit 锚。任何声称"某数字来自 v4.48"的引用，
# 都可通过该哈希追溯到确切代码状态。构建时由 tools/inject_commit_anchor.py
# 从 `git rev-parse HEAD` 注入；源码内保留占位符，不硬编码假哈希。
__git_commit__ = "d7ae20775d110997a1a2039bacc21321b6be46ce"

__all__ = ["__version__", "CAPABILITY_LEVEL", "DOC_REVISION", "__git_commit__"]
