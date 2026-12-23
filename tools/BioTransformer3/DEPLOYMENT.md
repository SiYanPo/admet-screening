# BioTransformer 3.0 本地部署（2026-12-11 跑通）

## 状态

✅ **已跑通，无需注册，无需 Maven**

我此前两次判断错误，必须先纠正：

1. ❌ "官方站需邮箱注册" → **错**。官网只给 Bitbucket 源码链接，无注册表单。
2. ❌ "需装 Maven 自行构建" → **错**。仓库直接带预编译 jar `BioTransformer3.0_20230525.jar`。

## 安装位置

`tools/BioTransformer3/`（118 MB），包含 jar 及全部依赖目录（`btkb`、`config.json`、`inputFolder`、`supportfiles`）。

**README 明确要求**：jar 与所有文件夹必须在同一目录，否则无法运行——已满足。

## 环境

- **JDK 21**：`~/.workbuddy/binaries/jdk21/bin/java`（Temurin 21.0.13.1）
- 实测 jar 内部自称 version 4.0（文件名是 3.0_20230525），`-h` 正常输出

## 已验证的调用（端到端）

```bash
cd tools/BioTransformer3
~/.workbuddy/binaries/jdk21/bin/java -jar BioTransformer3.0_20230525.jar \
  -k pred -b cyp450 -icsv example.csv -ocsv out.csv
```

实测结果：

```
RC=0
Unique metabolites: 11
Successfully completed metabolism prediction for 2 out of 2 molecule(s).
```

输出 CSV 5714 字节，含 InChI / InChIKey / SMILES / PUBCHEM_CID / Molecular formula / ALogP / Lipinski_Violations 等列。

## 输入格式（重要）

CSV 表头必须是 `SMILES`，每行一个 SMILES：

```
SMILES
CN1CCC[C@H]1C2=CN=CC=C2
CN1C=NC2=C1C(=O)N(C(=O)N2C)C
```

**坑**：`-ismi test.smi` 会把文件名字符串当 SMILES 解析并报
`InvalidSmilesException: could not parse 'test.smi'`。**用 `-icsv` 而不是 `-ismi`。**

## 与 SyGMa 的对照关系（P3 真跨引擎）

| 维度 | SyGMa | BioTransformer |
|---|---|---|
| 方法 | 规则枚举 + 反应打分 | 知识库 + 机器学习（EC/CYP450/PhaseII/hgut） |
| 实现 | Python | Java |
| 规则来源 | SyGMa 反应库 | BTKB + CyProduct + CypReact |
| 模块 | 单一 | 5 个独立模块 |

这是**两个独立实现的引擎**，满足"真跨引擎"要求——不再是之前的"同引擎双参数"。

## 建议的 P3 重跑设计

1. 母体集：换独立来源（DrugBank 上市药 / NPASS），消除与 P2 的 100% 分子重叠
2. 两引擎并行：SyGMa（现有）+ BioTransformer cyp450 模块
3. 比较：代谢物集合 Jaccard、Top-k 产物一致性、`parent_flag` 不一致率
4. 报告：跨引擎不一致率 vs 同引擎双参数不一致率（62% @100 母体）

## 仍需注意

- 环境微生物模块（envimicro）使用 EAWAG 数据库，**商业用途需向 EnviPath 申请许可**。我们只用 cyp450，不涉及。
- 该 jar 预测速度：2 分子约 17 秒（含启动）。100 母体 × 5 模块需评估总时长。
