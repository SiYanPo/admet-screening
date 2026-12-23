# 引擎条件性与避免过早聚合：本 skill 的方法论立场

**版本**：v4.40-dev（2026-11-29）
**适用范围**：`bt` / `gut-micro` 的全部代谢产物结论，以及 `met-risk` 的联合风险输出

---

## 一、立场声明：所有代谢产物结论都是"引擎条件下"的结论

本 skill **不绑定单一代谢引擎**，也不把任何产物表表述为"代谢的真实图景"。

每一份产物结论都必须被读作：

> **在引擎 X、代谢系统 Y、参数 Z 下，母体 M 的预测产物集合。**

这不是工程上的谨慎措辞，而是认识论立场。理由在 2026-11-29 的条件性审计中已经量化：

### 实测证据（6 个真实母体，BioTransformer vs SyGMa）

| 输出列 | 一致 | 不一致率 |
|---|---|---|
| `parent_flag`（有无反应性告警） | 4/6 | **33.3%** |
| `reactive_types`（告警类型） | 4/6 | **33.3%** |
| `phase`（相别构成） | 0/6 | **100%** |

个别母体：
- **APAP**：BioTransformer 告警 Y，SyGMa 告警 N
- **Digoxin**：BioTransformer 告警 Y，SyGMa 告警 N
- **Quercetin**：产物数 1 vs 18（重叠比 0.06）
- **Donepezil**：产物数 16 vs 0

第二组严格同母体对照（HGUT vs ABIOTICBIO，WBLG-A/B）：

- 告警列 100% 一致（但**两边都是 N，无区分力**）
- 相别构成 **100% 不一致**（I6 vs I3、I8 vs I5）

**结论**：引擎选择会实质改变最终风险输出；在部分化合物上甚至翻转告警的有无。因此，凡是不写引擎版本的代谢风险结论，都是不完整的。

### 常设产物要求

`met-risk` 的输出目录必须包含 `met_risk_meta.txt`，记录：
- 产物表来源路径
- 引擎名与版本（由上游产物表提供）
- 代谢系统（HGUT / CYP450 / PHASEII / …）
- 调用日期

**并跑对照不是一次性验证，而是本 skill 的常设产物。** 新增引擎时，必须在固定基准集上产出对照表后才能进入默认路径。

---

## 二、避免过早聚合：为什么不给"综合风险分"

M10 的常见实现会输出一个 `joint_risk_score`，把母体 ADMET、代谢物毒性、反应性告警加权求和。**本 skill 明确不这样做。**

### 方法论理由

1. **量纲不同**：母体风险是**暴露风险**（给定剂量下的全身暴露），代谢物风险是**新生成的毒性实体**（其暴露量由形成速率决定）。把两者加权求和，物理意义不成立。

2. **处置不同**："母体无毒但代谢物形成酰基葡糖苷酸"与"母体本身有毒"是两种完全不同的决策。前者需要抑制代谢路径或做共价结合实验；后者是直接淘汰。合成一个数字会把它们压成同一个读数。

3. **文献支持**：
   - ComputaBio 2025（*How Reliable Are In Silico ADMET Predictions?*）提出 **Prediction × Confidence × Decision Criticality Matrix**，明确把方向、置信度、决策临界性分开陈述，并指出"同一种模型质量不能跨 ADMET 端点迁移"。
   - ICH 遗传毒性指南采用 **Weight-of-evidence approach**：逐项评估体外、体内、机制证据，而不是合并成一个分数；明确指出"统计学显著但在历史对照范围内"的结果可能无生物学相关性。
   - 本 skill 的 ADMET 论文主张"报告阈值而非单一 verdict"——**同一哲学在代谢侧的表达就是不合成综合分**。

### 实现

联合风险表固定三列并列，各自可独立追溯：

| 列 | 含义 | 不得混淆的对象 |
|---|---|---|
| `parent_flag` | 母体自身是否触发端点告警 | 代谢物告警 |
| `metabolite_flags` | 哪些产物触发告警、什么类型 | `reactive_flags`（见下） |
| `exposure_note` | 证据类型（预测/实测/仅 in silico） | 暴露量（见下） |

---

## 三、`reactive_flags` 是结构警报，不是生物活化预测

