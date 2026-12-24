# -*- coding: utf-8 -*-
"""RX-44：门禁总运行器，落盘可核查的 gate-report.md。

## 为什么必须存在

第五轮评审的判决：门禁存在但未运行。包里没有任何机器日志，
"全绿"是不可证伪的声明。本脚本一次运行全部门禁，把每条命令的
完整 stdout/stderr/退出码写入 gate-report.md，并复制到投稿包内。

用法：
    python tools/run_all_gates.py --docx <稿> --letter <信> \
        --package <包目录> --figdir <图目录>
退出码 0 表示全部门禁通过。
"""
from __future__ import annotations

import argparse
import datetime
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

GATES = [
    ("G0–G2 数字/哈希/引用", ["adt.submission_gates"]),
    ("G3–G5 NC合规/封面信", ["adt.nc_compliance"]),
    ("G0.3–G10 第五轮新门禁", ["adt.round5_gates"]),
    ("15项数字对账账本", ["adt.reconciliation_ledger"]),
    ("XA 全量跨文档审计", ["adt.xaudit"]),
    ("G-REL 跨产物版本/状态/身份防漂移", ["adt.release_integrity_gate"]),
]


def run(cmd, kw):
    r = subprocess.run([sys.executable, "-m"] + cmd + kw,
                       capture_output=True, text=True, timeout=1200, cwd=ROOT)
    out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
    return r.returncode, out.rstrip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--letter", required=True)
    ap.add_argument("--package", required=True)
    ap.add_argument("--figdir", default="figures_nc")
    a = ap.parse_args()

    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    kw = ["--docx", a.docx]
    GATES[0][1].extend([])
    lines = [
        "# 门禁运行日志（机器生成）",
        "",
        f"- 运行时间：{stamp}",
        f"- 稿件：`{os.path.basename(a.docx)}`",
        f"- 封面信：`{os.path.basename(a.letter)}`",
        "",
        "> 本文件由 `tools/run_all_gates.py` 自动生成。每条记录含完整 stdout 与退出码。",
        "> 手工报告不能替代本日志：第五轮评审的判决是\"门禁存在但未运行\"。",
        "",
    ]
    failures = 0
    for name, cmd in GATES:
        c = list(cmd)
        if cmd[0] == "adt.nc_compliance":
            c += ["--letter", a.letter]
        if cmd[0] == "adt.round5_gates":
            c += ["--figdir", a.figdir]
        if cmd[0] in ("adt.xaudit", "adt.release_integrity_gate"):
            c += ["--package", a.package, "--figdir", a.figdir]
        if cmd[0] == "adt.reconciliation_ledger":
            c += ["--package", a.package]
        if cmd[0] == "adt.release_integrity_gate":
            c += ["--letter", a.letter]
        code, out = run(c, kw)
        import re as _re
        if code == 0 and _re.search(r"^\s*SKIP\b", out, flags=_re.M):
            code = 1
            out += "\n[run_all_gates] FAIL: SKIP verdict line detected (silent non-execution is forbidden)."
        verdict = "PASS" if code == 0 else "FAIL"
        failures += code != 0
        lines += [
            "---",
            "",
            f"## {name} — {verdict}",
            "",
            f"命令：`python -m {' '.join(c)} --docx {os.path.basename(a.docx)}`",
            f"退出码：`{code}`",
            "",
            "```",
            out,
            "```",
            "",
        ]

    lines += [
        "---", "",
        f"## 汇总：{'ALL PASS' if failures == 0 else str(failures) + ' GATE(S) FAILED'}",
        "",
        f"{len(GATES) - failures}/{len(GATES)} 门禁通过。",
        "",
    ]

    os.makedirs(os.path.join(a.package, "06_门禁输出"), exist_ok=True)
    out_path = os.path.join(a.package, "06_门禁输出", "gate-report.md")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print("wrote", out_path)
    print("RESULT:", "ALL PASS" if failures == 0 else "%d FAILED" % failures)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
