# OMP Tandem

**为你的编程智能体配备一位独立的 AI 搭档。**

通过 [Oh My Pi](https://github.com/can1357/oh-my-pi) 共同讨论、设计、实现和审查，保留对话，并隔离各项目的 MCP 数据。

[English](README.md) · [Русский](README.ru.md) · **简体中文**

[![CI](https://github.com/Flyozzzz/omp-tandem-public/actions/workflows/ci.yml/badge.svg)](https://github.com/Flyozzzz/omp-tandem-public/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](pyproject.toml)

[快速开始](#快速开始) · [Jev 与路由](#jev) · [完整指南](docs/guide.zh-CN.md) · [发布版本](https://github.com/Flyozzzz/omp-tandem-public/releases) · [参与贡献](CONTRIBUTING.md)

## 为什么选择 OMP Tandem？

第二个智能体不应只是认可第一个智能体的工作。OMP Tandem 可以提供独立推理、比较替代方案、承担互不重叠的实现任务，并根据证据核对结论。

- **真正的 OMP，自选提供商。** 使用官方 `omp_rpc` 和 `omp --mode rpc`，而不是替代性的直接 API 包装器。
- **适度规划。** 独立评估、一次比较、明确计划，然后实现与交叉检查；不因每次局部修复重新审计整个项目。
- **持久对话。** 保留基础约束，在同一对话中更新当前目标。
- **隔离的知识。** 分离项目历史，可选用版本化产品规则，并显式共享上下文。
- **诚实的结果。** 结构化结果、带期限的问题，以及可恢复的中间产物。
- **可移植集成。** Claude Code 插件、面向 Codex 的 Agent Plugins 包，以及适用于其他宿主的本地 stdio MCP。
- **可选 Desktop QA 交接。** 将 GUI 测试交给已授权的 Desktop 会话，由服务器等待并发送终态事件，无需模型轮询。需要外部队列后端，不是自主 GUI 启动器。[配置与限制](docs/guide.zh-CN.md#desktop-session-qa-handoff)。
- **共享任务与可选自主执行。** [双方确认同一版本的计划，按文件拆分、交叉验收并最终集成](docs/guide.zh-CN.md#shared-work)；只有操作者明确授权后，本地控制器才可在客户端断开后继续运行。
- **可选择来源的快照审查。** [选择 worktree 或仅 staged，先独立判断再比较作者方案](docs/guide.zh-CN.md#snapshot-reviews)，并[追踪问题的确认与修复验证](docs/guide.zh-CN.md#finding-lifecycle)。
- **可解释的执行。** [逐轮选择计算配置，分别查看实际模型、令牌与已知费用](docs/guide.zh-CN.md#execution-and-accounting)。
- **可靠接收。** [可选看门狗与有界轮询](docs/guide.zh-CN.md#polling-channels-and-webhooks)、[结果处理凭据](docs/guide.zh-CN.md#result-receipts)和[当前客户端诊断](docs/guide.zh-CN.md#live-diagnostics)明确区分投递、处理与验证。
- **可选 Jev 辅助。** 报告审计、候选建议、影子模型路由及可恢复的上下文／工具／输出聚焦；需明确批准导出，不自动验收或切换模型。[功能状态与配置](#jev)。

软件包不包含特定公司的规则或硬编码项目路径。

## 快速开始

### 1. 安装前置工具

需要 **macOS/Linux**，或使用 Linux 工具的 **WSL**，并确保 `uv` 和 OMP 位于 `PATH`。

使用 Homebrew：

```sh
brew install uv
brew install can1357/tap/omp
omp setup
```

在 OMP 设置中登录你自己的受支持提供商，并选择支持工具调用的模型。宿主智能体使用独立的登录。Linux／独立安装、API 密钥、OAuth 和本地模型的说明见[设置指南](docs/guide.zh-CN.md#install-omp-and-configure-a-provider)。

### 2. 为宿主安装插件

**Claude Code**

```sh
claude plugin marketplace add Flyozzzz/omp-tandem-public
claude plugin install omp-tandem@omp-tandem
```

**Codex CLI**

```sh
codex plugin marketplace add Flyozzzz/omp-tandem-public
codex plugin add omp-tandem@omp-tandem --json
```

从目标项目目录启动新会话。不要同时启用旧的独立 MCP 注册和插件。[仓库公开可访问](https://github.com/Flyozzzz/omp-tandem-public)，无需访问邀请。

Python 依赖会自动在私有缓存中准备。OMP 安装和提供商认证仍由用户明确完成。其他客户端可使用[标准 MCP 配置](docs/guide.zh-CN.md#other-mcp-clients)。

### 3. 检查当前项目的设置

在 Claude 中运行 `/omp-tandem:setup`，并要求**仅进行本地诊断**。确认 Tandem 绑定的是你的项目，而非插件或缓存目录，并检查运行环境和结果投递的前置条件。这不会调用模型，也不能证明提供商认证有效；单独的在线诊断是可选项，需要你的批准。

### 4. 审查准备提交的改动

先将要提交的改动暂存到 Git 索引，再使用 `/omp-tandem:tandem`，或直接用自然语言说明：

> 使用 OMP Tandem 审查我准备提交的改动，只检查暂存区（staged）。依据当前任务的需求和验收标准；如果缺少这些信息，请先问我。不要编辑文件。指出正确性风险并提供证据，说明还缺少哪些上下文。

智能体使用 `tandem_review_run`：保存的索引快照、一次独立只读评估，以及至多一次与单独提供的作者理由的比较。不编辑文件，也不运行提供的测试。缺少源代码上下文时，必须重新采集扩展快照，不能将实时文件加入旧审查。[审查详情](docs/guide.zh-CN.md#first-review)。

### 5. 需要共同实现时，创建共享任务

> 使用 `tandem_work` 创建共享任务。先记录目标、约束、上下文和验收标准，将独立模块分给 `claude` 和 `omp`，互为审查者，最后增加依赖所有模块的集成步骤。双方确认同一计划版本后，再领取步骤。先保持在线手动模式；不要批准自主执行、启动后台进程或自动应用结果。

`tandem_work` 是宿主与 OMP 共用的持久任务卡，不是普通对话或一次性审查的替代品。`claim` 只领取工作，不启动模型、不编辑文件；手动提交必须引用真实的完整 Git 提交哈希及证据。若要在关闭客户端后继续工作，需要用户另行批准并执行操作者 CLI 的有界授权与 `run`／`start`。在线唤醒通知不会启动已退出的客户端，机器关机时不会执行。完整的 JSON、授权、停止、异常恢复和显式应用命令见[共享任务指南](docs/guide.zh-CN.md#shared-work)。

## 两个入口

- [暂存审查](docs/guide.zh-CN.md#first-review)：独立评估保存的快照。
- [共享开发与操作者授权](docs/guide.zh-CN.md#shared-work)：计划、文件归属、精确提交和独立审查者。Claim/submit 要求绑定的 Git-root 已有 HEAD；任务 `cwd` 不能修复边界。无人值守启动需操作者明确授权。Shell 是任意执行能力，不是沙箱；报告不等于验收。
- [迁移与禁用的助手](docs/helper-compatibility.md)：迁移不会重启工作，也不会追认旧审查的独立性。

## 精简状态与恢复

参见[精简视图、运行身份与恢复](docs/guide.zh-CN.md#compact-contracts)、[操作者解除阻塞](docs/guide.zh-CN.md#operator-unblock)。提示与通知不授予权限；解除阻塞不会恢复或授权工作。验收、应用和发布是各自独立的决定。

最新已发布版本为 **[3.21.2](https://github.com/Flyozzzz/omp-tandem-public/releases/tag/v3.21.2)**。固定版本的 OMP 升级到 19.4.0。

**3.21.2 新增：**固定版本由 OMP 18.18.3 升级到 19.4.0（SDK `b28a3d93`，macOS arm64/x64 与 Linux x64 的官方 SHA-256）。19.4.0 修复了历史中含图片或先前压缩结果时的 OpenAI 远程压缩，以及远程压缩后从 OpenAI 切换模型的问题。聚焦（focus）工具发现仍仅限 OMP 18.1.13 和 18.18.3，因为 19.1.0 移除了它依赖的 `xd://` 路径；在 19.x 上所有宿主工具保持必需。`scripts/verify_omp.py` 现在会在这类运行时上断言该回退行为，并已在 macOS 与 Linux 上通过真实的 19.4.0 二进制。

**此前，3.21.1：**OMP 可以在提供方一侧压缩长对话，并以动作为 `remote` 的 `auto_compaction_start` 事件报告。固定版本的 OMP RPC SDK 只接受 `context-full`、`handoff`、`shake` 和 `snapcompact`，遇到新值会抛出 `RpcError`，工作进程在压缩写入后立即退出，工作丢失，持有的 `tandem_work` 步骤进入 `recovery_required`。SDK 固定版本升级到 OMP 18.18.3，其协议接受 `remote`；回归测试现在会拒绝任何不支持它的固定版本。已因此失败的任务按常规操作者流程恢复（`pause`、`reconcile --resolution retry --confirm-stopped`、`resume`）。


**3.21.0 新增：**记录在阻塞上的回答现在会送达下一次实现尝试。此前简报中根本没有阻塞，而 worker 读到的卡片只列出未解除的阻塞，于是操作者的答案被存下却在 worker 实际走过的每条路径上都不可见：在一张实测卡片中，连续三次尝试提出同一个问题并阻塞，花掉超过 4 美元却没有产出。`resolved_decisions` 在该尝试自身的计划修订范围内交付问题、答案、证据与回答者，并标注为记录而非许可；独立审查阶段仍然完全不会收到。心跳不再递增卡片的 CAS 修订，也不再写入历史事件，`revision_conflict` 因此不再是慢请求的常态，长时间有界等待也不再空醒。停在自己记录的问题上的尝试，即使操作者先行回答，也按协作式阻塞结算，而不是落入 `recovery_required`。`unblock` 的操作者模板带上了 CLI 必需的 `--operation-id`，且为推导而非随机，使分页读取不会让自己的游标失效。shell 授权拒绝会指明真正触发条件所对应的权限来源；通道状态不再读起来像是在证明唤醒覆盖；尝试停止由谁证实也被如实记录，而不是一律记为 supervisor。

**3.20.0 新增：**`tandem_review_run(action="start")` 接受 `request_file`——启动项目内存放同一个 `ReviewRequest`（JSON）的路径——以及必填的 `request_sha256`；契约由普通代码拼装，经过模型的只有这个定位符。在一次为期 21 小时的实测流水线中，该请求序列化为 102,598 个字符的工具入参，协调者为打印它两次分别花去 4 分 20 秒与 5 分 45 秒，而且把自己的需求裁到了字面的 `[cut: 20986 more characters]`，尽管该字段可接受 200,000 字符。传输不等于身份：物化后的请求、捕获与所有指纹都与内联形式一致，此后编辑该文件也不会改变已接受的运行。`blocked_on` 现在会投影独立阶段无法接受的澄清——存储的原文、`requested_paths`、`requested_material` 以及 `parse_status`——其核心与 `findings_counts` 不受响应压缩影响，于是 `partial` 不再读起来像一无所获，而会自己指明修复方式。与"结束时仍缺少上下文"的先前运行等价的捕获，会在任何评审者启动之前被拒绝；其他等价捕获则被允许，只报告 `prior_equivalent_run`——相同的字节并不是被缓存的结论。

**3.19.0 新增：**`WorkPlan.repository` 以相对启动项目根目录的目录指明卡片的 Git 工作树；`null` 表示启动根目录，也就是此前所有卡片的含义。在父目录中打开的会话可以把卡片放在其下的 checkout 中——例如 WBS 根目录下的 `_repos/main-pipeline`——而数据命名空间不变，仍由客户端启动项目绑定。文件归属、声明路径观察、手动 claim 固定的 HEAD、提交解析、评审捕获与 `apply --expected-head` 都随该选择而定。卡片开放时它通过常规的 propose／激活路径修改，并在首次 claim 或授权时被永久固定；锁不会解除，历史中有执行记录的旧卡片同样视为已锁定。本次发布只支持手动路径——认领、在那里提交、提交该哈希、由评审者接受、用操作者 CLI 应用；无人值守授权、managed 工作树、自动捕获、native 派发与团队执行都会被指名拒绝，而不是做一半。

**3.18.0 新增：**managed 授权一直用 `max_launches` 约束自身，但其他路径没有任何约束：新的任务 ID、未声明 `corrective` 链接的重新捕获、MCP 重启，都会从零开始。自动化账本为每个新准入的执行单元扣除一次准入——含捕获、独立阶段与可能比较的审查运行；native 任务；团队步骤；managed 尝试——授权用尽后拒绝下一次。开启必须显式给出有限的 `--max-admissions`，没有默认值：一个已测量项目一周用掉 81 次审查运行，写死任何数值都会在别处拒绝正当工作。用尽只阻止*新的*准入；已准入的工作会走完并保存结果。仅限操作者，通过 `work_daemon … budget`，worker 与 MCP 工具均无法触及。它约束的是插件入口，而非任意进程；由于默认关闭，它本身并不能阻止螺旋——它提供的是机制。

**3.17.0 新增：**`WorkPlan.project_context_id`。`TeamPlan` 早已支持固定上下文，共享计划此前不支持，实现者只能拿到自由文本 `context`。该 ID 必须已存在于本项目——没有 `latest` 解析，未知 ID 在 `create`／`propose` 阶段即被拒绝，早于任何工作被准入。独立快照审查永远不会获得该绑定，因为 `require_review_context_capture` 拒绝在独立阶段绑定产品上下文。未固定任何内容的计划，其已存储的操作 receipts 保持不变。

**3.16.0 新增：**讨论轮次早有上界（"after two rounds decide"），验证却没有，于是多做检查总显得免费、总显得更稳妥。协调者指令与 tandem 技能现在明确：声明的阶梯既是下限也是上限——发现本身不会扩展它，变异测试与模糊测试是针对具名风险的选择而非每个任务的例行公事，修正轮只重测发生变化的行为而非全部。审查运行及其摘要提供 `correction_round`，即已声明修正链的深度。只有已声明的链接才计入，因此未声明 `corrective` 的重新捕获会从 1 重新开始——轮次低不证明返工少，轮次高也不证明做了无用功。

**3.15.0 新增：**审查运行的 `comparison_requested`／`comparison_skipped` 字段，使"已请求但未执行的比较"不再表现为普通的单阶段成功；以及 `result.verification.plan_deviation`，它读取阶梯评估原本丢弃的既有检查记录，列出未纳入计划的执行与重复执行，并附实际记录的秒数。两者都是在行为不变前提下新增的字段：只报告，不拒绝。

3.13.0 引入了默认长时有界等待、服务器强制执行的无人作答澄清处理、操作员清理被遗弃的受管 worktree，以及可选的[整份需求协议](docs/guide.zh-CN.md#carry-a-whole-brief)。详见[变更日志](CHANGELOG.md)。更新仓库不会重启活跃工作或授予新权限。

**3.14.0 新增：**任务/审查的有界响应与完整 reader、专用只读协调槽位、共享工作的局部/全局验收证据覆盖、固定需求的持久决策、只读恢复收件箱，以及绑定原始来源的审查上下文建议。参见 [reader、收件箱与槽位](docs/guide.zh-CN.md#compact-contracts)、[工作覆盖](docs/guide.zh-CN.md#work-acceptance-coverage)、[决策流程](docs/guide.zh-CN.md#carry-a-whole-brief)。升级到状态 schema 2 前，先停止不兼容的 MCP 进程并备份。更新文件不会替换运行中的服务、重启工作或授予权限；旧兼容性报告仍是历史证据。

<a id="team-mode"></a>
## 团队模式

让协调者把开发、研究或审查拆分为团队计划。`tandem_team` 支持 2–16 个步骤，
并要求最终整合步骤。自 3.14.0 起提供三个普通执行槽，第四个保留给明确的只读协调。
文件所有权冲突排队，保留部分结果，
取消涵盖正在运行和等待的工作；未知执行不会重放。工作位于当前项目，不是 OS 沙箱。
已分配的工作者不再等待其他步骤的模型选择。只读研究的最终 `think` 步骤可显式使用
`dependency_policy="reported_evidence"` 汇总结构化部分证据，但整体仍保持 `partial`。
开发依赖仍要求成功。状态响应有严格大小上限，完整数据可无损分页读取。

执行模型池**仅包含 OMP 返回的可用 `openai-codex` 订阅模型**。
排除 OpenRouter、普通 OpenAI API 及其他提供商。MCP 环境存在
`OPENROUTER_API_KEY` 时，Jev 自动辅助角色和模型选择；该密钥用于 Jev，
而非执行模型。每个步骤分配模型及其支持的 `thinking` 级别，显式指定优先。
没有 Jev 或选择不确定时，协调者与 OMP 伙伴讨论后提交同一池内的模型/推理级别组合。

全局关闭：`--jev off` / `OMP_TANDEM_JEV=off`。单个团队可设置
`plan.model_selection="coordinator"`，不向 Jev 导出摘要。自动分类只发送
声明的目标、步骤标题及公开模型信息，不读取源代码、契约上下文或历史。
[协议与示例](docs/guide.zh-CN.md#team-mode)。

<a id="jev"></a>
## Jev：建议与影子模型路由

Jev 是可选的结构化决策模型，不替代实际执行任务的模型。
**候选建议、shadow-routing 与 focus 自 3.12.0 起提供，3.11.0 及更早版本不含。**
请通过 `tandem_scope` 检查实际加载 runtime 的能力。

| 功能 | 用途 | 可用状态 |
|---|---|---|
| `tandem_audit` | 查找验收条件与报告证据之间的缺口 | 3.11.0 及更新版本 |
| `tandem_recommend` | 在创建任务前，从明确提供的列表建议一个技能或审查方向 | 3.12.0 及更新版本 |
| `execution.routing` | 将任务启动时的模型建议与保持不变的实际模型对照 | 3.12.0 及更新版本，**仅影子模式** |
| `execution.focus` | 排序可选上下文、按需加载已获准的原生工具 schema、读取精确聚焦片段 | 3.12.0 及更新版本 |

审计与推荐支持无密钥精确预览。存在 OpenRouter 密钥时自动启用推荐，除非明确关闭；
`--jev-recommend` 仍可显式启用。报告审计仍需 `--jev-audit`。
推荐发送仍需获批预览的匹配哈希；建议与置信度不是验证，也不授予权限。

**影子模型路由流程：**

1. 操作者在策略文件中指定两个或三个精确模型，通过
   `--jev-routing-policy PATH` 或 `OMP_TANDEM_JEV_ROUTING_POLICY` 加载。
2. 策略与任务的 `execution.routing` 分别批准导出简短摘要；
   不从完整提示、文件或历史自动生成摘要。
3. 代码检查目录、能力、声明的上下文/输出估计和可选的估计费用上限。
   独立元数据进程将目录停滞与任务执行通道隔离。
4. Jev 可以建议一个合格模型、`none` 或 `unclear`。实际模型保持不变；
   `tandem_result.execution.routing` 显示建议、原因、路由耗时及单独的 Jev 用量。

显式模型选择、续接、快照审查和受管尝试均绕过路由。
它不改变 thinking、工具、角色、grant 或验收。普通路由故障保留原选择；
不确定的发送不会重放。缺少 `OPENROUTER_API_KEY` 会明确记录为绕过原因。

**上下文／工具／输出聚焦** 需要 `--jev-focus-policy PATH`、获准的数据类别与当前
任务明确提供的 `execution.focus` 导出同意。必需上下文和权限保持不变，原文仍可读取。
聚焦 reader 返回精确但非完整的原文片段，不生成摘要；不压缩原生历史，也不选择外部
宿主的任意工具。

本地 RPC/HTTP 与真实固定版本 OMP 检查覆盖已实现的边界。小规模真实 Jev 合成场景
已通过，但**一般准确率、速度提升及费用节省尚未证实**。按需加载 schema 可能缩小首个
请求，却增加完整交互量。参见[审计说明](docs/guide.zh-CN.md#mcp-tools)、
[候选建议](docs/guide.md#optional-jev-candidate-recommendation-unreleased)、
[影子路由](docs/guide.md#task-start-shadow-model-routing-unreleased)和
[focus 配置与测量](docs/guide.md#optional-jev-context-tools-and-output-focus-unreleased)。

## 计划变更与仓库交接

参见[计划转换](docs/guide.zh-CN.md#plan-transitions)：停止证据、保存 checkpoint、捕获失败确认和重新授权；[仓库交接](docs/guide.zh-CN.md#repository-handover)：边界诊断、显式关闭与来源记录命令。

只有操作者执行转换与操作者恢复。Supervisor teardown 证明进程停止，不证明没有外部副作用。不要重放不确定的副作用。跨作用域链接不转移访问权、共识、grant 或验收；必须在结果所属作用域审查精确提交，再显式应用。

## 工作原理

```mermaid
flowchart LR
    A[Coding agent] <-->|MCP stdio| T[OMP Tandem]
    T <-->|official omp_rpc| O[Oh My Pi]
    O <--> M[Your configured model]
    T <--> D[(Project data)]
```

| 模式 | 用途 | 项目访问 |
|---|---|---|
| `think` | 根据已提供上下文进行咨询和推理 | 无项目或 shell 工具；保留协作工具 |
| `analyze` | 调查和审查 | 读取、搜索、网页搜索；无编辑或 shell |
| `work` | 经明确授权的实现 | 编辑、写入、shell 及相关工具；**不是沙箱** |

新任务创建独立对话。后续轮次保留 OMP 原生历史，但替换当前目标。问题和中间产物让不确定性保持可见，而不是把缺少信息当作成功。

## 证据，而非承诺

在我们的[真实审查案例](docs/case-study.md)中，首次尝试因缺少上下文而受阻，**墙钟耗时 80.558 秒**。扩展上下文后的审查发现了真实的截止时间／取消缺陷，但在 **300 秒总预算**下，直到**墙钟耗时 331.723 秒**才以超时结束。针对性复查在**墙钟耗时 186.127 秒**后完成，却又指出了另一项**共享 SQLite 快照发布锁风险**；该风险在那次运行中尚未得到运行时验证。完成不等于没有缺陷，案例保留了失败和剩余的不确定性。

发布锁风险随后已被复现并在发布前修复；案例将通过的运行时验证与原始静态报告分开记录。

[兼容性检查](docs/compatibility.md)在 CI 中使用固定版本的真实 OMP 二进制及 RPC SDK，配合确定性的 **localhost 提供商**，无需付费账户。证据仅适用于实际测试的精确组合，不代表支持宽泛版本范围或所有提供商。[基准文档](docs/benchmark.md)仅提供比较实验协议：**没有比较结果，也不声称 Tandem 更优**。

## 重要边界

- 项目数据绑定到**客户端提供的可信工作区信息**，而不是模型在任务中传入的 `cwd`。其他项目的 ID 不会开放其历史。
- 软件包**不会对具有你操作系统权限的进程实施文件系统沙箱**。宿主的 shell 沙箱设置不会自动限制外部 OMP 进程。
- 报告是智能体的声明，而非独立验收。`completed` 不代表已证明 `success`。
- Claude 钩子提供前置工具诊断和可选的有界看门狗；不会安装工具、读取凭据、批准权限、启动任务或返回任务答案。
- 轮询不依赖 Channels 或钩子。推送确认本身不足以无限等待事件；只有当前有效的独立看门狗已就绪时才使用 `await_event`，否则使用有界等待。
- 本地存储不等于离线推理：已配置的提供商会收到任务上下文。

报告漏洞前请阅读[安全政策](SECURITY.md)。不要在 issues 或 pull requests 中包含凭据、私有对话或运行时数据库。

## 文档

| 主题 | 参考 |
|---|---|
| 安装、提供商和客户端 | [完整指南](docs/guide.zh-CN.md) |
| 用一条简短命令启动 Claude 和 Webhook | [设置 `claude-tandem`](docs/guide.zh-CN.md#one-command-launch) |
| 任务、模式、结果、问题和产物 | [任务流程](docs/guide.zh-CN.md#tasks-and-execution-modes) |
| 共享计划、交叉验收与自主控制器 | [共享任务与自主执行](docs/guide.zh-CN.md#shared-work) |
| 产品规则和决策 | [产品知识](docs/guide.zh-CN.md#product-knowledge-and-decisions) |
| 工作区隔离和显式共享 | [项目隔离](docs/guide.zh-CN.md#project-isolation) |
| 全部 MCP 工具和限制 | [API 参考](docs/guide.zh-CN.md#mcp-tools) |
| Jev 审计、候选建议与影子模型路由 | [Jev 与路由](#jev) |
| 本地数据升级和迁移 | [升级与旧历史](docs/guide.zh-CN.md#upgrades-and-legacy-history) |
| Claude Channels、Webhook 协议和受管部署 | [Channels 参考](docs/channels.md) |
| 开发与贡献 | [贡献指南](CONTRIBUTING.md) |

完整指南还提供[英文](docs/guide.md)和[俄文](docs/guide.ru.md)版本。

## 开发

```sh
uv sync --frozen --group dev
uv run pytest -q
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv build --wheel
```

`pytest` 是明确声明的开发依赖；`uv` 会将项目包和 `omp_rpc` 安装到同一环境。测试使用临时存储和本地故障模拟 peer，不需要提供商凭据。CI 在 Linux 和 macOS 上执行 pytest、Ruff、wheel 构建及分发校验。

本仓库从经过审查的早期私有开发快照开始。**3.x** 系列延续版本顺序，但不导入旧 Git 历史。“Legacy history”指本地 OMP 对话数据，而不是隐藏的 Git 提交。

## 许可证

[MIT](LICENSE)，copyright (c) 2026 Flyozzzz。允许商业使用、修改和再分发，但必须保留版权及许可声明。软件按**原样**提供，不附带担保。依赖项保留各自的许可证。