这是必须写在使用界面上的一句话。

**`reactive_flags = acyl_glucuronide` 的含义是**：该代谢物含有酰基葡糖苷酸结构，具有发生酰基迁移与共价结合的结构基础。

**它不意味着**：该代谢物已被预测为有毒、已在体内形成、或已造成临床毒性。

大量含结构警示的药物并不表现临床毒性，原因包括：形成比例低、被谷胱甘肽清除、暴露不足、靶器官不相关。

因此联合风险表里 `reactive_flags`（结构警报）与 `metabolite_flags`（毒性端点预测）**必须分开陈述**，不得合并。

**判据边界**（已修正并双向验证）：
- 只认 `acyl glucuronid`（羧酸成酯），不认普通 `glucuronid`
- 普通 O-葡糖苷酸化（酚/醇羟基成醚）是解毒反应，无亲电性
- 另认 epoxide / quinone / nitroso / nitrenium / iminium / michael acceptor
- 正反验证：diclofenac acyl glucuronide 与醌亚胺命中；4-羟基双氯芬酸不命中

---

## 四、种属差异：被主动管理的范围边界

### 当前边界（明确声明）

> 本版本的全部代谢物丰度与稳定性结论均为**人体默认假设**。
> 跨种属外推（human ↔ rat ↔ mouse）不在能力范围内。
> `ALLHUMAN` 指"人体全部代谢系统"，不代表种属维度的比较。

**技术原因**：BioTransformer Web API 只接受 9 个代谢系统选项（CYP450 / EC-BASED / PHASEII / HGUT / ENVMICRO / ALLHUMAN / SUPERBIO / MULTIBIO / ABIOTICBIO），**没有物种参数**。物种只在本地 jar 中提供。

### 路线图

| 阶段 | 动作 |
|---|---|
| 短期（当前） | 维持边界声明；在 `met_risk_meta.txt` 中写明 `species_assumption=human_default` |
| 中期 | 把 `import-external` 扩展为**引擎可替换接口**，对接支持菌株/酶/种属条件的引擎（MicrobeRX、MDM） |
| 长期 | 以 `--engine` 的并跑对照表作为常设产物，让"引擎条件性"成为可审计事实而非声明 |

**这不是被动限制，而是被主动管理的范围边界**：我们明确知道结论在什么条件下成立、在什么条件下不成立。

---

## 五、丰度耦合：有明确前置门槛的路线图项（非无限期推迟）

外部要求指出：`exposure_note` 记录的是**证据类型**，不是**暴露量**。
代谢活化毒性的经典逻辑是——风险不仅取决于"是否形成反应性代谢物"，
还取决于**形成速率/丰度相对于母体清除的比例**。CIOMS DILI 共识与 FDA 指南
给出可操作的监管锚点：若酰基葡糖苷酸占人体代谢 ≥10%，建议合成并测试其化学反应性。

### 双轨门槛（可审计，已冻结；2026-12-05 修订）

原设计只有单一门槛"引擎产物集稳定（30+ 母体、Wilson 上界<0.30）"，
把丰度工作无限期挂在引擎工作之后。现拆为**两条独立轨道**：

**轨道 A — 引擎一致性门槛**（决定 `abundance_tier` 的**数值化**）

| 条件 | 阈值 | 当前 |
|---|---|---|
| 固定基准集 | ≥30 母体 | 5 |
| `parent_flag` 不一致率 Wilson 95% 上界 | <0.30 | 40%（CI 12–77%） |
| 引擎参数哈希归档 | 必须 | 已实现 v4.45 |

**轨道 B — 丰度不确定性可估计门槛**（决定**分层**是否可并行推进）

即使引擎切换未完成，也可基于现有产物中可用的代理信号做粗粒度不确定性分层：

| tier | 可得代理 | 是否阻断 |
|---|---|---|
| `low_uncertainty` | 引擎给出明确相对排序 + 反应类型特异 + 单一主产物 | 否，可按 medium 进入评估 |
| `medium_uncertainty` | 有排序但无数值，或反应类型泛化 | 否，单列保留 |
| `high_uncertainty` | 无排序/无特异性/产物集不稳定 | **是**，阻断为 UNDETERMINED |

