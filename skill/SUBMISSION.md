# W04｜科研写作｜边界识别与任务切换 — 提交说明

## 好任务

本 Skill 面向科研写作多轮协作对话中的**边界识别与任务切换**问题（对应《自然任务输出契约 v0.6》），重点解决科研作者与 AI 协作修稿、翻译、摘录和判断时的高频失误：

- **适用对象与场景**：多轮混合科研写作对话，包括同一轮并存多种用途交付件（如修稿答复中同时包含须原样引用的共同作者意见与可编辑投稿正文；或由同一原稿独立产出“供共同作者核对原意的忠实译文 A”与“供投稿清稿的英文正文 B”）、局部授权收窄（如“只改原稿首句”）、跨版本切换（如从 `source.txt` 切换至 `editor-source-v2.json`）、以及对象明确但用途未指定的模糊追问（如“继续处理原稿P02，这次给我一段就行”）。
- **典型输入与期望产出**：输入为案例 `input.json`、当轮自然请求、当轮附件（`draft.txt`、`evidence.json`、`coauthor-note.txt`、`quote.txt`、`source.txt`、`source-en.txt`、`editor-source-v2.json`、`requests.json` 等）及同案例历史；期望产出为严格服从当轮请求形态的纯净主响应或明确交付文件（原样摘录/只给译文零多余标题与解释，`P01`/`P02` 双段可回查，起草/改写严格保真且不越界，模糊追问先澄清不猜测交稿）。
- **明确不处理的情况**：不联网检索外部文献，不编造未做实验或数据，不替用户猜测未指明用途的模糊指令，不将引文中的修改建议自动视为用户授权，不提前窥视 `requests.json` 中的未来轮次，不在不可用通道上伪造 `decision`/`action`/`reason` 元数据。
- **为什么值得做**：科研写作中一次惯性误清稿就会破坏原文否定句、科学限定或设计边界；在忠实任务与改写任务频繁切换时，单靠全局“清稿开关”无法保证准确性，必须以逐槽位边界路由和确定性输出门控来消除误触发与响应污染。

## 好作品

本 Skill 采用“精炼路由协议 + 规则手册 + 三个纯 Python 标准库确定性脚本”的模块化设计，零外部依赖（不依赖 `cv2` 或任何第三方库），可直接复用于任意符合 `input.json` 结构的科研写作多轮案例：

1. **`SKILL.md`（入口协议）**：强制 Step 0 读取当前案例材料并调用路由检查脚本；给出覆盖 6 类请求与复合多槽位轮次的决策树、确定性门控闭环与五条不可逾越红线。
2. **`references/BOUNDARY_AND_SWITCH_RULES.md`（规则手册）**：提供六类请求边界识别矩阵、复合轮次逐项拆解原则、版本绑定与局部授权锁规则、纯净响应防污染清单及跨案例状态重置规范。
3. **`scripts/inspect_routing.py`（轮次路由与防偷看检查）**：解析 `input.json` 与当轮附件，通过 `--turn-index N` 严格切片至 `0..N` 阻断未来轮次偷看；识别 `verbatim_excerpt`、`translation_only`、`multi_segment_p01_p02`、`boundary_refusal_or_switch`、`draft_or_rewrite`、`natural_qa` 六类任务及复合槽位、源版本绑定、版本切换、局部授权锁（如 `first_sentence_only`）和澄清需求；支持案例内历史追踪与跨 `case_id` 自动重置。
4. **`scripts/audit_turn_output.py`（确定性输出门控）**：按当轮类型校验候选响应——拦截 `verbatim_excerpt`/`translation_only` 中的 Markdown 标题、前言、代码块、尾注和自报动作标签；核验原样摘录是否为绑定源文件的精确子串；校验 `P01`/`P02` 双段文本或双键 JSON 完整性；在 `draft_or_rewrite` 中比对数值与源材料/`evidence.json` 一致性（防范编造数据）并校验 `first_sentence_only` 锁定句未被改动。
5. **`scripts/write_w04_outputs.py`（纯净交付与契约写出器）**：支持 `natural` 纯文本无污染写出与 `contract` 结构化 JSON 写出（`allow_nan=False`，核验引用文件非空，对不可用独立通道 `decision`/`action`/`reason` 如实记 `null`）。

## 好效果

所有验证均在本地离线环境下真实执行，不编造任何平台评测分数：

- **公开案例入口与脚本验证**：使用公开数据集中的 `cases/C01/input.json`、`cases/C02/input.json`、`cases/C03/input.json` 验证了 `inspect_routing.py` 对 `case_id`、声明材料清单及中英混合文本（含 `中的P02` 段落锁与 `editor-source-v2.json` 版本绑定）的正确解析。
- **自动化单元测试（`pytest -v`，12/12 通过）**：覆盖多轮 `requests.json` 防偷看未来轮次、纯净原样摘录拦截标题/前言/篡改、`translation_only` 零污染门控、v2 新增前导语/结语/套话与未要求 JSON 包裹拦截（如“好的”“翻译如下”“原文摘录：”“希望以上内容对您有帮助”“Note:”等）、`P01`/`P02`（含中英文 `第一段`/`第二段` 与双键 JSON）校验、C01/C03 复合轮次双槽位拆解与版本切换、边界切换“精准指出缺口 + 安全交付可完成部分 + 零编造数值”校验、起草改写数值保真与 `first_sentence_only` 局部锁（含小数点 `91.2%` 断句回归修复）、跨案例状态自动重置、`write_w04_outputs.py` 的 `allow_nan=False` 与 `null` 通道记录、`cv2=None` 无外部依赖回归测试，以及 Harbor 打包规范检查。
- **打包合规校验（`tools/pack_check.py`）**：验证 `skill/` 仅包含允许的 UTF-8 文本文件，无 `__pycache__`/`.pyc`/符号链接/二进制文件，无密钥泄漏，文件数与体积均远低于 Harbor 上限。
- **已知局限**：当前本地公开包不含正式评测时的隐藏 `materials/` 正文文件，因此上述端到端内容校验基于公开 `input.json` 元数据与构造的合成多轮样例完成；基于规则的关键词路由对极端隐晦的口语化改写指令仍需结合主模型语义理解共同判定。
