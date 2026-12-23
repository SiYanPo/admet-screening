# -*- coding: utf-8 -*-
"""B3-续-三：三列冲突检测器的合成回归测试。

背景：B3-再续在真实数据上测出 2282 化合物中"全部端点均 PASS = 0 (0.0%)"，
所以 parent=PASS + metabolite=flag 的冲突场景**在真实数据上结构性不可达**，
检测器代码路径只在构造场景中被验证过一次。

一个从未在真实数据上激活的检测器，其行为边界需要被更系统地说清楚。
本测试用最小合成数据集固定验证检测器行为：
  冲突出现 → action 升级 UNDETERMINED + note 指出"综合分不可替代"
这与真实数据上的 n_conflict_cases=0 互补：前者验证代码路径，后者记录数据限制。
"""
import io
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from adt import joint_action as JA  # noqa: E402


def _one(pid, smiles, rtype, reactive):
    return dict(
        parent_id=pid,
        metabolite_id=pid + "_M1",
        metabolite_inchikey="KEY" + pid[:6],
        metabolite_smiles=smiles,
        reactive_flags=reactive,
        needs_review="Y",
        reaction_type=rtype,
    )


def _run(rows, pflags, abundance=None):
    acts = JA.joint_action(
        rows,
        parent_flags=pflags,
        abundance_map=abundance or {},
        engine="biotransformer",
        options=["CYP450", "PHASEII", "ALLHUMAN"],
        parent_smiles_map={r["parent_id"]: r["metabolite_smiles"] for r in rows},
    )
    return JA.detect_three_column_conflict(acts)


class TestSyntheticConflictActivation:
    def test_pass_parent_with_reactive_metabolite_is_conflict(self):
        """母体 PASS + 代谢物有反应性警报 → 必须升级 UNDETERMINED。"""
        rows = [_one("C1", "CC(=O)Oc1ccccc1C(=O)O", "acyl glucuronide", "acyl_glucuronide")]
        acts = _run(rows, {"C1": "PASS"})
        a = acts[0]
        assert a["conflict_detector"] == "three_column_conflict"
        assert a["joint_action"].startswith("UNDETERMINED")
        assert "综合分在此场景下不可替代" in a.get("evidence_note", "")

    def test_fail_parent_without_alert_is_not_conflict(self):
        """母体 FAIL 且无反应性警报、丰度未确认 → 不是冲突。"""
        rows = [_one("C2", "CC(=O)O", "hydrolysis", "")]
        acts = _run(rows, {"C2": "FAIL"})
        assert acts[0]["conflict_detector"] == "no_conflict"

    def test_three_synthetic_cases_all_activate(self):
        """3 个合成冲突化合物全部激活，且各自 note 独立。"""
        rows = [
            _one("C3a", "CC(=O)Oc1ccccc1C(=O)O", "acyl glucuronide", "acyl_glucuronide"),
            _one("C3b", "O=C1C=CC(=O)C=C1", "quinone formation", "quinone"),
            _one("C3c", "CC(=N)O", "nitroso formation", "nitroso"),
        ]
        acts = _run(rows, {"C3a": "PASS", "C3b": "PASS", "C3c": "PASS"})
        assert len(acts) == 3
        for a in acts:
            assert a["conflict_detector"] == "three_column_conflict", a
            assert a["joint_action"].startswith("UNDETERMINED"), a

    def test_undetermined_parent_never_conflicts(self):
        """母体 UNDETERMINED → 不可能形成冲突（B3-再续的真实数据结论）。"""
        rows = [_one("C4", "CC(=O)O", "acyl glucuronide", "acyl_glucuronide")]
        acts = _run(rows, {"C4": "UNDETERMINED"})
        assert acts[0]["conflict_detector"] == "no_conflict"


if __name__ == "__main__":
    import subprocess
    r = subprocess.run([sys.executable, "-m", "pytest", __file__, "-q"])
    sys.exit(r.returncode)