**当前状态**：轨道 A 未达；轨道 B 的代理信号可构造，但**尚未 calibrated**——
因此 `abundance_threshold_flag=unknown` 仍按二元规则阻断，不提前放行。
轨道 B 达成后，二元 unknown 将细分为三档，只有 high_uncertainty 阻断。

**监管锚点不变**：CIOMS DILI / FDA 的 ≥10% 阈值仍落在二元字段上；
分层是对"未知"的细化，不是取消阻断。

### 方法学依据（已核实）

- DMoVGPE（代谢丰度概率建模）：校准的 95% 可信区间能捕获高变异代谢物真值；
- VGPR 的区间"往往过窄，低估真实变异"——说明**区间宽度本身需要校准才可信**。
因此轨道 B 的"低不确定性"不能靠直觉给定，必须有校准证据才放行。

### 引入后的输出规约（预先声明）

一旦门槛满足，`abundance_tier`（major/minor/trace/unknown）必须与 `reactive_flags` **交叉呈现**：

| 组合 | 处置信号 |
|---|---|
| 主要产物 + 反应性警报 | 高优先级，需实验复核 |
| 痕量产物 + 反应性警报 | 候选性，不单独触发处置 |
| 任一 tier + `abundance_threshold_flag=unknown` | joint action 阻断（已在 v4.42 实现） |

当前 `abundance_threshold_flag`（meets_10pct / below_10pct / unknown）已实现
"丰度未知即阻断"的二元形态；`abundance_tier` 是在门槛达成后的**细化**，
不是当前缺失。监管锚点已落在二元字段上，这一层已经可用。

### 为什么不现在就引入

在引擎产物集合本身尚不稳定（5 母体 `parent_flag` 不一致率 40%，
Wilson 区间跨 12%–77%）的情况下加连续丰度分档，只会制造**虚假精度**。
顺序：先扩样本并收窄 CI，再谈丰度分级。

---

## 六、SoM（代谢位点）方案 A：技术可行，但验证受限

对当前 17 个产物做 RDKit MCS 结构 diff 原型（`tools/som_diff_prototype.py`）：

- MCS 覆盖率：min 0.692 / median 1.000 / max 1.000
- 与 `reaction_type` 文本的一致性：**9 yes / 8 no（53%）**

**关键判读**：不一致的 8 条里，多数是结构上明确为葡糖苷酸化（`meta_diff` = C6O6 糖基），但 `reaction_type` 被标成 "Decarboxylation of aromatic L-amino acid"。

**所以**：
- 结构 diff **能**定位修饰（糖基化、羟基化都能在原子层面看到）
- 但 **`reaction_type` 不能作为验证真值**——上游标注约 47% 不可靠
- 在建立独立标注集之前，方案 A **不进路线图**

**我修正自己之前的判断**：上一轮我说"方案 A 成本低、值得做"。实测后，结论改为"技术可行但验证受限，暂缓"。

---

## 七、可复现基准集

为使第三方能在**本 skill 自己的产物上**重跑引擎对照，固定基准集随 skill 发布：

| 集合 | 内容 | 路径 |
|---|---|---|
| A | WBLG-A / WBLG-B，HGUT vs ABIOTICBIO（严格同母体） | `out_wbh/exp2/metabolites_biotransformer_{HGUT,ABIOTICBIO}.csv` |
| B | APAP / Diclofenac / Digoxin / Quercetin / Terfenadine / Donepezil，BioTransformer vs SyGMa | `run6/bt/metabolites_biotransformer.csv` 与 `fullrun_20261122/out/metabolites_sygma_local.csv`（映射见脚本） |
| C | 肠道菌代谢 17 产物 / 3 母体 | `out_case/gut/metabolites_gut.csv` |

对照脚本：
- `tools/engine_conditional_audit.py` — 同母体两引擎/两系统的三列不一致率
- `tools/som_diff_prototype.py` — 结构 diff 与 reaction_type 一致性表

**记录要求**：每次对照必须写明引擎版本、代谢系统、参数与调用日期。脚本已把来源路径写进 `met_risk_meta.txt`。

---

## 八、MicrobeRX 实装与最终对照（2026-11-29 补记）

### 安装路径（不再以"装不上"结案）

