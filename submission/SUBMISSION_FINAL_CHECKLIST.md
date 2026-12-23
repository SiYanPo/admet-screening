# Nature Communications 投稿终检与门户操作清单（2026-12-23 第 27 轮刷新版）

## 一、本轮已代你完成的真实闭环（不再只是“草稿待填”）

1. **B5 Zenodo / GitHub 公开存档（已完成 mint，DOI 真实可解析）**
   - 事实纠偏：原 `10.5281/zenodo.24550754` 并非“未 mint 预留号”，而是 2026-11-26 由 GitHub release `v0.9.2` 自动生成的公开归档（concept DOI `10.5281/zenodo.24550753`）。
   - 本轮协议冻结版 Release `v1.0.0-rc1` 已公开发布，Zenodo 自动铸出新版本 DOI：**`10.5281/zenodo.25567800`**（公开记录 `https://zenodo.org/records/25567800`，作者 Si, Yanpo + ORCID + 单位已正确写入；API 验证 state=done / open，Handle responseCode=1）。该 DOI 为 **C1 跑数前** 铸出的预注册协议锚点。
   - 终稿完整复现包 Release `v1.0.0`（含主稿、SI、SourceData、C1 结果与协议回执的精简归档）在 C1 跑完并入稿后发布；concept DOI `https://doi.org/10.5281/zenodo.24550753` 会自动解析到最新正式版本，主稿 Data/Code availability、Note 5 与封面信均已改用它（不再有任何 reserved DOI 措辞）。
   - 同时 `CITATION.cff` 与 `.zenodo.json` 作者已改为 **Yanpo Si（ORCID 0009-0004-6564-4760）**，后续 GitHub release 归档均自动署名本人。

2. **B2 ORCID 与作者身份（已核实并写入）**
   - ORCID：**`0009-0004-6564-4760`**（ORCID 官方公共 API 返回 200，given-names `Yanpo`、family-name `Si` 公开可见）。
   - 姓名：**Yanpo Si**（单作者兼通讯作者，按你的确认填写）；单位：**Henan University of Traditional Chinese Medicine**（取自 ORCID 公开 employment 记录）；邮箱：`912033477@qq.com`（已在 ORCID/OSF 验证）。
   - 已同步进主稿标题区、Author contributions（单人 CRediT 全角色）、Competing interests（单数 The author）、CITATION.cff、.zenodo.json、封面信签名、ZENODO_METADATA 与 Reporting Summary。

3. **B6 Reporting Summary、建议审稿人、42 条文献逐条解析（全部实做完）**
   - 官方表单文件（本目录）：
     - `ReportingSummary_NC_filled_flat.pdf` — **可直接上传的平铺可读 PDF**（3 页，9,724 字符，所有 PDF 阅读器可打开，零占位符）。
     - `ReportingSummary_NC_XFA_filled.pdf` — 官方 LiveCycle 原 PDF 写入了合法 datasets XML（统计勾选项按 y/n/a 正确编码，材料/方法抗体动物等全部设 n/a）。若你更想要 Adobe 原生渲染版，用 Adobe Acrobat Reader 打开它再 Ctrl+S 保存一次即可；若直接传平铺 PDF 也完全可读。
   - 建议审稿人（5 位，全部来自 NCBI PMC 官方 JATS XML 的公开通讯作者与邮箱，非编造）：见 `Suggested_Reviewers_Verified.md` 与 `.csv`——Fusheng Wang、Roman Joeres、Yi-Pei Li、Oscar Méndez-Lucio、Semen Yesylevskyy，附具体推荐理由、对应文献 DOI 与利益冲突核查说明。
   - 42 条文献逐条核验（`Reference_42_Verification_Report.md` + `Reference_42_Verified_Audit.csv`）：
     - **修正了 8 条真实错误**（Ref 3 补页码；Ref 12 更换已失效 FDA URL；Ref 13 纠正作者首字母/正式标题；Ref 14 补正式 DOI；Ref 25 纠正拼接错误的期刊卷期年；Ref 26 纠正第一作者 Joeres R 与正式标题；Ref 41、42 删除 deep 搜索综合摘要产生的死链，替换为原文实测的中国药科大学 2025 官方收费 PDF 与 Inductive Bio 商业服务页）。
     - 其余 34 条均经 Crossref/OpenAlex/Zenodo API/arXiv/PMC XML/PDF 原文核验为真。文献总数保持 42。
     - **连带修正 D3 成本表**：剔除 S57 中 4 行同样来自未核原文摘要的价格，整张 S57 重建为逐行附原文核验证据的表，Regime A 单试验区间更新为外部用户价 `0.0000076-0.0058 x L`（定性结论不变，已在 Note 2 与 ESTIMAND_SPEC 声明）。