MicrobeRX 0.3.2 在默认 Python 3.13 下确实装不上——`parmed` 在 PyPI 只有 sdist，
旧版 `Bio.Align.Applications` 同样需要 MSVC Build Tools。换思路后成功：

1. 下载 micromamba（4.5 MB，bzip2 包，`tar --force-local` 解压）
2. 用户级创建 Python 3.11.18 环境（无需 UAC）
3. **从 conda-forge 装预编译的 `parmed=4.3.1` 与 `biopython=1.80`**
4. 在该环境 `pip install microberx`（PyPI 官方，63.5 MB wheel）

`import microberx` 成功，暴露 `MetabolitePredictor` / `RuleGenerator` 等。
Docker Hub 被 DNS 污染、两条已有镜像都是 Python 3.13，故 Docker 路径放弃；
conda-forge 预编译包是绕开 MSVC 的关键。

### 真正的引擎对照（BioTransformer vs MicrobeRX）

完整后台任务跑完后，对固定基准集的 **5 个母体**（APAP / Diclofenac /
Digoxin / Quercetin / Terfenadine；Donepezil 因 MicrobeRX 未产出产物被跳过，
其本身属于 `not_assessable` 情形），两引擎产物各取置信度 top-20，分别走
`met-risk` 后比较：

| 列 | 一致 | 不一致率 |
|---|---|---|
| `parent_flag` | 3/5 | **40%** |
| `reactive_types` | 3/5 | **40%** |
| `phase` | 0/5 | **100%** |

留一引擎 action 对照：**翻转率 40%（2/5）**——APAP 与 Digoxin 从
`UNDETERMINED` 变为 `NO_REACTIVE_FLAG`。

**更正说明**：此前用 3 个母体的中间结果报告过 66.7%，完整集跑完后效应量
降到 40%。**以 5 母体的 40% 为准**——扩大样本后方向不变但幅度缩小，这是
正常的，不能只报告先看到的更大数字。

**样本仅 5 个母体，统计效力仍弱，结论是方向性的。** 但它与 MicrobeRX 论文
（DrugBank 已知代谢物 63.2% vs BioTransformer 16.70%）的方向一致：
**引擎选择对下游风险结论的影响是实质性的，不是脚注级的。**

### XenoSite SOR 审计的数据许可边界（要求2 的最终结论）

尝试获取 XenoSite 的 GSH 反应性数据集做结构警报审计，结论是**数据层面不可行**：

- XenoSite 论文（Sanchez et al., *Chem Res Toxicol*, PMC5871349）明确写道：
  "our license for the AMD data did not allow us to publish the structures of the entire data set"
- 公开的只有 **registry numbers** 与 GSH reactive 二元标签，以及少量非反应性环氧化物
- **没有 SMILES** → 无法把本 skill 的 `acyl glucuronide / epoxide / quinone / ...`
  判据映射到 XenoSite 标注上

因此**不报告召回率/精确率**——没有结构就没有判据作用点，编数字等于伪造。
正路是需要 AMD 数据库授权，或用其它公开结构集（如 FDA 肝毒性案例）另建标注。

### 四个新增字段（把未知显式化并阻断判定）

`adt joint-action` 输出：

| 字段 | 取值 | 阻断规则 |
|---|---|---|
| `abundance_threshold_flag` | `meets_10pct` / `below_10pct` / `unknown` | 阳性警报 + unknown → `UNDETERMINED` |
| `metabolite_domain_flag` | `in_domain` / `out_of_domain_approximate` | 域外比例 >30% → `UNDETERMINED` |
| `coverage_assessable` | Y/N + `not_assessable (engine coverage gap)` | 母体含前体但引擎无对应覆盖 → 阴性不得判读 |
| `kinetic_caveat` | 条件性声明 | FAIL 且母体 PASS 时强制打印 |

`abundance_threshold_flag` 有监管锚点：CIOMS DILI 共识 / FDA 指南的
**≥10% 主要代谢途径阈值**——这不是凭空造的丰度分档。

实测：对 `out_case/gut` 的 3 个母体，3/3 判定被阻断（丰度未知 + 引擎覆盖窄），
没有默认 PASS/FAIL。窄覆盖（HGUT+PHASEII）判 `not_assessable`，
加入 CYP450/ALLHUMAN 后恢复可判读。

留一引擎 action 对照的 6 母体版本：`action` 翻转率 **50%（3/6）**；
Donepezil 在 SyGMa 下无产物时正确输出 `not_assessable` 而非空串。

---

## 九、M11 成药性-稳定性联合评估（2026-11-29 补记）

### 核查：缺口不在排序，在 MD 接口

对照 3.4 与 M11 描述后逐条核查：

| 外部描述 | 实际 |
|---|---|
| 缺代谢产物预测 | **已补**（`bt`/`gut-micro`/`met-risk`） |
| 缺 hERG/CYP 专项 | **已有**（cardiac_herg_ic50/inh_pct、cyp1a2/2c9/2d6/3a4_inhibition） |
| 缺适用域与不确定性 | **强**（trust / knn-sensitivity / conformal / conformal-class） |
| 缺成药性-稳定性联合排序 | **部分**：排序框架已有 Pareto + rank guard，但 `interop` 只对接 PK-Sim/NONMEM，**不接 GROMACS/AMBER** |
| QSAR 活性预测 | **无**（本 skill 是 ADMET 证据聚合，不做活性 QSAR） |

所以真缺口是 **MD 数据接口 + 量纲归一化**，不是排序方法本身。

### 文献依据

- **Factor Xa 抑制剂**（IJMS 2026）：对接排名最高的两个化合物因 MD 一致性
  与 MM/GBSA 被降级——联合评估确实改变优先级。
- **NDM-1**（2026）：4 个配体对接分数都好（-9.34~-9.77），MD 中全部漂移，
  其中 M2 在 30 ns 后远离催化中心——对接假阳性。
- **ERα 拮抗剂**（MDPI 2025）：先分别看六个端点，再用 Pareto 考察权衡；
  不生成结构、不建立 SAR，需独立数据与实验验证。

三者共同支持：**对接轴与 MD 轴必须分开，不得加权抵消；适用域状态前置。**

### 新增 `adt md-axes` / `adt/md_axes.py`

把 MD 结果转成与 `desire`/`rank` 兼容的 `axis_scores.csv` 契约：

- 识别列：`ligand_rmsd_mean`、`contact_persistence`、`binding_dg`、
  `hbond_occupancy`、`protein_rmsd_mean`；`--include-docking` 另加 `docking_score`
- 分段线性 desirability，**不合成综合分**
- `--domain` 接入适用域：域外/unknown 的分子**不进 Pareto**
- `--threshold` 可覆盖阈值（RMSD 默认 0.25 nm 稳定 / 0.5 nm 漂移）

实测：4 个分子中 2 个因域状态被阻断；Diclofenac 对接 d=0.82 但 MD RMSD d=0.0，
两轴分开呈现，不会被"对接好"掩盖。

**修正了一个方向 bug**：初版把 RMSD 写成 `low=0.15/high=0.50`，导致稳定值
0.18 被算成 0。对 `direction=low`，`low` 是**差端**（0.50 漂移）、
`high` 是**好端**（0.15 稳定）。已修正并复检。

---

## 十、输入可靠性审计：置信度分层与反证测试（2026-11-30）

### 为什么必须分层，而不是归一化置信度

实测三个引擎的 `predictive_value` 语义完全不同：
- gut-micro：字符串 `rule_engine`（17/17）
- BioTransformer：全空（66/66）
- MicrobeRX：未标定数值（3.0 / 2.129）

**没有可比的跨引擎概率分数。** 因此 `adt input-reliability` 按**证据类型与特异性**
分层，不把不同来源的数字硬归一：

| tier | 判据 |
|---|---|
| `high` | 阳性质控确认 / 数据库注释 / 实测来源 |
| `medium` | 引擎数值分数存在但未跨引擎标定；或明确酶归属 + 具体反应类型 |
| `low` | 仅规则引擎泛化、无标定分数、无明确酶 |

**默认只 high/medium 进 ADMET 评估；low 单列 `products_low_tier_held.csv`。**

对 `out_case/gut` 的 17 条产物实测：high=0 / medium=13 / low=4 → 13 条进 ADMET，
4 条单列。这与"top-k 精确率通常只有 8–14%"的文献发现一致：
**产物集合的噪声必须被显式管理，而不是靠引擎选择掩盖。**