## 二、仍需你本人决定/输入的极少量事项（我不冒充完成）

1. **基金编号（唯一影响 B3 清零的事实缺口）**：你已确认“有基金资助、河南省项目”，但两次弹窗未带回具体编号，本机基金类文件中亦未检索到。请直接回复一行：`机构全称 + 项目编号`（中英文或中文均可）。收到后我会把主稿 Funding 段与 Reporting Summary 中的待补提示一并替换并重跑门禁。
2. **透明同行评审（Transparent peer review）opt in / opt out**：这是政策选项。审稿意见公开与否由你权衡；投稿系统中选择即可。
3. **NC 投稿门户正式提交（按你的选择，我不代点最终提交）**：门户 https://www.nature.com/ncomms/submit （已实测 200 OK）。投稿前请确认你 Edge 已登录 Springer Nature 账号（若未登录需本人邮箱/机构账号登录或注册 https://www.springernature.com ）。

## 三、投稿门户上传对照表（全部文件已备妥路径）

| 门户步骤 | 上传 / 填写内容 |
|---|---|
| Article type | **Article** |
| Title | `Pricing evidence admission in multi-view ADMET ensembles`（8 词 ≤15） |
| Abstract | 取自主稿 Abstract 段（≤150 词，以终版 docx 为准） |
| Authors | Yanpo Si；ORCID `0009-0004-6564-4760`；Henan University of Traditional Chinese Medicine；通讯邮箱 `912033477@qq.com`（若基金外还需机构邮编/街道地址，按单位官方地址补） |
| Manuscript file | `ADMET_NC_全稿_v37_2026-12-19.docx`（工作区根目录最新版，与包内 `01_主稿/` 字节一致） |
| Cover letter | `NC投稿包_2026-12-12/01_主稿/CoverLetter_NC_v26_AUTO.md`（5 段、≤600 词、无中文附录、无占位符） |
| Supplementary / SI | `03_补充材料/` 全部 SI 表（含新 C1 确认性 `SupplementaryTableS59`）与 6 个 Notes（建议按 NC 要求合成 SI PDF 或按系统提示上传 CSV 表格包） |
| Source Data | `02_图/SourceData.xlsx`（含全部图/表及 C1 确认性 sheet） |
| Reporting Summary | `NC_SUBMISSION_READY/ReportingSummary_NC_filled_flat.pdf`（或 XFA 版 Adobe 保存后文件） |
| 代码/数据可用性 | 独立 Code availability 章节已在正文 Data availability 之后、References 之前；含可解析 Zenodo DOI `https://doi.org/10.5281/zenodo.24550753`、MIT 许可、GitHub 仓库与 `ARCHIVE_MANIFEST.json` 哈希清单。评审阶段如需“机密副本”也可直接上传 `NC投稿包_2026-12-12.zip`（代码已公开，不存在未公开代码需保密的问题）。 |
| Reviewers | 从 `Suggested_Reviewers_Verified.md` 选 3–5 位填入姓名/邮箱/单位与理由；避开已知私人关系 |
| 最后一击 | **最终 Submit 由你本人点击**。提交前若已回传基金号，确认我已完成最终门禁 5/5 PASS + XA 0 FAIL + ledger 15/15 ALL OK |