文献依据（已核实）：
- Chem Sci 2020, doi:10.1039/d0sc02639e：Top13 精确率 12.0–13.6%，Top20 8.7–10.5%
- Brief Bioinform 2024, doi:10.1093/bib/bbae374：Top15 精确率 8.6–10.9%
- JCIM 2026（Gao et al., 66:2918–2928）：11 个人体放射性标记药物的基准
- 注：用户提供的 4.0–13.9% 区间未在可访问表格中直接核实，**不照抄**

### 反证测试（预声明 6 例）

在看结果之前冻结 3 应拦 + 3 不应拦：

| 例 | 场景 | 期望 |
|---|---|---|
| F1 | 母体含游离羧酸但引擎无 PHASEII 覆盖 | should_block → `not_assessable` |
| F2 | 反应性警报阳性但丰度未知 | should_block → `UNDETERMINED` |
| F3 | 域外比例阈值阻断**规则存在性** | should_block（规则级，非端到端） |
| F4 | 酚羟基 O-葡糖苷酸化 | should_not_block（不误报 acyl） |
| F5 | 域内、覆盖完整、无前体 | should_not_block（不误拦） |
| F6 | 对接好但 MD 漂移 | should_not_block（两轴分列，无综合分） |

**实测 6/6 通过。** 但 F3 只是规则存在性检查——`joint_action` 的背景集就是
产物自身，自比自难以触发真正的域外；端到端域外验证需要外部背景集，
归入路线图 P0-3 的外部盲测。

**过程中修了两个属于测试自身的 bug**：F2 的 `pass_condition` 解析取错词；
F5 把 `coverage_assessable == Y` 硬编码成 `== N`。两者都会把测试自身的错误
伪装成框架失败——已修正并复检。

### 许可约束结构化

`DATA_MANIFEST.json` 新增 `license_constraints`（4 源），逐源记录
`constraint / public / unexecutable_validation / consequence / reference`。
`adt input-reliability` 同时输出 `license_constraints.csv`。

XenoSite 的 AMD 许可限制明确写为"该验证在当前许可约束下不可执行，
相关结论限于内部一致性"——**不是跳过，而是声明边界**。

---

## 十一、分位数敏感性与 variance 信号源优先级（2026-12-08）

### q 敏感性（hERG 959，novelty 分位数）

| q | 阈值 | T4 (high) | T3 (low) |
|---|---|---|---|
| 0.50 | 0.8583 | 481 (50.2%) | 478 (49.8%) |
| 0.75 | 0.8720 | 245 (25.5%) | 714 (74.5%) |
| 0.90 | 0.8816 | 97 (10.1%) | 862 (89.9%) |

**T4 比例从 50.2% 降到 10.1%——分层对 q 高度敏感，q=0.75 不是稳健选择。**
因此 `audit_footprint` 必须记录 q 值并标注"分层条件性"，不得把 tier 分布
当成与阈值无关的客观事实。

### variance 信号源优先级链

参照集无真实标签导致 kNN 标签方差全 0（已标 degenerate）。
`resolve_variance_signals()` 改为多源优先级：

1. conformal 区间宽度（有 conformal 输出时）
2. ensemble 多源方差
3. kNN 标签方差（仅当参照集有真实标签，即方差 >0）
4. degenerate（均不可用时，不参与双信号分级）

`dual_signal_note` 记录本次各来源使用比例。这把"数据缺陷被标注为 degenerate"
变成"有优先级的多源不确定性信号选择"。

### 三列冲突可达性量化（out_ext/reliability.csv）

| 项 | 值 |
|---|---|
| 化合物总数 | 2282 |
| 全部端点均 PASS | **0 (0.0%)** |
| 含 FAIL | 2153 |
| 含 UNDETERMINED | 2038 |

**`parent=PASS + metabolite=flag` 在当前 verdict 体系下结构性不可达**——
没有任何化合物的全部端点均为 PASS。因此三列冲突检测器在真实数据上永远不会
被激活，不是检测器缺陷，是 verdict 体系特征。三列并列的决策价值在此数据上
不可被检验。
