# OMP Tandem — 完整指南

[项目首页](../README.zh-CN.md)

[English](guide.md) · [Русский](guide.ru.md) · **简体中文**

**为你的编程智能体配备一位独立的 AI 协作者：通过 Oh My Pi 共同咨询、设计、实现和审查。**

OMP Tandem 将本地 MCP 桥接服务打包为 Claude Code 插件，以及供 Codex 和兼容宿主使用的可移植 Agent Plugins 软件包。其他本地 MCP 客户端无需支持插件，也可以使用同一个服务器。

**软件包 3.21.0** · [MIT 许可证](../LICENSE) · [发布版本](https://github.com/Flyozzzz/omp-tandem-public/releases) · [Channels 与 Webhook（英文）](channels.md) · [Oh My Pi](https://github.com/can1357/oh-my-pi)

本项目不内置针对特定公司、代码仓库或产品的规则。需要产品知识时，由你提供。项目隔离是一种通用的数据边界，而不是硬编码的项目绑定。

本仓库从经过审查的早期私有开发快照开始，版本号延续原有开发顺序。“Legacy history”指本地 OMP 对话数据的迁移，并非导入旧的 Git 提交。本仓库不包含旧 Git 历史。

[参与贡献](../CONTRIBUTING.md) · [安全政策](../SECURITY.md) · [持续集成](https://github.com/Flyozzzz/omp-tandem-public/actions)

> OMP Tandem 使用官方 `omp_rpc` Python 客户端启动真正的 `omp --mode rpc` 进程，不会用直接调用 OpenAI API 的方式取代 OMP。请在 OMP 中配置受支持的提供商；宿主编程智能体使用自己独立的身份验证。本地存储不等于离线推理：任务上下文会发送给已配置的模型提供商。

<a id="contents"></a>
## 目录

- [功能概览](#what-it-does)
- [架构](#architecture)
- [前置要求](#requirements)
- [安装 OMP 并配置提供商](#install-omp-and-configure-a-provider)
- [安装插件](#install-the-plugin)
- [首次使用：配置后审查暂存变更](#first-review)
- [其他 MCP 客户端](#other-mcp-clients)
- [自动准备运行环境](#automatic-runtime-preparation)
- [钩子与技能](#hooks-and-skills)
- [与协作者共同工作](#working-with-a-peer)
- [共享任务与自主执行](#shared-work)
- [精简上下文、启动前检查与新会话](#context-efficient-work)
- [任务与执行模式](#tasks-and-execution-modes)
- [执行配置与用量](#execution-and-accounting)
- [不可变快照审查](#snapshot-reviews)
- [高层只读审查场景](#review-run)
- [补充未变更的上下文](#review-context)
- [问题生命周期](#finding-lifecycle)
- [产品知识与决策](#product-knowledge-and-decisions)
- [项目隔离](#project-isolation)
- [显式共享上下文](#explicit-context-sharing)
- [MCP 工具](#mcp-tools)
- [结果、问题与产物](#results-questions-and-artifacts)
- [把整份需求做到底，不在每个问题前停下](#carry-a-whole-brief)
- [结果处理凭据](#result-receipts)
- [当前客户端与在线诊断](#live-diagnostics)
- [轮询、Channels 与 Webhook](#polling-channels-and-webhooks)
- [配置与限制](#configuration-and-limits)
- [升级与旧版历史记录](#upgrades-and-legacy-history)
- [安全性与局限](#security-and-limitations)
- [故障排查](#troubleshooting)
- [仓库结构](#repository-layout)
- [开发与验证](#development-and-verification)
- [真实 OMP 兼容性证据](#real-omp-compatibility)
- [比较基准准备与发布案例](#benchmark-and-case)
- [分发与许可](#distribution-and-licensing)

<a id="what-it-does"></a>
## 功能概览

第二个智能体不仅在实现之后有用，在动手之前同样有价值。OMP 可以质疑假设、比较替代方案、负责独立的实现部分，或依据产品需求审查变更。协调者不会天然正确，协作者也一样。

| 能力 | 用途 |
|---|---|
| 双向协作 | 咨询、独立推理、设计、实现与审查 |
| 异步任务 | 启动工作后，继续处理互补的任务 |
| 原生对话历史 | 继续已有的 OMP 对话，而不是悄悄开启另一个会话 |
| 每轮目标 | 替换当前目标，而不是重复之前的整轮审计 |
| 结构化契约 | 指定约束、文件归属、上下文和验收标准 |
| 共享任务卡 | 双方确认同一计划版本、依赖图、精确文件归属和独立验收 |
| 可选自主控制器 | 操作者明确授权后，在客户端断开时按预算继续执行；不确定的执行不自动重放 |
| 不可变审查包 | 固定需求、代码字节和证据，先独立判断，再比较作者方案 |
| 有界审查场景 | 一次启动捕获快照，独立审查后按条件比较一次；统一读取、回复和取消 |
| 问题生命周期 | 稳定编号与只追加历史，分开记录问题有效性和修复状态 |
| 执行配置与用量 | 按轮选择计算强度，显示请求／生效／实际设置和未知费用 |
| 带版本的产品快照 | 保存有来源的规则、示例，以及已接受或已否决的决策 |
| 带截止时间的问题 | 向协调者提问，而不是自行编造尚未确定的决策 |
| 不可变产物 | 通过带版本的 ID 和 SHA-256 摘要共享报告与证据 |
| 暂定结果 | 即使缺少最终报告，也能找回有用的材料 |
| 成组等待 | 等待任意选定任务完成或提出问题 |
| 项目隔离 | 分离任务、历史记录、产物、产品和事件的存储 |
| 显式上下文传递 | 仅共享选定的快照及其引用的证据 |
| 可选推送投递 | Claude Code Channels 与受保护的 localhost Webhook |
| 有界看门狗与接收凭据 | 独立唤醒失败时回退轮询；领取终态结果后才处理副作用 |
| 当前客户端诊断 | 默认本地检查；仅经用户明确要求才执行可能付费的在线检查 |
| 仅复制式迁移 | 保留旧结果和原生会话，不删除原始数据 |

<a id="architecture"></a>
## 架构

```mermaid
flowchart LR
    U[User] --> A[Coding agent]
    P[Plugin or manual MCP configuration] --> B[Isolated bootstrap]
    A <-->|MCP stdio| S[OMP Tandem server]
    B --> S
    S <-->|official omp_rpc| O[Oh My Pi RPC process]
    O <--> M[Model configured in OMP]
    S <--> D[(Project SQLite store)]
    O <--> H[Project native sessions]
    E[Local CI or script] -->|optional webhook| S
    S -. confirmed Claude Channel .-> A
```

1. 宿主加载插件，或启动已配置的 stdio 命令。
2. 引导程序在插件代码目录之外准备一个依赖版本锁定、以非可编辑方式安装的 Python 环境。
3. MCP 服务器在打开项目数据之前，先从客户端获取可信工作区。它绝不会使用模型提供的任务 `cwd` 来选择命名空间。
4. 任务获取一个共享工作进程槽位，然后携带当前目标、持久策略和可选的产品快照启动 OMP 进程。
5. OMP 可以通过宿主工具提问、发布证据并提交结构化最终报告。
6. 协调者阅读实际回答，并独立评估重要断言。

完成判定依赖请求确认和终止性的 `agent_end` 事件，而不是扫描保留的事件历史来寻找请求的起始位置。

<a id="requirements"></a>
## 前置要求

- **macOS 或 Linux**，或使用 Linux 内安装工具的 **WSL**。桥接服务使用 POSIX 锁，不支持原生 Windows。
- `PATH` 中可用的 **[uv](https://docs.astral.sh/uv/getting-started/installation/)**。它负责选择或下载 Python 3.12+，并准备依赖。
- `PATH` 中可用的 **[Oh My Pi](https://github.com/can1357/oh-my-pi)**，且已配置受支持的提供商和模型。
- 已配置的宿主，例如 **[Claude Code](https://code.claude.com/docs/en/quickstart)** 或 **[Codex CLI](https://developers.openai.com/codex/cli)**。
- 能够联网以首次下载依赖，并访问所选的远程模型提供商。

安装插件会自动注册随包提供的 MCP 服务器，但**不会**静默安装 OMP、为提供商进行身份验证、复制凭据或绕过组织策略。`uv` 和 OMP 需要你安装一次；Python 应用依赖会自动准备。

| 宿主 | 集成方式 | 工作区来源 |
|---|---|---|
| Claude Code | 原生插件或手动配置 stdio MCP | `CLAUDE_PROJECT_DIR`；也支持操作者显式覆盖 |
| Codex CLI | 可移植 Agent Plugins 软件包或手动配置 stdio MCP | 客户端生成的 `codex/sandbox-state-meta.sandboxCwd` 请求元数据；Codex 0.145.0 支持此机制 |
| Codex IDE 集成 | 在支持的界面中手动配置 MCP；插件可用性因具体界面而异 | 客户端发出元数据时，使用相同的客户端元数据机制 |
| 其他本地 MCP 宿主 | 手动 stdio 配置；若宿主支持，也可使用可移植插件 | 一个无歧义的客户端根目录，或由操作者显式指定项目根目录；也支持普通非插件启动时的 cwd |
| 纯网页 ChatGPT／移动端 | 安装软件包不会部署本地进程 | 需要合适的本地执行宿主，或另行设计远程集成 |

从 GitHub 添加到本地的插件市场，不等于已获准进入厂商的公共插件目录。尤其是，本地 stdio 服务器并不会自动成为公共 HTTPS MCP 服务。

<a id="install-omp-and-configure-a-provider"></a>
## 安装 OMP 并配置提供商

<a id="install-the-prerequisites"></a>
### 安装前置工具

在使用 Homebrew 的机器上：

```sh
brew install uv
brew install can1357/tap/omp
```

macOS/Linux 官方独立安装脚本：

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://omp.sh/install | sh
```

这些命令会执行来自官方分发端点的脚本。如果组织有相关要求，请先审阅脚本，或使用获准的包管理器。OMP Tandem 不会从钩子中执行这些命令。

如果你已在使用受支持版本的 Bun，OMP 还提供以下安装方式：

```sh
bun install -g @oh-my-pi/pi-coding-agent
```

平台细节和 Bun 要求请参阅[最新 OMP 安装说明](https://github.com/can1357/oh-my-pi#install)。如果安装程序修改了 `PATH`，请重新打开终端。

<a id="configure-your-own-provider"></a>
### 配置你自己的提供商

启动 OMP 的配置流程：

```sh
omp setup
```

或者打开一个 OMP 会话：

```sh
omp
```

在 OMP 中，使用 `/login` 完成受支持的账号身份验证，使用 `/model` 选择默认模型。对于使用 API 密钥的提供商，请遵循 OMP 针对该提供商的配置或环境变量说明。不要将密钥放入插件清单、产品快照、代码仓库或聊天示例中。

OMP 支持多个托管提供商，以及本地／兼容 OpenAI 的后端。请选择支持工具调用工作流、且能遵循所需报告契约的模型。“任意提供商”是指 OMP 支持的提供商，不代表保证任意模型都能可靠完成智能体任务。

对于自定义后端，使用 OMP 的 `~/.omp/agent/models.yml` 配置，并通过 `omp setup` 或 `/model` 选择该提供商／模型。参阅[提供商参考文档](https://omp.sh/docs/providers)。除非显式覆盖，否则桥接服务继承 OMP 的模型选择。

配置完成后，先按[首次使用流程](#first-review)进行本地诊断；只有你明确同意时，才发出无害的在线请求验证提供商访问，可能产生费用。仅找到可执行文件不能验证身份认证。配置 OMP 不会让你自动登录 Claude Code 或 Codex。

<a id="install-the-plugin"></a>
## 安装插件

这是[公开仓库](https://github.com/Flyozzzz/omp-tandem-public)，安装不需要访问邀请。客户端和组织的插件信任、网络及权限策略仍然适用。

<a id="claude-code"></a>
### Claude Code

```sh
claude plugin marketplace add Flyozzzz/omp-tandem-public
claude plugin install omp-tandem@omp-tandem
```

从目标项目目录启动一个新的 Claude 会话。如果客户端要求执行 `/reload-plugins`，请等正在进行的委派工作结束后再按要求操作。

首次使用先运行 `/omp-tandem:setup`，再按[首次使用流程](#first-review)检查当前项目和本地运行时。无需先学习每个底层工具。

共享工作流技能可通过 `/omp-tandem:tandem` 使用；配置技能为 `/omp-tandem:setup`。客户端显示的 MCP 工具名称包含插件前缀，但工具后缀始终为 `tandem_*`。

<a id="codex-cli"></a>
### Codex CLI

```sh
codex plugin marketplace add Flyozzzz/omp-tandem-public
codex plugin add omp-tandem@omp-tandem --json
```

在目标项目中启动一个新的 Codex 会话。使用 `/plugins` 检查安装情况，运行 `/omp-tandem:setup`（或要求客户端使用 setup 技能），再按[首次使用流程](#first-review)进行本地诊断。委派前确认 `tandem_scope` 绑定的项目。

Codex 对非受管钩子要求显式信任审查；使用 `/hooks` 检查这些钩子。MCP 服务器无需可选的诊断钩子也能工作，因此不需要绕过钩子信任机制。

<a id="local-development-or-a-checked-out-copy"></a>
### 本地开发或已检出的副本

```sh
TANDEM_ROOT=/absolute/path/to/omp-tandem
claude plugin marketplace add "$TANDEM_ROOT"
codex plugin marketplace add "$TANDEM_ROOT"
```

添加本地市场后，通过相应客户端安装插件。两个市场目录都指向自包含的仓库根目录。不要引用插件目录之外的文件：宿主可能会将插件复制到带版本的缓存中。

**避免重复注册。** 如果已经安装独立 MCP，请先完成其任务，并在切换到插件前显式删除或禁用旧注册。配置辅助程序不会静默覆盖现有条目。在 Codex 中，手动注册的服务器可能优先于插件服务器。

<a id="first-review"></a>
## 首次使用：配置后审查暂存变更

推荐顺序：**安装插件 → `/omp-tandem:setup` → 本地诊断 → 自愿在线检查 → 只读审查暂存变更**。不需要先了解所有 MCP 工具：

1. 在目标项目中打开已加载插件的新会话，运行 `/omp-tandem:setup`。它指导你检查前置工具、准备依赖和配置自己的 OMP 提供商，不静默安装 OMP 或复制凭据。
2. 要求智能体确认绑定项目，并调用 `tandem_diagnose`，例如 `{"expected_project":"/absolute/project"}`。这是默认的本地检查，不调用模型；路径应换成实际项目。
3. **只有明确同意可能付费的在线检查时**，才要求 `tandem_diagnose(live=true)`。它验证当前客户端的实际提供商请求；继续等待同一 `task_id`，不要重复启动。参数与边界见[在线诊断](#live-diagnostics)。
4. 暂存你真正希望审查的变更，然后可以直接说：

   > 用 OMP Tandem 只读审查当前已暂存的变更。原始需求是：〈填写需求〉。使用 `tandem_review_run`，先独立判断；若我提供了作者方案，独立成功后只比较一次。必要的未改动调用方和测试通过 `context_paths` 从索引捕获。不要编辑、运行 shell／测试或自动应用建议；阅读完整回答，说明发现、未决问题、快照适用性和仅 OMP 工作轮次的用量。

没有已选变更时，场景返回 `no_changes`，不会为上下文文件单独调用模型。审查并不隐含修复授权；下一步由协调者依据原始需求和实际证据决定。可复制的 API 参数见[高层审查场景](#review-run)，首次使用不必手动编排独立与比较任务。

<a id="other-mcp-clients"></a>
## 其他 MCP 客户端

插件支持不是必需的。可以使用同一个启动器配置本地 stdio MCP 服务器。请将路径替换为软件包真实的绝对路径：

```json
{
  "mcpServers": {
    "omp-tandem": {
      "command": "uv",
      "args": [
        "run", "--no-project", "--python", ">=3.12",
        "python", "-I", "/absolute/path/to/omp-tandem/server.py"
      ]
    }
  }
}
```

宿主必须提供可信的工作区。如果无法提供，请在**该项目的客户端配置中**，向服务器参数添加 `--project-root` 和目标项目的绝对路径，而不是将其硬编码到多个无关项目共用的一份全局配置中。

独立辅助程序可以准备运行环境，并返回准确的配置方案，而不修改客户端设置：

```sh
uv run --no-project --python '>=3.12' python -I \
  "$TANDEM_ROOT/scripts/install.py" --client none --json
```

如需独立注册，选择 `--client claude` 或 `--client codex`。Claude 支持 `--scope user` 和 `--scope local`；辅助程序的 Codex 注册仅支持用户作用域。操作者可以显式维护项目本地的 Codex TOML 配置。使用 `--check` 仅检查前置条件，或使用 `--no-register` 只准备环境而不注册。

客户端配置格式和审批控制各不相同。支持标准 MCP 并不意味着支持 Claude Channels、插件技能、钩子，或能够在纯网页客户端中运行本地进程。

<a id="automatic-runtime-preparation"></a>
## 自动准备运行环境

标准启动器使用隔离模式的 Python：

```sh
uv run --no-project --python '>=3.12' python -I "$TANDEM_ROOT/server.py"
```

`--no-project` 防止将宿主项目的 Python 配置作为启动环境。`-I` 防止 cwd/PYTHONPATH 中的模块替换引导程序或运行时导入的模块；它**不是**操作系统沙箱。实际工作目录和提供商环境仍可供启动的应用使用。

首次使用时，引导程序会：

1. 根据源码／资源字节、依赖／构建元数据、相关忽略文件和所选解释器计算环境标识。
2. 获取该标识对应的锁，防止并发启动发布不完整的环境。
3. 在全新的私有环境代次中安装冻结依赖，并以非可编辑方式安装软件包。
4. 检查准备好的解释器能否导入运行时。
5. 仅在成功后原子地发布就绪标记。
6. 执行 `python -I -m omp_tandem`，将 MCP stdout 专用于协议通信。

准备失败不会将环境标记为就绪。新建或修复的环境代次不会覆盖仍在运行的旧环境。依赖日志写入 stderr。

缓存位于 `PLUGIN_DATA` 或 `CLAUDE_PLUGIN_DATA` 下；未设置时则位于 `~/.cache/omp-tandem/runtimes`。缓存与项目历史分开存放。客户端卸载插件时可能删除插件依赖数据；默认项目状态目录不存放在那里。

实用命令：

```sh
uv run --no-project --python '>=3.12' python -I "$TANDEM_ROOT/server.py" --doctor
uv run --no-project --python '>=3.12' python -I "$TANDEM_ROOT/server.py" --prepare
```

`--doctor` 是本地检查，不会安装应用依赖、读取凭据或验证提供商登录；它会指向当前 MCP 客户端的[在线诊断](#live-diagnostics)。独立 CLI 进程不能证明当前客户端已收到推送。外层 `uv` 调用仍可能下载 Python。`--prepare` 执行实际安装，并以 JSON 返回解释器路径。

首次下载可能超过客户端的启动超时。可以预热环境，或在解决配置错误后重新连接；不要把“MCP 已配置”误认为工作进程已经就绪。在客户端外手动准备环境可能使用不同缓存：为某个客户端的插件运行环境预热时，应使用该客户端提供的同一数据目录。

<a id="hooks-and-skills"></a>
## 钩子与技能

Claude 插件提供轻量前置工具诊断，以及可选的独立看门狗：

- `SessionStart` 检查 `PATH` 中的 `uv`／`omp`，缺失时给出简短指引，并初始化看门狗会话身份。
- `PostToolUse` 通过 `asyncRewake` 启动有界看门狗，单次寿命最多 12 秒，钩子超时为 30 秒。它绑定会话、任务、代次和 MCP 进程实例，重复或旧实例的唤醒会失效。
- `SessionEnd` 使会话看门狗失效。没有权限审批钩子，也没有自动批准操作。
- 看门狗只发出控制信号，不启动任务、不返回答案、不读取凭据、不调用提供商，也不替用户安装工具。Claude 调试日志可能将用于唤醒的退出码 2 标作 hook error；这不等于 OMP 任务报错，应读取 `tandem_result` 的实际状态。

只有真实独立唤醒中收到的 `watchdog_token` 经确认，且当前看门狗仍存活并已就绪时，才允许 `await_event`。工具输出中声称设置了计时器，不是独立唤醒证明；通道的 `probe_token` 也不能代替看门狗证明。钩子缺失、禁用或不受支持时，核心 MCP 功能仍可通过有界轮询使用，但不能声称存在无人值守的事件唤醒。详见[投递与回退](#polling-channels-and-webhooks)。

共享技能提供：

- **`tandem`**：双向咨询／设计／实现／审查、有明确范围的委派、问题、报告与显式共享。
- **`setup`**：经用户同意安装前置工具、准备运行环境、配置提供商，以及针对不同客户端的连接指引。

<a id="working-with-a-peer"></a>
## 与协作者共同工作

对涉及行为或设计决策的开发，技能要求 **理解需求 → 独立判断 → 比较方案 → 明确计划 → 实现 → 交叉检查**。非平凡修改之前仍需独立判断，但规划深度应与不确定性和风险相称，而不是每次都展开完整架构讨论。

1. 明确真实需求、约束、用户已确认的事实和可观察的验收标准；不要再运行实验来确认用户已经报告的事实。
2. 先形成自己的初步判断，并让 OMP 从原始需求、事实和相关代码独立判断；暂不提供协调者的诊断和论据。
3. **局部、原因和修复方向已明确的工作：**简短的首次评估，随后一次简短比较与具体检查即可。**存在歧义或高风险的工作：**完整比较替代方案、取舍和证据。局部范围不等于省略独立判断。
4. 默认只做**首次独立判断 + 一次比较**，然后作出决定、执行能区分假设的实验，或向用户提出必要问题。不要为了达成一致自动增加轮次。记录所选方法、文件归属、修改顺序及验证方式，再实现并交叉检查。

只有不涉及实质设计／行为选择的机械修改，或范围和前提未变且用户已明确批准的计划，才可走简化流程；需说明例外及检查方式。目标明确或 diff 很小本身不是例外。不要让用户逐项批准普通技术细节。只读规划会话不能通过继续对话获得写权限：另开获准的 `work` 会话并传递已确定的计划。仅分析的请求不授权实现。

这些一般规划与停止规则是**技能／提示词中的协调策略，不是运行时的“计划批准”权限门**。它们不能自动证明宿主已完成规划，也不能批准写入。下文的共享任务另外通过代码要求双方确认同一计划版本，但计划共识仍不等于自主执行授权。快照阶段的访问限制和高层场景的最多两轮编排也由代码执行。

好的请求会拆分互补的工作，而不是重复劳动：

> 先向 OMP 提供原始任务、约束、事实和代码，不附上我的诊断或方案。阅读它独立形成的问题定义，然后在下一轮公开我的方案和论据，对比双方的判断。

> 将这次实现拆分到互不重叠的文件中。为其中一部分指定验收标准，并以 `work` 模式交给 OMP。整合变更，双方交叉检查重要行为。

> 依据固定版本的产品规则审查这次变更。如果某项安全改进破坏了必须支持的用户场景，请说明冲突并提出替代方案，而不是悄悄删除该场景。

> 继续同一个对话，但只讨论提出的修复方案。不要重复之前的整轮审计，也不要将旧的验收清单继承为新目标。

用户已确认的观察结果与协作者的假设不同。不要仅仅为了再次确认用户的观察而重跑已确认的实验；应调查新的断言或发生变化的代码。任何一方都不应只负责无条件认可另一方。

一般规划可使用 `tandem_start` 获取独立判断，再通过 `tandem_continue` 比较协调者方案；已有变更的只读快照审查优先使用[高层场景](#review-run)，无需手动串联工具。保留用户已确认的事实；若代码、历史或共享上下文已经暴露方案，应承认其影响，而不是声称盲审。重要前提变化时有意重新规划，不暗中扩大任务或开启循环审计。

<a id="shared-work"></a>
## 共享任务与自主执行

### 选择入口与项目边界

审查待提交的索引快照用 `tandem_review_run`：只读，不修改或执行 shell。两个智能体共同开发用 `tandem_work`：共同计划、文件归属和不同参与者验收。[助手兼容性](helper-compatibility.md)记录 `delegation.available=false` 及五个未满足门槛：子工具继承父限制、项目替换 scout、任务级设置快照、父用量独立核算、每次 spawn 额外模型调用。未发布 C–F 阶段或助手节省费用的承诺。

claim/submit 要求**绑定的项目根本身是已有 HEAD 提交的 Git 仓库**。从父目录启动可能出现 `Work execution requires a Git repository with an immutable HEAD commit`。请在正确仓库启动，或修正客户端的项目根绑定；任务 `cwd` 不会改变该边界。刻意新建的仓库需要先有初始提交才能执行。

`tandem_work(request: WorkCommand, wait_seconds=0)` 是宿主和 OMP 共用的入口。它保存一张项目内持久任务卡：目标、版本化计划、双方共识、步骤依赖、领取记录、阻塞、不可变提交和独立验收。原有 `tandem_start`／`tandem_continue` 对话以及只读 `tandem_review_run` 保持不变；共享任务不是把一次审查变成后台实现。

<a id="compact-contracts"></a>
### 精简契约、身份与关闭

**以下能力自 3.14.0 起可用。** 使用前检查已加载 runtime。旧兼容性报告仅证明其中记录的版本，不证明当前运行中的服务器。

任务/审查响应最多 16,384 字节 UTF-8 JSON，`details=true` 也受限。`readers[section]` 提供 `{tool,arguments}`；`truncated_fields`/`omitted_fields` 明示不完整内容。`tandem_read_result(target,identifier,section,offset_bytes=0,max_bytes=8192,expected_sha256=None)` 支持 task 的 `result|answer|report|contract` 和 review_run 的 `result|independent|comparison`。`answer` 是文本，其他节为规范 JSON。页面含 `encoding`、`format`、`sha256`、`total_bytes`、`offset_bytes`、`returned_bytes`、`content`、`next_offset_bytes`、`next_request`、`next_action`。同一工具的 `next_request`/`restart_request` 是直接关键字参数，不含 tool 包装；非零偏移必须附摘要。拼接全部内容后再解析 JSON。来源变化会返回 `status="digest_mismatch"`、无 content 和 `restart_request`；从头读，不混合版本。产物的 `offset`/`next_offset` 仍按 Unicode 字符计数，字节预算可能缩短页面。

协调者专用的 `tandem_overview(limit=20,cursor=None)` 是只读发现，不是等待或修复。按字节限制的页面（limit 最大 100）返回 `scope_id`、`participant`、`items`、`next_cursor`、`next_request`、`read_only=true`、`replay_authorized=false`。条目包含 `kind=task|team|review_run|review|work`、`id`、`status`、`category=pending_question|operator_required_recovery|active_work|ready_result`、`next_observation:{tool,arguments}`、`saved_evidence` 读取描述，以及必要的 question/recovery/revision。项目、参与者与阶段隔离不变。遵循精确描述；这是实时 keyset 游标，若需发现插入到前面的新条目，应从头读取。读取不会领取、取消、授权、reconcile 或恢复运行。

只读咨询显式使用 `mode="think", execution={"purpose":"coordination"}`。默认 `purpose="work"`，续接时**不继承**。共享状态基目录内跨进程/项目的内核租约池有三个普通槽位及一个保留协调槽。协调不能声明 owned_files、写入/shell，不能成为受管尝试或团队步骤，也不能使用 `tandem_work`；不增加权限。等待问题仍占普通槽。团队可接受 `max_parallel<=4`，实际最多运行三个普通轮次；`capacity` 显示 requested/effective parallelism，排队步骤显示 `queue_reason`。Preflight 只是观察，不预留；没有第五个槽或隐藏重试。

`tandem_review(action="prepare",request=...)` 返回 `context_candidates:[{path,reasons:[{kind,related_path}],source_identity}]`。原因包括 `import`、`reverse_importer`、`test_name_match`。Python AST 与 JS/TS 词法本地关系仅是提示，不证明语义完整性。`context_scan` 明示来源身份、文件/字节预算、遗漏、未解析关系及 limitations；`complete=false`、`semantic_completeness="not_established"`。当前上限为 128 个文件、合计 1 MiB、每文件 64 KiB、20 个候选及 unresolved 详情。索引/提交来源不会替换成实时字节；非 Git 仅扫描明确选中的文件。检查建议后，明确把所需路径加入新请求/快照；prepare 不自动扩权、纳入上下文或重新捕获。

协议拒绝给出 `code`、`fields`、`reasons`、`allowed_fix`、`retryable` 及可用时的 `next_request`。补充精确缺失标识/声明、重读陈旧状态或采用指定修复；提示与 retry 标志不是重放未知影响的许可。跨工具描述统一为 `{tool,arguments}`。新的 work-evidence/问题关闭语义要求 state schema 2 / work protocol `work-v3-evidence`；旧的 guarded binary 不应访问升级后的状态。刻意升级前先停止/检查进程并备份；迁移不恢复 grants 或重启工作。

展示参数与 `request` 同级：`view="summary"|"plan"|"step"|"full"`、`format="json"|"markdown"`、`limit`、`cursor`、`include_snapshots`。选择步骤时设置 `request.step_id`。默认 summary 不重复 Markdown；历史分页且默认不含快照。按返回的续页信息读取；游标绑定任务、修订、区段与可见性，`cursor_stale` 要求重新读取。`next_actions` 展示前提与标识，不授予权限，也不允许自动重试。CAS 和 `operation_id` 含义不变。

每个结果附带 `runtime_identity`：已加载包版本、安装来源、经过 `RECORD` 验证的构建、工作副本观察值及已注册 schema 摘要。editable 或无法验证的构建保持 `unknown`；更新工作副本不会更新运行中的服务。请求／有效／观察到的模型、手动／受管模式、grant 和披露来源分别记录，不暗中调用模型。

独立审查采用 `report` → 至多一次 `compare` → 精确 `accept`/`reject`；成功投递不等于裁决。比较前澄清返回 `clarification_requires_new_snapshot` 并关闭受影响阶段，不向模型传递作者文本。缺少的未改动文件必须以明确相对 `review_context_paths` 纳入新的已同意快照；禁止 glob、路径越界、解引用 symlink 或回退到实时文件。豁免绑定计划、提交、grant 与预期快照输入；历史保留但不授权新输入。手动披露协议不提供操作系统沙箱。

`recovery` 描述领取、阶段、提交、保存材料、允许操作及停止／reconcile 前提，不暴露凭据。`recovery_not_authorized` 等是条件码，不是重试指令。确认原进程停止后，操作者用已准备的 Python 显式授权一个宿主与席位：

```sh
python -m omp_tandem.work_daemon --project-root /project --state-dir /state successor ATTEMPT_ID --host HOST_OWNER --principal claude --note '仅根据已保存证据关闭报告'
```

该宿主用新修订和 operation ID 调用 `recover`，再记录同一有效领取的报告与精确裁决；不会重跑模型／测试，也不改变提交、阶段、有效期或 grants。外来、过期、已退役、legacy-unbound 或尚未确认停止的领取不能获得新权限；旧回执仍可作为历史读取。末尾 `(code=cyber_policy)` 分类为 `provider_policy_refusal`，普通文字提及代码不算；审查阶段拒绝使用原因码。行政关闭不是改写提示或绕过提供商拒绝。

`wake_acknowledgment` 对已观察任务／修订返回 `acknowledged`、`acknowledged_zero`（零计数）、带原因的 `deferred` 或 `not_attempted`。延迟确认不否定已读取状态，后续显式读取可确认保留的提示。迟到或重复通知不调度任务、不增加授权、不确认未来修订。

验收、应用与发布分开。无应用证据时为 `not_recorded`；`assess` 仅记录预期／观察 HEAD 和时间，不确定谁以何方式应用。显式 `apply --expected-head` 有单独回执。`show WORK_ID --format markdown` 生成工作报告；工具非 get 操作的 `format="markdown"` 是围栏 JSON。只对可证实关联的原生轮次去重计数，部分费用标为小计；Claude 和未归属费用仍未知。更小 JSON 不代表同比例提速或省钱。

原始失败、后续适用通过、投递和验收分别保留。相同 immutable-tree 证据仅在其余检查输入也相同时可复用，依赖提交元数据的命令或新 scope 不等价。`tests/test_review_runs.py` 曾出现一次 `TemporaryDirectory` 清理失败，重跑通过但原因仍未知。schema 兼容性只覆盖实际执行的 `openai-completions`，不覆盖所有 API；助手仍禁用。

### 先区分身份、共识与权限

- `claude` 和 `omp` 是**参与者席位**，不是模型自行声明的身份。普通宿主服务器默认使用 `claude`；OMP 原生协作工具使用 `omp`。受信任的独立同伴客户端可由操作者在 MCP 服务器启动参数中配置 `--work-participant omp`，绑定同一 `--project-root` 和 `--state-dir`。不要为凑齐共识让同一智能体冒充另一方。
- `WorkCommand` 不接受 `actor`、权限或任意尝试令牌字段。受管工作进程由服务器验证的私有令牌绑定到参与者、任务、步骤及实现／审查角色，不能越权领取其他步骤或为自己授权。
- 双方 `agree` 只确认**同一个 `plan_revision`**。在线手动模式下，`claim` 仅锁定可执行步骤；它不会创建执行进程、自动编辑或替用户运行测试。领取凭据由原 MCP／OMP 会话保留，之后的提交和审查必须通过该会话进行；断线重启不等于可重新领取。
- 自主执行另需用户明确批准并执行**操作者 shell CLI** 的 `authorize`。这不是模型可通过 MCP 批准的权限。没有授权时不默认产生后台执行或其模型费用；手动启动的模型调用仍可能收费。

### 创建计划：两个并行模块，一个最终集成

以下都是 `tandem_work` 的参数 JSON，不是已经运行的案例。请替换教学路径、需求和证据。示例展示 `plan` 的基础字段 `title`、`goal`、`constraints`、`context`、`acceptance`、`steps`；可选的 `acceptance_set`、`verification` 及步骤扩展字段参见当前工具 schema 和验收证据章节。不接受 schema 外的字段。`owned_files` 必须是项目内精确相对路径，不能使用目录通配、绝对路径或 `..`。

```json
{
  "request": {
    "action": "create",
    "expected_revision": 0,
    "operation_id": "csv-create-001",
    "plan": {
      "title": "CSV 导入与结果展示",
      "goal": "提供可观察、可交叉审查的 CSV 导入流程",
      "constraints": [
        "保持现有公开 API",
        "只修改各步骤声明的文件",
        "没有 shell 授权时不运行检查，并明确记录未执行"
      ],
      "context": "先约定模块接口：parse_csv(text) 返回记录列表；format_rows(rows) 返回显示文本。具体字段以项目需求为准。",
      "acceptance": [
        "最终提交同时包含两个模块及调用集成",
        "正常输入、空输入和错误输入的用户可见结果均有真实证据；未执行项明确列出"
      ],
      "steps": [
        {
          "id": "parse",
          "title": "解析模块",
          "goal": "实现 parse_csv(text) 并保留错误信息",
          "owner": "claude",
          "reviewer": "omp",
          "owned_files": ["src/csv_parser.py"],
          "depends_on": [],
          "acceptance": ["返回约定记录结构，错误输入的行为可追溯"]
        },
        {
          "id": "format",
          "title": "展示模块",
          "goal": "实现 format_rows(rows)",
          "owner": "omp",
          "reviewer": "claude",
          "owned_files": ["src/row_formatter.py"],
          "depends_on": [],
          "acceptance": ["正常记录与空记录的显示符合约定"]
        },
        {
          "id": "integrate",
          "title": "最终集成与全局验收",
          "goal": "组合两个已验收的模块，审查完整用户流程",
          "owner": "claude",
          "reviewer": "omp",
          "owned_files": ["src/app.py", "src/csv_parser.py", "src/row_formatter.py"],
          "depends_on": ["parse", "format"],
          "acceptance": [
            "完整结果包含两个已验收模块，调用接口一致",
            "依据同一最终提交逐项核对全局验收标准，注明实际检查方式和限制"
          ]
        }
      ]
    }
  },
  "wait_seconds": 0
}
```

`parse` 与 `format` 可并行，且互不占用相同文件；只有两者的当前提交均被独立接受，`integrate` 才可领取。归属重叠仅允许在有祖先依赖的步骤之间出现，如最终集成重新涉及模块文件。依赖必须无环、引用已有唯一步骤，并且只能有一个最终汇点，直接或间接依赖全部其他步骤。多个互不相连的“完成”输出不能代表集成成功。每一步的 `owner` 与 `reviewer` 必须不同，计划及每一步均至少有一条验收标准。

如果校验错误列出互不相连的最终步骤，例如 `final-green, suite-duration`，且 `final-green` 是预期集成步骤，就把 `suite-duration` 加入它的 `depends_on`。不要为了通过校验而删除必要的调查或验证工作。`create` 必须显式提供 `expected_revision: 0`、唯一的 `operation_id` 和完整 `plan`，并省略 `work_id`。修正请求时使用新的操作 ID；只有完全相同的请求重试才复用 ID。被拒绝的创建不会留下部分任务卡。

### 读取、确认与 CAS 更新

创建返回真实 `work_id`。以下的 `"WORK_ID"`、`"SUBMISSION_ID"` 和提交哈希均须替换为实际返回值。所有变更（包括 `create`）必须带 `expected_revision` 和唯一 `operation_id`；读取不需要。数字版本仅用于演示，**每次修改前读取当前卡片并使用实际 `revision`**，不可把示例数字当作稳定的调用序列：

```json
{"request":{"action":"get","work_id":"WORK_ID"},"wait_seconds":0}
```

默认返回 JSON summary，不重复 `markdown` 字段；按需显式选择 `plan`、`step`、`full` 或 `format="markdown"`。结构化状态包括 `revision`、`plan_revision`、`agreements`、步骤、阻塞、尝试、提交、`authorization`、`next_actions` 和最终 `result`，完整材料需通过对应视图／续页读取。进度增加 `revision`，但不改变计划版本。`history` 的 `expected_revision` 排除该版本及更早事件，继续分页使用返回的 `cursor`：

```json
{"request":{"action":"history","work_id":"WORK_ID","expected_revision":0}}
```

双方先各自阅读完整计划，再分别在其席位调用。以下第一个来自 `claude`，第二个来自 `omp`，后者使用前者更新后的当前版本：

```json
{"request":{"action":"agree","work_id":"WORK_ID","expected_revision":1,"operation_id":"csv-agree-claude-001","note":"确认当前完整计划、接口及文件归属"}}
```

```json
{"request":{"action":"agree","work_id":"WORK_ID","expected_revision":2,"operation_id":"csv-agree-omp-001","note":"独立阅读后确认同一计划版本"}}
```

CAS 冲突表示卡片已变化：重新读取、理解变化，再用新 `operation_id` 提交有意的新操作。只有网络结果丢失、需要取回**相同请求回执**时才原样重发同一个操作 ID；不能修改负载后复用 ID，也不能因此重放编辑、shell 或模型启动。

`propose` 携带完整 `plan`、当前 `expected_revision`、新的 `operation_id`，并以 `note` 说明理由。不同的计划保存为待定提案，**不会改变**当前 `plan_revision`、共识、尝试或授权。只有操作者激活后才安装新版本、清除当前共识／验收并撤销旧授权。历史报告保留。

<a id="plan-transitions"></a>
### 待定计划与操作者转换流程

`card.plan` 和 `plan_revision` 是当前有效计划。`card.proposal` 保存 `proposal_id`、`base_plan_revision` 和 `preview`：`card_wide=true`、受影响的 `attempts`、`changed_steps` / `removed_steps` / `added_steps`。预览是提案时的观察；begin 会重新收集当前尝试。转换影响**整张卡片**，包括未修改步骤，不影响其他卡片。begin 之前旧计划继续执行；`agree` 确认的是当前有效版本，不是待定提案。

新的不同提案会替换待定提案；提出**当前有效计划**会在 begin 前撤回待定提案。转换开启后，任何 `propose` 都以 `transition_in_progress` 拒绝，智能体不能替换或撤回已冻结计划。

`transition begin/resolve/activate/withdraw`、`cancel`、`link`、`reconcile` 和 `authorize` 都是**操作者 CLI 命令**，不是智能体权限。智能体提出计划、报告、提交并独立审查；可以展示命令，但不能代表操作者确认自己已停止。使用软件包准备的 Python（本工作副本中用 `uv run --frozen python`）。全局 `--project-root` 和可选 `--state-dir` 放在子命令之前，必须指向 MCP 使用的同一存储。

以下为命令语法，不是可用虚构证据直接执行的脚本。ROOT/STATE/WORK/PROPOSAL/TRANSITION/ATTEMPT 必须替换为观察到的值。`N` 是**卡片 revision**，不是 `plan_revision`；每次修改后重新读取。方括号表示可选参数，`|` 表示二选一：

```text
python -m omp_tandem.work_daemon --project-root ROOT [--state-dir STATE] transition WORK inspect
python -m omp_tandem.work_daemon --project-root ROOT [--state-dir STATE] transition WORK begin --proposal PROPOSAL [--expected-revision N] [--operation-id ID] --note NOTE
python -m omp_tandem.work_daemon --project-root ROOT [--state-dir STATE] transition WORK resolve --transition TRANSITION --attempt ATTEMPT --note NOTE --evidence EVIDENCE [--confirm-stopped] [--abandon] [--saved-commit SHA] [--expected-revision N] [--operation-id ID]
python -m omp_tandem.work_daemon --project-root ROOT [--state-dir STATE] transition WORK activate (--transition TRANSITION | --proposal PROPOSAL) [--acknowledge-capture-failure ATTEMPT] [--expected-revision N] [--operation-id ID] --note NOTE
python -m omp_tandem.work_daemon --project-root ROOT [--state-dir STATE] transition WORK withdraw (--transition TRANSITION | --proposal PROPOSAL) [--expected-revision N] [--operation-id ID] --note NOTE
```

建议同时使用两个保护参数：`--expected-revision` 拒绝已变化的卡片；`--operation-id` 对**完整命令**生成指纹，包括 revision、note/evidence 和可选参数。完全相同的重放返回历史 `replayed_operation.outcome` 及当前状态，不重复副作用；同一 ID 下不同命令会被拒绝。发生冲突后重新观察并决定，不要保留旧 ID 却改变参数。

`get.operator_commands` 提供准备好的解释器、正确引用的 root/state、实际 ID 和观察到的 revision；`transition inspect` 将它们放在 `commands`，同时显示清单和停止要求。填入真实 note/evidence，需要时添加新 operation ID。`next_actions` 中 `action="transition"` 的提示带 `allowed=false`、`blocked_reason="operator_required"`：可发现不等于获准执行。

1. **Begin：**冻结提案，清点所有活跃以及已有 `recovery_required` 的尝试，将活跃凭据隔离为 `recovery_required`。转换开启期间禁止新 claim；旧凭据不能发布新结果。
2. **停止并检查副作用：**受管尝试需要 supervisor 的 `process_confirmed_gone` 证据，记录 `stop.source="supervisor_confirmed"`。静默、heartbeat 或模型陈述不能代替证明。Supervisor teardown 只确认**进程停止，不确认没有外部副作用**；操作者仍需检查输出和可能的效果。手动尝试必须传 `--confirm-stopped`，记录 `operator_attested`；此参数不能代替受管尝试的 supervisor 确认。
3. **逐项 Resolve：**提供具体 `--note` 和一个或多个 `--evidence`。默认 disposition 为 `superseded`；`--abandon` 记录 `abandoned`、新增操作者阻塞并**暂停卡片**，不等于验收或重放。`WorkWorkspace.preserve` 在记录的组合基线上保存受管实现，使用提交的归属／字节验证；失败保留在 `saved.capture_failure`。手动实现可给出完整 `--saved-commit`，在固定仓库中按 submission 规则验证。保存的输出、报告和 intent 是证据，不自动成为已验收结果。
4. **Activate：**`--transition` 要求冻结提案未变、清单全部处理且无活跃／`recovery_required` 尝试。没有 begin 时，只有不存在执行或待恢复尝试才允许 `--proposal`。激活安装新的草稿计划版本、清除共识／当前验收、保留阻塞（删除步骤的阻塞移至卡片级）、撤销 grant，并**保留已有暂停**，包括 abandon／未知费用引起的暂停。双方必须重新 agree；解除阻塞，暂停时显式 `resume`，受管执行还需新的操作者授权。
5. **继续结果，不重放命令：**`checkpoint` 表示验证的改动属于新步骤；`not_transferable` 表示步骤被删除或归属不包含保存文件；`not_available` 表示无已验证字节，包括捕获失败。这些是转移资格，**不是自动阻塞或启动就绪**。3.7.0 历史中的 `blocked` 以 `not_transferable` 展示，不重写历史。Checkpoint 保留 commit/base 和操作者证据，交给新 claim，不是 submission 或转移的验收。不会自动重放旧命令。

激活前查看 get、`transition inspect` 或 Markdown 的 `activation_preview`：`steps_with_checkpoint`、`steps_undetermined`（disposition 待定）、`steps_without_checkpoint`、`capture_failures`、`capture_failures_unacknowledged`。各尝试显示保存的 commit/文件和转移结果。`ready` 只表示清单已处理，**不表示可启动**；暂停、阻塞、共识和 grant 仍是独立条件。

对每个有 `saved.capture_failure` 的 superseded 尝试，操作者激活时必须知情添加 `--acknowledge-capture-failure ATTEMPT`，按精确 ID 重复该参数。缺少确认返回 `capture_failure_unacknowledged`，无关 ID 返回 `capture_failure_unknown`。确认是命令身份及记录结果的一部分：无法捕获的保存工作已丢失。成功保存不需确认。`--abandon` 在尝试、清单和操作回执中一致记录 `abandoned`，不保留 continuation，并留下阻塞和暂停；不是 `superseded`。

begin 前 `withdraw --proposal` 只移除提案。begin 后 `withdraw --transition` 将其归档为 withdrawn，但保留 **sticky quiescence**：被隔离尝试仍需操作者 reconcile，已有暂停需要显式 resume。不会恢复旧凭据或撤销外部副作用。应急后备仍是操作者 `reconcile WORK STEP --resolution retry|abandon --confirm-stopped --note ... --evidence ...`；`retry` 仅允许满足其余条件后的有意新尝试，`abandon` 留下阻塞和暂停。

<a id="repository-handover"></a>
### 固定仓库、诊断与如实关闭

create 记录 `repository{project_root, scope_id, selected_directory, provenance, initial_observation}`；观察包含 `status="verified"|"unverified"`、`git_toplevel`、`head`、`selected_directory` 及动作／时间来源。`repository_observation` 在 create/propose/claim 刷新。这些观察**不会重新绑定**卡片或源提交。

#### 选择卡片所属的仓库（自 3.19.0 起）

`WorkPlan.repository` 指明卡片所属的 Git 工作树，写作相对启动项目根目录的目录；`null` 表示启动根目录本身，也就是本次发布之前所有卡片的含义。两位参与者在共同接受的计划里约定它，而不是沿用客户端碰巧启动的位置：在父目录中打开的会话可以把卡片放在 `_repos/main-pipeline`，数据命名空间仍然绑定在启动项目上，与此前完全一致。

`owned_files` 与 `review_context_paths` 随之相对该 checkout，声明路径的观察在那里进行，手动 claim 固定**它的** HEAD，提交在其中解析，`apply --expected-head` 快进的也是它而非父仓库。选择符只有一种写法：规范的相对 POSIX 目录，不含 `..`、`.`、绝对形式与 `.git` 组件；所选目录必须是某个 checkout 自身的顶层——启动项目中的普通子目录会被拒绝，因为 Git 能向上找到仓库并不构成仓库边界。

卡片开放时选择也开放：通过常规的 `propose`／激活路径修改，这会作废此前的同意并重新征求双方。它在首次成功的 claim 预留或执行授权时（以先发生者为准）被永久固定，此后不再解除——取消、撤销、对账或后续计划修订都不会解除。本次发布之前创建的卡片没有锁字段；其历史中的任何授权或尝试都已固定了启动根目录，因此视为已锁定而非开放。既有回执照常重放：缺失的选择会从操作指纹中剔除，而两个不同的选择绝不会得到相同指纹。

**本次发布只支持手动路径。** 认领步骤、在所选仓库中提交、提交该精确哈希、由声明的评审者认领并接受，然后用操作者 CLI 应用。无人值守授权、managed 工作树、自动评审捕获、native managed 派发以及团队运行对此类卡片的执行都会被拒绝，错误为 `work_repository_managed_unsupported`，其中写明所选目录与受支持的替代路径：一个操作者能读懂的拒绝，好过在子仓库执行却在父仓库提交的半途切换。该拒绝同时位于存储层与 workspace 层，因此调用处漏填选择符也无法把尝试重新指向启动根目录。

`owned_files` 和精确 `review_context_paths` 在 create/propose 及 claim 时验证，包括新文件路径已有的祖先目录。嵌套仓库、`.git` 文件/worktree、submodule 内容都是独立边界。此声明路径检查允许拥有父仓库的 submodule **gitlink 条目本身**，但不解除既有的受管快照 submodule 拒绝。Symlink 以路径/root/链接诊断拒绝，不解引用；无关嵌套仓库不会被扫描或拒绝。

边界诊断格式示例：

```text
Declared path 'child/new/file.py' belongs to detected repository boundary /outer/child, not this card's repository /outer. Agree that checkout in the plan's `repository` before execution fixes it, or create a separate card for it; a card that has already run is never repinned. The child repository was not opened or searched.
```

非 Git 根只允许**不声明路径**的规划，观察为 `unverified`；含路径计划和所有 claim 必须使用正确的、已有 HEAD 的 Git-root。任务 `cwd` 不能修复启动边界。若声明路径无法提前发现问题，不能解析的提交会在**记录 submission intent 之前**拒绝：

```text
Submitted commit SHA could not be resolved in pinned repository /outer: GIT_CAUSE. Verify the exact hash in this repository. If work belongs to a nested or different repository, launch Tandem there, create a separate card, and ask the operator to stop/dispose and cancel or supersede this card with continuation provenance; never substitute an unrelated commit. No other repository was searched.
```

源提交错误标为 `Source` 而非 `Submitted`，Git 原因限制长度。完整 hash、祖先关系和改动归属检查仍然有效；不要搜索其他仓库或替换成无关提交。

正确作用域交接：

1. 检查固定 root 和错误。通过已开启 transition 处理旧尝试，或 MCP `pause` 后由操作者 emergency reconcile，确认停止和副作用。**Cancel 本身不停止执行。**
2. 在实际子 Git 仓库（已有 HEAD）启动独立 Tandem 客户端，检查 `tandem_scope`，通过 MCP `create` 建立独立卡片。共识为空，不继承 grant。
3. 操作者在旧作用域关闭旧卡片，并在新作用域单独记录前任。两条命令都要求最新卡片 revision 和 operation ID；root/ID 分开传递，路径中的冒号不是分隔符：

```text
python -m omp_tandem.work_daemon --project-root OLD_ROOT [--state-dir STATE] cancel OLD_WORK --disposition cancelled|superseded --expected-revision N --operation-id ID --note NOTE --evidence EVIDENCE [--continuation-root ABSOLUTE_CHILD_ROOT --continuation-work-id CHILD_WORK]
python -m omp_tandem.work_daemon --project-root CHILD_ROOT [--state-dir STATE] link CHILD_WORK --predecessor-root ABSOLUTE_OLD_ROOT --predecessor-work-id OLD_WORK --expected-revision N --operation-id ID --note NOTE --evidence EVIDENCE
```

4. 子作用域双方重新 `agree`；作者 `claim` 并 `submit` 实际完整子提交；不同审查者 `claim`、读取精确结果、写独立 `report`，至多一次可选 `compare`，再对精确 submission `accept`/`reject`。这些是下文的在线手动 MCP 操作，不是验收迁移。

存在活跃／`recovery_required` 尝试或未处理的已开启转换清单时，`cancel` 被拒绝。`closure` 保存 disposition、note/evidence、actor/time、continuation、`revision` 和 `withdrawn_proposal_id`；已处理的开放转换以 phase `cancelled` 归档，清除 proposal 并撤销 grant。两种 disposition 均产生终态 `status="cancelled"`，不是 `completed`。`agree/propose/claim/resume/activate/authorize` 以 `work_terminal` 拒绝；get/history 仍可读。终态后允许 `link` 追加来源记录，但不能重新开启执行。

链接是操作者陈述：`target_verification="not_performed"`、`reciprocal_link="unverified"`，**即使两个方向都已记录也不自动验证**。不打开其他作用域，不传递读取权限、共识、grant 或验收。`show WORK --format markdown` 显示 closure、continuation 和 predecessors。独立验收只属于子卡片；应用结果仍是单独显式的操作者动作。

#### 验证与本地打包边界

```sh
uv run --frozen pytest -q -s -p no:cacheprovider tests/test_work_integration.py -k 'test_plan_transition_end_to_end_through_mcp_and_operator_cli or test_outer_nested_repository_handover_cli_mcp or test_managed_replan_preserves_checkpoint_without_repeating_effect'
```

场景使用临时仓库中的真实 Git、FastMCP 和 CLI。受管场景把确定性的 Claude 可执行程序注入真实 `WorkSupervisor`：绑定 get/heartbeat、一次外部效果记录与自有文件标记、真实取消/reap、supervisor 停止证据、不可变保存、激活及显式 resume/agree/authorize。同一程序根据 checkpoint 标记继续，两个 claim 后效果记录仍恰好一条。中断费用保持未知；单次启动 grant 防止 OMP 审查启动。这证明 **Claude-child/shared-supervisor 边界**，不证明通用 exactly-once 效果、OMP-native teardown 或 live-provider replan。[兼容性](compatibility.md)是单独的 pinned OMP/localhost fixture。

3.7.1 是基于 3.7.0 的 patch 版本（2026-09-13 发布），改进操作者易用性、披露和回归覆盖。`uv build --wheel`、`uv run --frozen python scripts/package.py` 和 `package.py --check` 仅准备／检查本地产物，不创建标签、不发布、不安装到用户会话或应用结果；由操作者决定。[原始请求](spec/plan-transition-and-git-root-2026-09-12.md)按原文及来源保留。

### 在线手动模式：领取、真实提交、独立审查

在 `claude` 的同一在线会话领取 `parse`：

```json
{"request":{"action":"claim","work_id":"WORK_ID","step_id":"parse","expected_revision":3,"operation_id":"csv-claim-parse-001"}}
```

领取会固定当前 Git `HEAD`；仓库必须已有提交。随后由已获许可的在线智能体或用户实际工作，并自行安排隔离的分支／worktree 与 Git 提交。**手动 `claim` 不替你准备受管 worktree。** 提交必须已存在于该项目的 Git 对象库中，是领取时源提交的后代，并且相对该源提交只改变本步骤归属的文件。并行工作不要相互带入对方的未验收修改；手动集成者还需确实组合当前已验收的依赖提交，不能仅把步骤标为完成。

工作结束后，在原领取会话通过 `submit` 引用真实完整哈希（以下 40 位值只是格式占位，不能直接提交），并提供说明及真实证据：

```json
{
  "request": {
    "action": "submit",
    "work_id": "WORK_ID",
    "step_id": "parse",
    "expected_revision": 4,
    "operation_id": "csv-submit-parse-001",
    "commit": "0123456789abcdef0123456789abcdef01234567",
    "note": "说明该提交实际完成的行为及尚未验证的部分",
    "evidence": ["替换为对应此提交的实际检查记录；未运行测试时明确写明未运行"]
  }
}
```

手动提交会检查并保留不可变 Git 输出。受管自主实现则由 supervisor 捕获并核对工作区、创建提交；模型不能通过 `commit` 字段指定受管输出。两者的 `submit` 都不等于通过验收。

审查者 `omp` 先 `get` 当前卡片，再领取同一步骤；存在提交时 `claim` 领取的是审查而非实现：

```json
{"request":{"action":"claim","work_id":"WORK_ID","step_id":"parse","expected_revision":7,"operation_id":"csv-review-parse-001"}}
```

在该审查会话中阅读**当前 `submission.commit` 的精确内容**，不要以另一个工作区的最新文件替代。先保存完整独立报告，再至多开启一次可选比较，最后引用当前 `submission_id` 验收：

```json
{"request":{"action":"report","work_id":"WORK_ID","step_id":"parse","expected_revision":8,"operation_id":"csv-report-parse-001","submission_id":"SUBMISSION_ID","resolution":"success","note":"填写完整独立评估","evidence":["填写对此精确提交的真实独立证据"]}}
```

```json
{"request":{"action":"compare","work_id":"WORK_ID","step_id":"parse","expected_revision":9,"operation_id":"csv-compare-parse-001","submission_id":"SUBMISSION_ID"}}
```

每次操作都重新读取当前 revision；示例数字不是可直接重放的序列。无需作者比较时省略 `compare`。

```json
{
  "request": {
    "action": "accept",
    "work_id": "WORK_ID",
    "step_id": "parse",
    "expected_revision": 8,
    "operation_id": "csv-accept-parse-001",
    "submission_id": "SUBMISSION_ID",
    "note": "说明独立判断、覆盖的标准和检查限制",
    "evidence": ["替换为对此精确提交的真实审查依据和实际检查结果"]
  }
}
```

需要修改时改用 `action: "reject"`，填写真实问题及证据，并使用新的操作 ID；作者不能自我验收。`format` 同理但双方角色相反；最后 `integrate` 的审查者还需核对全局标准。验收记录是带归属的**模型／人工声明**，存储层不会执行或认证检查；有提交、有共识、任务 `completed` 均不能替代真实的运行证据。

新审查使用 `independent_first`。`report` 的 `resolution` 为 `success`、`partial` 或 `blocked`，报告不可改写；成功仅说明独立评估完整完成，不说明没有缺陷。只有成功报告才允许比较或验收；可依据独立证据直接拒绝或阻塞。作者说明、自由文本 evidence 和相关产物**直到 compare 开启才披露**，报告后仍然隐藏。

受管 Claude/OMP 审查者仍通过服务器 reader 读取固定提交，不获得实时文件工具或任意 shell。旧 shell 授权仍保留操作者策略阻塞，参与者不能自行豁免或把必需命令藏进文字。以下新的显式授权允许监督器代码执行已声明检查，而非向审查模型授予 shell；这不是操作系统沙箱。

<a id="controlled-review-checks"></a>
#### 产品步骤内的独立执行

在步骤的 `review_verification` 声明真实命令及累积阶段。独立报告完整保存后，监督器为每条命令创建新的 Linux Docker 容器，只挂载精确提交的独立副本，不共享作者或 reviewer 的 Git 元数据，也无需仅为测试再建一个产品步骤。手动 shell claim 的权限不变。

```sh
python -m omp_tandem.work_daemon --project-root /absolute/project \
  --claude-model sonnet --omp-model <provider/model> \
  authorize <work-id> --budget-seconds 1800 --max-launches 10 \
  --max-cost-usd 6 --allow-work --allow-shell \
  --allow-review-checks --review-check-image my-project-checks:ready \
  --review-check-timeout 300 --preview
```

Preview 不激活授权，正式 authorize 仍需操作者明确决定。需要运行中的本地 Linux Docker engine、Docker CLI，以及预先准备好且包含 `/bin/sh` 与项目检查工具的镜像；Bun 项目应使用合适的 Bun 镜像。Tandem 不会自动拉取镜像，也不会回退到主机 shell。当前 Docker context 或明确指定的 `--review-check-docker-context NAME` 被解析并绑定到本地 socket/daemon，镜像绑定不可变 ID；修改标签不能改变已有授权。

网络默认为 `none`。`--review-check-network NAME` 明确选择已有 bridge 网络并固定其 ID。容器内 `localhost` 不是主机；测试数据库地址及 `--review-check-env TEST_DATABASE_URL` 必须明确配置。只记录所选环境变量名称和值哈希，值缺失或变化时拒绝执行。使用镜像 PATH 与私有 HOME/TMPDIR；其他镜像 ENV 默认值清空，除非明确选择。模型环境不会被整体继承；执行器不自行加载 `.env`，但项目命令仍可能加载。要求实际重跑时不能把 cache hit 算成新运行。

Rootfs 只读，PID/IPC 与 `/tmp` 私有，移除 capabilities 并设置 no-new-privileges；不挂载 Docker socket 或原始仓库。停止确认必须观察到同一 daemon 上的容器已删除：shell 退出、EOF 或 PID 扫描都不足够。丢失 create/start 响应不会重放命令；未知清理结果必须由操作者 reconcile。容器不回滚数据库/API 副作用，也不宣称全面抵抗恶意代码；外部费用不属于模型费用统计。未跟踪且未归属的 ignored 依赖不算固定源码，其 symlink/hardlink 不应阻止提交；tracked/owned 输入仍严格验证。

检查期间使用普通有界 get。Compare 前 `verification` 只显示状态，之后按 `verification/<run-id>` 和 `next_cursor` 读取有限日志。Accept 要求 comparison 已开启且所有选中检查当前通过；失败可以检查并拒绝，不得改称测试成功。只有代码可写 machine_observed 记录；取消、输入变化和不确定执行不会自动重试。

受管 submit 先检查文件归属再保存意图；`intent_recorded` 与 `output_committed=false` 不代表已有提交。最终捕获仍重新检查输入，`capture_failed` 需保留工作并恢复，不能为了过门槛删除必要测试。旧授权与活跃尝试不会升级。[完整契约](guide.md#controlled-review-checks)。

### 阻塞、暂停与在线唤醒

已解除的阻塞是继续工作的材料，而不只是历史。实现尝试的简报会带上这张卡片在同一计划修订下已经回答过的问题，连同答案、证据和回答者，使 worker 不再重复询问操作者已经决定的事。它被标注为"已作出的决定"的记录：不是要求，不是归属，也不是许可。独立审查阶段绝不接收它们，因为答案可能带有作者对被审查工作的解释。在其他计划修订下记录的解除回答的是另一个问题，仍留在历史中；完整集合通过 `section=blockers` 读取。

尝试若停在自己记录的问题上，即使操作者在它结算之前就已回答，它仍按协作式阻塞结算。此前及时回答反而会把这个诚实的结果变成 `recovery_required`。该尝试保持 blocked 并保留其 checkpoint；答案属于下一次尝试，步骤随之可以进入新的已授权续作，而不是恢复旧尝试。

worker 的心跳不再推进卡片。它只在尝试上记录存活状态，不写入历史事件，因此不再与较慢的 `expected_revision` 冲突，不再让长时间有界等待空醒，也不再在分页中途使绑定修订的 section 游标失效。worker 是否存活，读取该步骤尝试上的 `heartbeat_at`。


| 操作 | 当前版本与新操作 ID 之外的必要输入／作用 |
|---|---|
| `block` | `step_id`、`note`、`condition`；写明阻塞原因及解除条件 |
| `unblock` | `step_id`、`blocker_id`、`resolution`、非空 `evidence`；仅阻塞作者或操作者可解除 |
| `heartbeat` | `step_id`；由持有当前领取凭据的会话记录心跳，不授权新的启动 |
| `pause` | `work_id`；持久暂停，并隔离现有尝试 |
| `resume` | `work_id`；显式恢复，不清除阻塞、不恢复已失效的令牌或撤销的授权 |
| `list` | 无需 CAS，列出当前可信项目的任务 |

普通阻塞被有证据地解除后，若没有不确定执行、任务未暂停且自主授权仍有效，控制器可继续选择就绪步骤；无需为了推进而重新发送通知。若 `block` 隔离了正在执行的尝试，则先走下文的操作者恢复流程。显式暂停具有粘性，计划确认、通知或重启控制器都不会自动撤销它。

未解决阻塞的 ID、原始计划/步骤及历史在提案和激活过程中保留；只有激活删除了步骤的新计划时，阻塞才移至卡片级并阻止所有步骤执行／发布。双方可以确认当前纠正计划，但确认、重试、审查换阶段都不会解除阻塞。只有阻塞作者或操作者可凭证据解决，或用 `resolution="not_applicable"` 加 `note` 原因说明不再适用。解除卡片级阻塞时省略 `step_id`；被阻塞的工作不能 submit/accept。

若当前执行者主动登记阻塞并以 `blocked` 正常结束，控制器会保留中间提交为 `checkpoint`、确认进程已退出并释放执行槽位。有证据地解除阻塞后，新尝试从该检查点继续已有改动，而非重新实现整个模块；检查点不等于验收。外部强制停止、丢失启动确认、未知费用或未确认的副作用仍需操作者恢复。

```json
{"request":{"action":"get","work_id":"WORK_ID"},"wait_seconds":25}
```

`wait_seconds` 范围为 0–1200，正值只让 `get` 有界等待已提交的状态变化。事件／Channels 是在线客户端的尽力唤醒提示：醒来后重新读取持久任务卡，不把消息当作执行权或需要重发启动的信号。通知不能复活已经退出的 Claude／OMP 客户端。只有另行启动的自主控制器拥有独立生命周期；它观察持久状态，不依赖客户端持续接收推送。

### 操作者自主授权与生命周期

先确保双方已确认计划、项目是已有提交的 Git 仓库，且机器上真实的 `claude`、`omp` 及其提供商认证可用。下面的 `python` 必须来自**安装了当前 OMP Tandem 的环境**；仅系统 Python 不够。插件用户可通过上文 `server.py --prepare` 获取准备好的解释器路径。所有命令使用与 MCP 相同的绝对项目根和状态目录；默认状态根为 `~/.local/state/omp-tandem`，自定义 `--state-dir` 放在子命令之前。

用户需明确批准这些费用与工具权限并执行授权，而不是让模型自行决定无人值守运行。授权绑定当前计划版本、当前源提交与期限：

```sh
python -m omp_tandem.work_daemon --project-root /absolute/project \
  --claude-model sonnet --omp-model <provider/model> \
  authorize WORK_ID --budget-seconds 1800 --max-launches 8 \
  --max-cost-usd 5 --max-attempt-cost-usd 2.5 --allow-work --preview
```

`authorize --preview` 校验并打印 `stored=false`，不保存授权，也不证明任务已经就绪。先检查输出；操作者明确同意后，去掉 `--preview` 重复执行才激活授权。`--allow-work` 允许实现写入；`--allow-shell` 允许任意 shell（含网络和进程能力），不是测试沙箱。`--allow-tests` 是已弃用的同权限别名，并输出警告。不授予 shell 时应记录未执行检查，不能编造通过结果。

`preview.model_selection` 披露每个参与方的策略。Claude 是 `fixed_selector`，默认 `sonnet`；显式 `--omp-model`（`--model` 别名）也是授权时保存的 `fixed_selector`。省略后 OMP 使用 `dynamic_default`，在**每次尝试启动时**解析其配置选择，而不是固定某个模型。为自主运行的可预测性，建议 `--omp-model <provider/model>`。模型参数位于 `authorize` 前；`run`/`start` 不能覆盖策略。`legacy_unpinned` 需重新授权；`malformed` 在读取时标明并拒绝启动。请求选择不证明实际模型身份。Markdown `## Authorization` 显示保存的 authorized_at/deadline 窗口、权限和各方策略，不证明实际回答模型。

`--max-attempt-cost-usd` 默认总预算的一半，与 `--max-launches` 无关；显式值不超过总预算。每次启动原子预留 `min(单次上限, 总预算 − 已知费用 − 活跃预留)`；并发就绪步骤按启动顺序分享未预留余额，不保证平分。未知用量停止新启动。授权及 `show` 展示 `max_attempt_cost_usd`、`attempt_cost_policy`、`preview.reserve_policy` 和 `preview.permissions`（`read`、`edit_write`、`shell`、进程不受限的 `network`、`os_sandbox=false`）。美元限额是估算软限制，不是账单硬上限；额度用完不会自动扩权。

<a id="operator-unblock"></a>
#### 操作者解除阻塞

阻塞作者可通过 MCP 解除；可信操作者可通过 CLI 执行同一有证据的操作：

```text
python -m omp_tandem.work_daemon --project-root ROOT [--state-dir STATE] unblock WORK --blocker BLOCKER [--step STEP] --resolution resolved|not_applicable --note NOTE --evidence EVIDENCE --expected-revision N --operation-id ID
```

必须提供 `--blocker`、`--resolution`、`--note`、至少一个 `--evidence`、当前卡片 `--expected-revision` 和新 `--operation-id`。可重复 `--evidence`。`resolved` 解释条件如何满足；`not_applicable` 解释为何不再适用。`--step` 指向阻塞**当前**所属步骤；卡片级阻塞（含激活后迁移的阻塞）省略它。`operator_commands`、`next_actions`、Markdown `## Operator commands` 使用当前位置而非历史 origin。提示仍为 `allowed=false`、`operator_required`，不赋予智能体权限。遵守 CAS 和精确操作回放规则。Unblock **不会恢复暂停或授权执行**；显式 resume 与有效 grant 仍独立。

#### 迁移与回滚限制

旧授权保留历史 `max_cost_usd / max_launches` 单次上限（`legacy_launch_share`）和 `allow_tests` 解码，不扩大权限或改写活跃预留。旧审查标为 `legacy_disclosure`，不追认独立性；含糊的旧 OMP 模型选择需要显式重新授权。阻塞来源、费用和 recovery 保留；读取/迁移不会重启工作，不确定执行须先核查恢复。

旧项目导入只复制，不删除源数据。没有自动降级、撤销外部副作用或安全重放保证。手动备份/恢复前停止所有写状态的客户端和控制器，按自己的备份程序保留完整状态及 worktree；不能只复制活跃 SQLite 文件，也不能假设恢复数据库会取消外部进程。

选择前台运行，或显式脱离客户端运行；二者是替代方式，不要重复启动：

```sh
python -m omp_tandem.work_daemon --project-root /absolute/project \
  run --work-id WORK_ID --concurrency 2
```

```sh
python -m omp_tandem.work_daemon --project-root /absolute/project \
  start --work-id WORK_ID --concurrency 2
```

默认并发为 2，允许 1–4；每项目只运行一个控制器。`start` 在脱离前检查有效授权；前台执行也不能绕过调度授权。可选 `--once` 在没有当前可运行／活动尝试时退出，不是“忽略阻塞后一直完成整个计划”。控制器为各实现准备项目状态目录内的独立 detached worktree，按依赖顺序组合已验收提交；审查使用对应提交的精确快照。原工作区不会因受管提交或最终验收被自动更新。

快照使用提交中的精确字节，包括存在换行转换或 `ident` 属性的仓库。安全上限为每文件 16 MiB、每快照 256 MiB、20,000 个文件；已跟踪的符号链接、子模块和已配置的 Git 过滤器会被拒绝，而非被静默省略。共享状态目录应位于原工作区之外。被审查拒绝或正常阻塞的结果保留检查点供后续修正；依赖冲突的各版本保留在对应 worktree 的 Git 索引中供检查。

```sh
python -m omp_tandem.work_daemon --project-root /absolute/project status
python -m omp_tandem.work_daemon --project-root /absolute/project show WORK_ID
python -m omp_tandem.work_daemon --project-root /absolute/project stop
python -m omp_tandem.work_daemon --project-root /absolute/project revoke WORK_ID
```

`status` 检查真实控制器租约，`show` 不带 ID 时列出项目任务。`stop` 请求控制器停止并暂停其任务；返回 `stop_requested` 不是已停止证明，应继续查看 `status` 与任务状态。`revoke` 撤销该任务授权、隔离当前尝试，控制器据此终止工作；它不回滚已发生的编辑或外部副作用。恢复需要显式 `resume`，必要时完成恢复核对并重新授权，再执行 `run`／`start`。

没有自动安装全局 launchd／systemd 服务，也没有云端执行承诺。脱离终端不等于跨关机运行：机器关闭时不执行，进程崩溃后不自动重放工作。

### 不确定执行：先检查，再明确恢复

控制器丢失、尝试超时、进程可能已启动、输出捕获失败等会进入 `recovery_required`。缺少心跳、没有通知或父进程退出都不能证明旧子进程和外部副作用已消失。不要重新发送领取／启动来“修复”它。

1. 请求 `stop`，查看控制器与尝试状态；检查并确认旧执行确实停止。
2. 检查保留的 worktree、Git 提交、日志、可能的外部副作用与提供商费用，保存实际证据。未知费用导致暂停时，先核对费用再决定新的有界授权。
3. 操作者明确选择 `retry` 或 `abandon`。`--confirm-stopped` 是操作者在实际检查后的声明，不是根据进程沉默推断的事实：

```sh
python -m omp_tandem.work_daemon --project-root /absolute/project \
  reconcile WORK_ID parse --resolution retry \
  --note "替换为停止确认、已检查副作用及允许重试的具体理由" \
  --evidence "替换为实际检查记录或证据位置" --confirm-stopped
```

放弃则使用 `--resolution abandon`，保留说明与证据；这会留下需要显式解决的阻塞并暂停任务。恢复操作只能由操作者 CLI 执行，不能由 MCP 模型调用 `reconcile` 获得权限。`retry` 只是允许一次经过有意决定的新尝试，仍受共识、阻塞、暂停及现有授权约束；它不自动回滚、重放或清除未知费用。

### 最终结果与显式应用

只有当前计划的所有步骤（含最终集成）被不同审查者接受，任务才为 `completed`，`result` 指向最终不可变提交。先阅读 `markdown`、每一步提交与证据及最终结果，区分静态审查、人工声明和真正执行过的检查。状态与受管 worktree 按可信项目隔离，保存在仓库之外；这些不是用于合并的可编辑 Markdown 清单。

原分支的更新必须由用户显式执行。把 `EXPECTED_HEAD` 替换为已检查的原项目完整当前提交哈希：

```sh
python -m omp_tandem.work_daemon --project-root /absolute/project \
  apply WORK_ID --expected-head EXPECTED_HEAD
```

应用要求当前 `HEAD` 与预期一致、原工作区干净、输出可快进，并且不会覆盖冲突的忽略文件。若分支已变化或无法快进，会拒绝而不强制覆盖；应检查保存的结果并由用户明确决定如何集成。任务完成不自动合并、推送或发布。

**安全边界：** worktree 与文件归属检查帮助隔离和核对输出，**不是操作系统沙箱**。拥有 shell／操作系统权限的进程仍可能访问其他文件或产生外部副作用，宿主的沙箱不会自动覆盖外部 Claude／OMP。共享数据也不会授予执行权；计划中的提示文字不是授权。提供商可能收到任务上下文，费用与运行时间不由“本地存储”保证为零。

<a id="context-efficient-work"></a>
## 精简上下文、启动前检查与新会话

### 在调度前声明需求

`tandem_start` 和 `tandem_continue` 支持 `preflight=true`：执行相同的准入准备，但不创建任务、worker、模型请求或容量预留。真正 start 会在持有租约时重新检查；preview 不是权限或已预留槽位。请将教学路径替换为实际存在的文件：

```json
{
  "cwd": "/absolute/project",
  "mode": "work",
  "preflight": true,
  "timeout_seconds": 180,
  "contract": {
    "goal": "修改之前验证服务边界",
    "requirements": {
      "requires_shell": true,
      "entry_paths": ["src/service.py"],
      "boundary_paths": ["tests/test_service.py"]
    },
    "verification": {
      "stage": "targeted",
      "preparation_seconds": 30,
      "checks": [{
        "id": "service-boundary",
        "criterion": "服务边界满足约定的案例",
        "phase": "targeted",
        "command": "python -m pytest tests/test_service.py",
        "estimated_seconds": 45
      }]
    }
  }
}
```

路径必须属于准入的 Git 根目录；不会悄悄跨越嵌套仓库、worktree 或符号链接。`requires_shell`/`requires_write` 声明需求而非授予权限；analyze/think 不会因此得到 shell。非空检查命令也声明 shell 需求。`live_path_evidence` 引用已有 artifact IDs，仍是**有归属的证据，不是生产入口已执行的证明**。未声明的路径不会从自然语言中猜测。

验证阶梯累积：`candidate` 包含 targeted，`integration` 包含全部三阶段。准备时间加已知估计不得超过总 deadline；缺失估计仍为未知。Preflight 不执行命令。显式阶梯的 success 报告必须包含每个选中的 `check_id`、对应 `run_id` 和当前通过的 `check_runs`；原先失败的记录保留。reviewer 轮次成功不等于共享 submission 获得验收。

已知当前候选输入时，检查可声明现有 CheckScope 的 `scope`：实际 `kind`（`tree`、`commit`、`archive` 或 `content`）与 `digest`。其他字节的执行保留在审计历史，但不属于当前证据。未声明 scope 时，不同输入的模糊失败仍未解决。所有当前 criterion/role 组都必须通过；一个 pass 不能隐藏另一角色的当前失败。`result.verification` 和 `facts.checks` 评估声明的当前输入，`check_runs` 保留完整历史。`result.verification.plan_deviation` 列出阶梯之外的已记录工作：`unmatched` 为 `check_id` 未声明的执行，`repeated` 为已声明检查首次之后的重复执行，各带 `recorded_seconds` 和 `runs_with_recorded_duration`。阶梯只是准入下限，从未观察其余部分，因此该汇总只报告、不拒绝。`unmatched` 意为未纳入计划，而非多余：探索性执行、旧计划的检查和正当重试都会出现在那里；缺失的时长是未知，不是零；已记录的执行也未必是参与者运行过的全部命令。最多 50 项声明检查、200 条 run 记录；超限拒绝，不静默裁剪。

共享步骤的 `requirements`/`verification` 针对实现，`review_requirements`/`review_verification` 独立针对审查者。reviewer 写入需求无效。必需 shell-check 不会绕过 snapshot-only 模式或缺失授权；未完成检查应为 blocked/partial，不能静默豁免。

### 声明式验收证据

一份全绿的检查清单，完全可能与无人验证过的需求并存：这些检查是某个人记得声明的那些，而它们又充当了自己的分母。`acceptance_set` 把声明的验收标准变成分母。

在契约中以结构化形式给出同一份验收清单——文本必须与 `acceptance` 逐字一致且顺序相同，以免出现第二个事实来源——并为每条标准给出稳定的 `id`。内容包含多个分句的标准，把它们声明为 `obligations`：每项有自己的 `id`、文本，以及它应当在其中被验证的确切 `environment`：

```json
{"acceptance": ["演示中被勾选的任务带删除线，落到其插入顺序位置，分组计数重算，总计不变。"],
 "acceptance_set": {"set_id": "<uuid>", "revision": "<items 的 sha256>", "items": [
   {"id": "AC-FR01-04", "text": "演示中被勾选的任务带删除线，落到其插入顺序位置，分组计数重算，总计不变。",
    "obligations": [{"id": "strike", "text": "带删除线", "environment": {"browser": "webkit"}},
                    {"id": "position", "text": "落到其插入顺序位置"},
                    {"id": "counters", "text": "分组计数重算"},
                    {"id": "total", "text": "总计不变"}]}]}}
```

这条标准是**四个**证据单元，而不是一个。`VerificationCheck` 通过 `acceptance_refs` 声明它打算验证什么，多对多；而指向父标准的映射不为其任何一项声明的义务记分——否则一次针对四分句标准的检查就会被读作已覆盖。

revision 是集合的内容，不是你挑选的版本号：修改标准文本就会改变它，针对旧 revision 记录的证据仍作为历史可见，但不再是当前记分。检查同理：`check_revision` 把一次运行绑定到它所观察的那份声明，因此更换命令或映射不会保留旧的记分。

`result.acceptance_coverage` 每个单元一行，并把真正不同的情况区分开：无人映射的单元；已映射但阶梯未选中的检查；已选中却完全没有运行的检查；明确记为 `not_run` 的运行；当前失败；针对其他字节通过的运行；环境与要求不符的运行；环境根本未被记录的运行（未知，不等于匹配）；过期的 check revision；以及已映射检查的运行却未记录映射。这些情况并不互斥：同一个单元确实可能同时有声明、当前失败和一次更早的通过运行。

计划上的 `acceptance_coverage: "require_current_evidence"` 把这幅图景变成准入：只要还有任何一个已声明单元缺少适用的当前通过运行，成功报告就会被拒绝。默认仍为 `report_only`，它不拒绝任何东西。没有声明集合的严格请求会被拒绝，而不是悄悄降级；空集合报告 `not_assessable`，而不是空洞的合格。

未声明集合的任务报告 `assessment: "not_declared"`，附带验收字符串的数量以供定位，没有分母。这不等于零覆盖：为普通字符串编造标识，等于指控每一个既有调用方做过它从未做过的映射。

**它从不主张什么。** 该投影统计的是声明与运行。它并不确立：被映射的检查断言了正确的行为、声明的义务穷尽了该标准、或一次通过的运行意味着需求已满足——`semantic_sufficiency` 与 `acceptance` 在任何响应中都保持 `not_assessed`，即使每个单元都有当前通过。参与者可以声明一个其测试并不遵守的映射，任何 schema 都发现不了；投影让这条主张变得显式、可供审查——这与为它背书是两回事。

<a id="work-acceptance-coverage"></a>
**共享工作覆盖（自 3.14.0）。** `WorkStep.acceptance_set` 精确重复步骤 `acceptance`，`WorkPlan.acceptance_set` 精确重复计划的 `acceptance`，使用相同 `AcceptanceSet` 标识、obligations 与内容 revision。步骤 `verification`/`review_verification` 以及全局 `WorkPlan.verification` 沿用 `VerificationPlan`：check 的 `acceptance_refs`、`acceptance_coverage="report_only"|"require_current_evidence"` 与 `coverage_scope`。不引入第二份清单，也不拿 native 任务分母替换计划。

#### 新准入执行的操作者上限

**自 3.18.0 起提供，在操作者开启前保持关闭。** managed 授权一直用 `max_launches` 约束自身，但其他启动路径没有任何约束：新的任务 ID、未声明 `corrective` 链接的重新捕获、MCP 重启，都会从零重新开始。自动化账本为每个新准入的执行单元扣除一次准入——一次审查运行（含捕获、独立阶段与可能的比较）、一次 native 任务、一个团队步骤，或一次 managed 工作尝试——授权用尽后拒绝下一次。

```bash
python -m omp_tandem.work_daemon --project-root "$PWD" --state-dir … budget status
python -m omp_tandem.work_daemon … budget authorize --max-admissions 40
python -m omp_tandem.work_daemon … budget extend --expected-revision 1 --additional-admissions 20
python -m omp_tandem.work_daemon … budget disable
```

开启必须显式给出有限的 `--max-admissions`：没有默认上限，因为合适的数值取决于具体工作。一个已测量的项目一周内用掉 81 次审查运行，因此这里写死任何数值都会在别处拒绝正当工作。`extend` 提升当前授权的上限并保留已记录的消耗；在上一份授权仍有未完成准入时，替换性的 `authorize` 会被拒绝，消耗永不退回。没有任何东西会自动补充授权——新 ID、计划变更、重启都不会。用尽只拒绝**新的**准入：已准入的工作可以走完各阶段并保存结果，嵌套的 native 轮次归属于已准入的审查运行或尝试，不会重复扣除。preflight 不扣除任何额度。

拒绝为结构化的 `automation_budget_exhausted`，附带消耗、上限与延长路径。`budget status` 将 `enforcement` 报告为 `off` 或 `on`；已关闭的账本绝不会被呈现为仍在生效的保护，关闭是操作者的显式动作，而非授权悄然失效。

**它不是什么。** 它约束的是本插件自身的入口，而非任意进程。授权通过操作者 CLI 创建，worker 与 MCP 工具均无法触及，因此智能体无法通过请求为自己扩大自主权——但以同一操作系统用户身份运行的代码同样可以调用该 CLI。请将其视为消耗上限，而非人类已同意的证明。

**共享计划上的固定产品上下文（自 3.17.0）。** `WorkPlan.project_context_id` 把一份已发布快照固定到已商定的计划修订上，使需求随计划一起传递，而不是重新抄进自由文本 `context`。该 ID 必须已存在于本项目：没有 `latest` 解析，未知 ID 在 `create`／`propose` 阶段即被拒绝——早于任何工作被准入。实现尝试通过既有 capsule 与 `tandem_context_read` 获得该确切快照。**独立快照审查永远不会获得它**——`require_review_context_capture` 拒绝这种绑定，因此审查者的需求属于捕获内容，而非实时快照。`context` 仍是本地说明，不是产品政策。未固定任何内容的计划行为与此前完全一致，包括其已存储的操作 receipts。

`WorkCommand.check_runs` 仅供 `submit|report|accept|reject` 添加只追加的 `CheckRun`；参与者不能声明 `machine_observed`。保留精确标准/check 标识、计划修订、提交 commit 与 environment。局部 implementation/review 和全局义务分别评估；全局目标是最终集成提交，不是已接受步骤数。必需的 supervisor checks 必须在真实 grant 下完成；此路径的验收需要比较阶段。`next_actions` 反映实际 gates。

工作卡片的 `acceptance_coverage` 包含 `subject:{kind:"work",work_id,plan_revision}`、`global`、`steps:[{step_id,implementation,review}]`、`history:[{attempt_id,step_id,plan_revision,current_plan,current_submission,runs}]`、`stale_plan_attempt_ids`。`submitted_identity` 绑定 `submission_id`、`commit`、`tree_hash`、`plan_revision`；精确捕获的树可证明与提交 commit 相同的字节，无需在捕获前猜测未来 commit。用 `section="acceptance_coverage"` 读取完整历史，仍遵守独立阶段披露限制。全部视图（含 `full|plan|step`）可能分页；完整步骤通过 `section="step"`、`request.step_id` 和返回的 character/digest cursor 恢复。未知、未映射、陈旧、失败证据保持显式。默认 report-only；strict gate 约束 native stage report、监督器捕获输出、独立验收和审查最终确认，但不阻止诚实的 reject/partial/blocked。`semantic_sufficiency` 与 `acceptance` 保持 `not_assessed`：覆盖不是验收或应用。

行动描述使用 `tool="tandem_work"`、`arguments={request:{action,work_id,step_id?,expected_revision,submission_id?}}`，并以 `required_fields` 指出缺少的语义输入。这是当前前提，不是完整请求或授权；必须提供真实证据/决定，而非重放提示。

### 固定胶囊，而非每轮重复完整快照

`contract.context_options.delivery` 默认 `capsule`；`full` 显式包含所选快照全部内容。胶囊保留 required rule 的完整文本、来源、适用性，以及当前 accepted/rejected/deferred 决策文本和来源。`advisory_rule_ids`/`decision_ids` 可显式选择建议规则及 superseded 决策正文；未知 ID 在准入时被拒绝。

首次、变更及 fresh 上下文包含产品概览。继续同一快照时只保留不可变 ID/SHA 与必需不变量，不重复概览和示例。这**不假设 native compaction 保留了旧消息**。使用 `tandem_context_read` 按返回的 RFC 6901 `pointer`、`offset_bytes`、`next_offset_bytes` 读取遗漏内容。每页 4–16384 UTF-8 字节；拼接 `content` 后解析规范 JSON。reader 只能读取当前任务固定的快照，不接受任意最新版本或文件；协调者 MCP 形式还需 `task_id`。独立审查使用其声明的 review-reader。

受管尝试收到本步骤、完整必需全局限制/验收、准确依赖来源和带完整计划指针的有限概览；不重复其他步骤正文或作者报告。上下文字节减少不代表提供商费用按同比例减少。

不要把独立 `review_id` 与额外 `project_context_id` 组合：准入和消息构造均拒绝这一额外输入通道。所需要求/policy/context 应进入 review bundle。Comparison 必须已有该准确快照的完整成功结构化评估，且没有 recapture 要求；此条件在 conversation lease 内及插入事务中重新检查。

### 显式开始新会话

普通 `tandem_continue` 保持 `continuation="resume"`。新的独立交付物使用有限、带来源的 handoff：

```json
{
  "conversation_id": "REPLACE_WITH_SOURCE_CONVERSATION_UUID",
  "continuation": "fresh",
  "handoff": {
    "reason": "新的有限交付物",
    "summary": "此前边界已在固定提交上检查。",
    "remaining_goals": ["审查下一个服务入口"],
    "invalidated_assumptions": ["旧 FSM 不是当前运行入口"],
    "evidence_artifact_ids": []
  },
  "contract": {"goal": "检查下一处服务边界"}
}
```

旧历史不变。新 conversation/session 不使用 `--resume`，保存源任务 IDs 与 handoff 来源。mode、cwd、持久 policy 和已解析 model/thinking 不扩大；新目标不继承旧验收。显式 execution 覆盖仍需显式给出。外来 handoff artifacts、active/recovery claims、managed binding、源 review binding、不确定的旧执行及 provider-policy stop 都拒绝此路径。不会复制 token、grant 或 verdict。使用既有 operator/report-only reconcile 处理不确定执行；fresh 不是重试拒绝任务或伪造独立审查的方法。

### 修正复审与有界材料

新的 `ReviewRequest.corrective` 包含 `previous_review_id`、准确 `previous_code_fingerprint`、`open_findings: [{"finding_id": "...", "expected_revision": N}]`。ID 必须属于当前 scope 和先前快照；不会静默接受已变更的问题版本。新的不可变 manifest 列出新增/删除/改变的输入，并标记 `prior_exposed`。即使所选源码未变，也需要新评估；旧 verdict 不转移，作者材料仍遵守披露阶段。审查摘要与运行视图提供 `correction_round`：已声明链条的深度，首次审查为 1。只有已声明的链接才计入，因此未声明 `corrective` 的重新捕获会从 1 重新开始——轮次低不证明返工少，轮次高也不证明做了无用功。在再投入一轮之前，请与 `result.verification.plan_deviation` 一并阅读；这两个字段都不拒绝任何操作。

通过分页 manifest 读取 `corrective.finding_details`：固定所声明版本的原始标题、描述、位置、复现条件和证据，不复制作者修复理由或历史。只有绑定该 exact corrective snapshot 且显式引用 finding 的任务能跨会话更新/验证；review-run 还要匹配自己的 reserved stage slot。外来、未声明或过期修改仍被拒绝。

宽泛 candidate-suite 之前先检查 delta、未关闭 finding 和相邻入口/replay/stage 边界。这是显式约定的验证顺序，不是省略必需检查的权限。

Work summary/list 的增长区段采用分页，不再返回无限的剩余 ID 数组。`section` 和 `cursor` 与 `request` 同级；区段响应包含规范 JSON 文本片段 `content` 和 `next_cursor`，拼接后再解析。`section="blockers"` 包含卡片和步骤阻塞。修订、reader/stage 或区段内容变化都会使 cursor 过期。显式 `view=full|plan` 与 Markdown report 保留完整内容，是有意更大的请求。

分页引用提供可直接调用的 `arguments`，其中 `request` 与 `section` 位于正确的同级。将其作为工具参数并在下一页加入返回 cursor；不要把展示字段放入 `request`。

### 工作 runtime 与候选版本分离

Launcher 已使用 non-editable generations。开发 Tandem 自身时先运行 `python -I server.py --prepare`（返回 `key`、`python`），再通过 `--runtime-pin KEY` 显式固定已验证 generation。`--runtime-info` 查看选择；`--runtime-refresh` 为**未来**启动准备并固定当前 source；`--runtime-unpin` 恢复通常的跟随更新行为。过期/不安全 pin 被拒绝，不会静默切换；现有进程/generation 不被替换。

`python -I server.py --candidate --candidate-smoke --project-root /absolute/fixture` 在新的私有 state 中检查当前候选代码并输出本地诊断，不调用提供商。Candidate 拒绝继承 managed authority 或显式 live-state，禁用 legacy import/channel/webhook，返回保留的临时 state 路径。结束后只删除该 fixture 目录。真实 provider 检查需另行明确授权。

新 runtime 在迁移前检查数据库 schema；不能反向约束忽略 guard 的旧二进制。明确升级前停止/检查旧客户端并备份 state。不能因为源码 checkout 相同，就把候选程序指向用户工作数据库。

<a id="tasks-and-execution-modes"></a>
## 任务与执行模式

| 模式 | OMP 工具 | 典型用途 |
|---|---|---|
| `think` | 无项目／shell 工具；协作宿主工具仍可用 | 基于所提供上下文进行咨询和推理 |
| `analyze` | 读取／搜索／glob／网页搜索；无 shell、编辑或 LSP | 调查与审查；默认模式 |
| `work` | 分析工具，加上 edit/write/bash/LSP/todo | 经明确授权的实现与验证 |

`work` 允许无人值守执行，但不是沙箱。各工具的拒绝策略仍然生效。文件归属声明用于防止同一项目存储内的任务分配重叠，并不能阻止所有可能的文件系统访问。

`prompt` 和 `contract` **必须且只能提供其中一个**。以下是 `tandem_start` 参数示例；请替换为你自己的路径和文件名：

```json
{
  "cwd": "/absolute/project",
  "mode": "work",
  "contract": {
    "goal": "Fix repeated upload handling",
    "context": "The cause is established; investigate the proposed fix, not the entire system again",
    "scope": {"owned_files": ["src/upload.py"]},
    "constraints": ["Keep the public API", "Preserve concurrent changes"],
    "acceptance": ["Repeated uploads behave correctly", "The existing successful flow is preserved"]
  },
  "timeout_seconds": 1800,
  "question_timeout_seconds": 300
}
```

所负责文件必须使用 `cwd` 内明确的相对路径，不能包含 glob 模式或路径穿越。不要声明未经实际协商同意的文件归属。

新的 `tandem_start` 会创建新对话。`tandem_continue` 则在现有对话中创建新的任务／轮次。模式、cwd 和基础 `WorkPolicy` 保持不变；新的 `TurnContract` 会替换目标／上下文／验收标准，并提供仅本轮生效的约束。它不能更改文件归属或扩大基础策略的范围。

<a id="execution-and-accounting"></a>
## 执行配置与用量

`execution` 控制计算，不控制权限。`quick` 默认 `thinking=low`、600 秒；`balanced` 默认 `high`、1800 秒（`work` 模式为 3600 秒）；`deep` 默认 `high`、3600 秒。默认配置为 `balanced`，不是所有任务都固定使用 `high`。`mode` 与这些配置独立，选择更强模型或更深思考不会将 `think`／`analyze` 升级为 `work`。

**Deep 与 balanced 的默认推理级别同为 `high`，只是时限从 30 分钟增至 60 分钟，并非更高的 reasoning。** 选择前可查看工具参数说明和 `tandem_scope.execution_profiles`。目录展示默认值，不代表覆盖参数之后的 effective／actual 设置。

以下为 `tandem_start` 参数；路径应替换为实际项目：

```json
{
  "cwd": "/absolute/project",
  "mode": "analyze",
  "prompt": "只读取上传实现，比较重试策略，不编辑文件。",
  "execution": {
    "profile": "quick",
    "thinking": "low",
    "timeout_seconds": 900
  },
  "timeout_seconds": 1200
}
```

本例最终时限为 1200 秒：显式顶层 `timeout_seconds` 优先于 `execution.timeout_seconds`，后者优先于所选配置的时限。可用 `execution.model` 显式选择已在 OMP 中配置且实际支持的模型标识；不填写时沿用配置，不需要假设任何提供商或凭据。

后续轮次继承实际生效的设置，除非覆盖。显式切换 `profile` 会应用该配置的思考强度和时限；同一对象中的显式字段再覆盖它们。例如 `tandem_continue`：

```json
{
  "conversation_id": "<上一轮返回的 conversation_id>",
  "prompt": "深入分析刚才保留的两种方案，说明证据与未决边界。",
  "execution": {"profile": "deep"}
}
```

OMP 会核对实际模型及其支持的思考等级。模型不支持所请求设置、将设置限制为另一等级或未能应用时，会如实失败，而不是悄悄声称已按请求运行。

普通结果包含 `execution={requested,effective,actual}` 和 `usage={task,conversation}`。分别检查请求、生效配置和实际观测值；`actual` 缺失时不要把请求模型当作实际模型。`usage.task` 只计本轮，`usage.conversation` 累加互不重叠的轮次，包含独立审查与比较阶段，不重复累加原生累计会话统计。

每个范围都有 `tokens.input`、`output`、`cache_read`、`cache_write`、`total` 和 `cost`。每项指标的对象包含 `value`、`known_subtotal` 和 `status`。以下只是**指标形状示例，不是一次实际运行或报价**：

```json
{
  "complete_metric": {"value": 120, "known_subtotal": 120, "status": "complete"},
  "partial_metric": {"value": null, "known_subtotal": 80, "status": "partial"},
  "unknown_metric": {"value": null, "known_subtotal": null, "status": "unknown"}
}
```

`partial` 的已知小计不是完整总数；缺失数据保持 `unknown`／`null`，不能当作零。`coverage` 描述事件覆盖情况，不保证每项指标完整。费用来自 OMP 原生报告，不是账单，也不会根据模型名称虚构价格；缺失或零价目录不能证明免费。时间与模型来源也应按结果实际报告解释。

这些用量只覆盖 OMP 工作轮次，**不包含外部协调者**的推理、最终整合或全部工作流费用。高层审查场景另以 `usage.peer` 汇总本次阶段，并明确返回 `coordinator=null`、`total_cost=null`；不能把原生阶段费用冒充整个协作过程的总价。整个工作流的耗时、人力和协调者费用需在宿主侧另行记录，见[比较基准准备](#benchmark-and-case)。

<a id="snapshot-reviews"></a>
## 不可变快照审查

首次审查优先使用下列高层场景。它复用 `ReviewRequest`，由代码完成捕获、独立判断和可选的一次比较。需要逐轮控制时，后面的 `tandem_review`／`tandem_start`／`tandem_continue` 底层流程仍然可用。

<a id="review-run"></a>
### 高层只读审查场景

四个操作都调用 **`tandem_review_run`**。以下路径、需求与作者材料是教学输入，不是已验证的案例；替换为自己的实际项目材料。启动示例审查全部暂存变更，并显式补充两份未改动的索引文件：

```json
{
  "action": "start",
  "request_key": "upload-staged-review-001",
  "request": {
    "requirements": "相同上传请求重试不得生成第二份记录；正常上传仍可自动完成。",
    "criteria": ["核对幂等键范围与调用方约定", "将证据、假设和缺失上下文分开"],
    "source": "staged",
    "base": "HEAD",
    "context_paths": ["src/upload_client.py", "tests/test_upload_contract.py"],
    "author_proposal": "在请求边界增加幂等键。",
    "author_rationale": "避免重试生成重复记录，同时保留正常自动流程。",
    "external_boundaries": ["不包含生产数据库与外部存储服务的运行状态"]
  },
  "execution": {"profile": "quick"},
  "budget_seconds": 600,
  "compare": true,
  "wait_seconds": 25
}
```

`request` 与底层捕获 API 使用相同的 `ReviewRequest`。路径相对绑定的项目根目录；省略 `paths` 表示所选来源的全部变更，也可显式限定变更路径。无需传入 `cwd`、`mode`、`review_stage` 或自己创建 `review_id`。

- **总预算：**公开参数名为 `budget_seconds`，默认 600 秒，MCP 接口允许 10–7200 秒；覆盖本次受理后的捕获／启动、两个阶段和等待澄清时间，不是每阶段各给一份预算。
- **每阶段配置：**`execution` 仍有自己的 profile／显式超时上限，每次派发按该上限和总预算剩余时间中的较小值限制。增加总预算不会自动提高 `quick` 的每阶段时限；`deep` 也不能越过总预算。`wait_seconds` 为 0–1200，默认 25，只控制一次调用等待多久，不延长运行期限。
- **轮数：**默认 `compare=true`，但只有保存了非空作者方案或论据，且独立阶段为 `completed`、结构化报告为 `success`，才进入**一次**比较。无作者材料或 `compare=false` 时只有独立一轮。前者从运行开始就报告 `comparison_requested: true` 和 `comparison_skipped` 原因，因此不会把缺失的比较误当作未请求；`compare=false` 时两个字段都保持为空。最多两轮，不做第三轮共识整合。`partial`／`blocked` 不会触发比较。
- **无变更：**捕获中没有已选变更时，返回 `status=no_changes`、`phase=capture`，不调用模型；仅补充上下文也不能启动空审查。
- **权限：**两个阶段均为 `think`，只读保存的材料。场景不派发 `work`、不执行 shell／测试、不自动应用建议，也不将模型结论自动视为有效缺陷。`checks[].command` 只是已提供证据的标签，不会执行。

捕获由独立受控进程执行，不持有控制器全局锁。取消或截止时间会停止其进程组；发布事务再次验证所属实例、保留 ID 和期限。迟到的捕获不能成为 `no_changes` 或启动下一阶段。每个 MCP 所属实例最多四个捕获槽位，满额明确拒绝，不建立隐藏队列。这是生命周期控制，**不是操作系统沙箱**；底层捕获仍使用自身的逐操作限制，而非场景总预算。

若快照发布暂时占用共享写入门控，取消可能返回仍活动的持久状态，以及 `stop_pending` 和 `next_action="wait"`。继续轮询同一 `run_id`：待持久化的停止请求会阻止下一阶段，但尚不等于已保存的终态取消。状态读取与捕获期限监督仍可运行。通知确认也不等待发布锁，后续观察可以再次确认相同事件。

保存返回的 `run_id`。等待时反复调用 **`status`，不要再次 `start`**：

```json
{
  "action": "status",
  "run_id": "<start 返回的 run_id>",
  "wait_seconds": 25
}
```

`request_key` 是同一所属 MCP 实例（owner）内一个逻辑请求的稳定键，非空且最长 200 字符。同一键和同一规范化请求／配置／预算／比较开关返回同一 `run_id`；不同载荷冲突，不能当作悄悄更新快照。它不是跨重启的全局去重键。旧 owner 失效后，未完成运行变为 `interrupted`，不会重放捕获或已保留的阶段；先读取旧 `run_id`，有意重开工作时使用新的逻辑请求。MCP 宿主关闭后不会成为脱离宿主继续运行的后台作业。

#### 以文件发送请求（自 3.20.0 起）

由规格、计划与决策拼装出的契约不必再逐字写进工具调用。用普通代码把同一个 `ReviewRequest` 写成 JSON，放在启动项目内的任意位置，用它代替 `request`：

```json
{
  "action": "start",
  "request_key": "prepared-commit-review-1",
  "request_file": "build/review-request.json",
  "request_sha256": "<该文件原始字节的 sha256>"
}
```

`request` 与 `request_file` 必须且只能提供一个；带 `request_file` 时 `request_sha256` 必填，不带时则被拒绝。该文件以与所选源文件相同的不跟随链接的有界读取方式读取一次，核对摘要，按严格 UTF-8 解码，解析为一个不含重复成员的 JSON 对象，然后冻结。之后它就是普通请求：物化后的契约、捕获以及全部已存身份都与传输方式无关，因此同一请求以内联方式和以文件方式发送会产生相同的规范化载荷。此后编辑或删除该文件都不会改变已接受的运行；同一键与同一摘要的精确重复会直接返回该运行，根本不再打开文件。运行视图中的 `request_transport` 为文件请求记录 `path`、`sha256` 与 `bytes`，内联请求则没有该字段。

这省去的是协调者的誊抄，而不是审查者的阅读：同样的材料仍要读，仍要花同样的代价。摘要说明的是载入了哪一份导出，而不是其内容完整或具有权威性。

#### 不完整的审查还缺什么

独立阶段无法接受自由文本，因此它提出的澄清会被记录，阶段继续直到给出 `partial` 或 `blocked` 报告。终态运行以及任务详细结果上的 `blocked_on` 会说明当时请求了什么：

```json
{"blocked_on": {
  "count": 1, "kinds": ["context_required"], "requires_new_capture": true, "reply_allowed": false,
  "items": [{"question_id": "...", "task_id": "...", "stage": "independent", "kind": "context_required",
             "question": "...", "context": "...", "requested_paths": ["specs/context.md"],
             "requested_material": ["完整的计划正文"], "reason": "...", "parse_status": "parsed",
             "requires_new_capture": true, "reply_allowed": false, "recovery_action": "new_capture",
             "next_step": "..."}]}}
```

`count`、`kinds`、`requires_new_capture`、`reply_allowed`、`truncated` 与 `reader` 在响应压缩后仍然保留，`findings_counts` 同样如此：一次不完整但确实产出了发现的评估，绝不会看起来一无所获。过大的正文会移入 reader，并置 `items: []` 与 `truncated: true`。`parse_status` 区分三种情况：上下文没有提出任何请求（`absent`）、本版本无法识别（`unrecognized`）、根本不是 JSON（`invalid_json`）——空列表绝不冒充解析失败。

被请求的路径是审查者的请求，而非已授权的范围：是否加入由调用方决定，而且这份记录并不证明再无其他缺失。对独立阶段或缺失的捕获，`recovery_action` 为 `new_capture`；对别处已过期或未解决的问题则为 `resolve_then_new_task_or_attempt`——那类问题在本次运行之外作答，再带入一次新的、获授权的尝试。

若某次捕获与先前那个"结束时仍缺少上下文"的运行等价，则在任何审查者启动之前即被拒绝：状态为 `context_required`，`next_action` 为 `"supply_context"`，并指明那次运行。相同的输入无法提供它所缺的材料，换一个 `request_key` 也修不好捕获。其他任何等价的捕获都会被允许，只报告 `prior_equivalent_run`：相同的字节并不是被缓存的结论，第二次阅读可能发现第一次漏掉的东西，而这是否值得其开销由调用方决定，不由插件决定。

若返回 `status=waiting_input` 和 `question`，使用该运行**当前问题**的实际 ID 回答：

```json
{
  "action": "reply",
  "run_id": "<同一 run_id>",
  "question_id": "<当前 question 中的 question_id>",
  "answer": "<针对该问题的真实回答；不要编造缺失的源文件或测试结果>",
  "wait_seconds": 25
}
```

相同的已回答问题和完全相同的答案可幂等重试；不同、过期或不属于当前问题的回复会被拒绝。澄清不重置总预算，也不授权读取快照之外的实时文件。发现必要文件缺失时，应明确提问／报告阻塞，并用扩大后的 `context_paths` 创建新快照和新逻辑请求，而不是将旧审查暗中变成实时调查。

停止当前运行：

```json
{
  "action": "cancel",
  "run_id": "<同一 run_id>",
  "wait_seconds": 0
}
```

取消先阻止后续阶段，再请求取消当前子任务，已生成的阶段回答仍可读取；它不是撤销操作。`status`／`reply`／`cancel` 不接收 `request`、`request_key`、`execution`、`budget_seconds` 或 `compare` 等创建参数。

**如何阅读响应：**

| 字段 | 解释 |
|---|---|
| `run_id`、`review_id`、`task_id` | 场景、不可变快照、当前／最后阶段任务的 ID；捕获阶段可能没有任务 ID |
| `status`、`phase`、`outcome`、`error` | 运行状态、`capture`／`independent`／`comparison` 阶段、结构化判定和错误；`completed` 本身不证明 `success`，更不证明代码正确 |
| `independent`、`comparison` | 有界阶段投影或 `null`；通过返回的 `readers` 和 `tandem_read_result` 读取完整 **`answer`** 与报告，不只读 `summary`。完整答案已保存，不必重新审查来获取全文 |
| `question`、`findings` | 当前待答问题，以及按 `independent`／`comparison` 分组的发现；仍需协调者判断证据与有效性 |
| `applicability` | 所选来源及观察时刻的快照适用性，不是整个环境、后续工作区或生产系统的正确性保证 |
| `created`、`deadline`、`elapsed_seconds` | 受理时间、总截止时间和**本次受理运行**的耗时；不包括受理前协调者的准备，也不是整个用户工作流时钟 |
| `usage` | `scope="OMP worker turns only; excludes coordinator usage"`，`peer` 汇总阶段用量，`coordinator=null`、`total_cost=null`；未知不是零 |

运行中的 `starting`／`running` 响应返回紧凑的 `stage_statuses` 和 `full_result_pending`，避免重复长答案。终态结果展示 `independent`／`comparison` 投影及完整数据 reader；`waiting_input` 提供问题和相关阶段信息。截断/省略会明确标记，不把预览当全文。

代码负责保存首次完整回答、执行阶段门槛和轮数／预算限制、汇总结果并观察适用性；协调者负责阅读原文、保留分歧、选择方案或有区分力的检查。场景不会代替协调者整合，也不会把双方一致当作真相。后续实际实现仍需独立授权。

<a id="review-context"></a>
### 补充未变更的上下文

`context_paths` 可为高层 `request` 或底层 `tandem_review(action=create)` 显式加入未变更的调用方、接口和测试文件。这些文件与变更一起保存，不是“允许模型以后随时读取”的路径清单：

- `source="staged"` 从 **Git 索引**读取上下文；`source="worktree"` 从**工作区**读取。不能用工作区版本悄悄补足 staged 审查。
- 清单标记 `role=change` 或 `role=context`，并返回 `change_count`、`context_count`、`context_paths`。上下文参与保存的字节／指纹和适用性观察，但不会伪装成被审查的变更或增加 diff。
- 在所选来源中不存在的必要上下文会明确报错。Git 项目中已变化但没有被选为变更的 context 路径也会被拒绝；如需审查它的变化，应将其显式纳入 `paths`，或有意选择包括它的变更集合。
- 文件总数和字节限制合并计算，仍为最多 256 个文件、每文件 4 MiB、保存内容总计 16 MiB，不是另给上下文一份额度。
- 捕获后才发现缺失上下文，应保留阻塞／问题，明确扩大材料并重新捕获；新 `review_id` 必须重新独立判断，不能借旧快照的成功直接进入比较。

以下保留逐步底层 API，供需要手动编排的协调者使用。示例中的路径、检查输出和论据为教学数据，请换成真实材料；后续 `<...>` ID 必须替换为前一次响应中的实际值。

### 1. 捕获需求、代码与证据

调用 `tandem_review`：

```json
{
  "action": "create",
  "request": {
    "requirements": "相同上传请求重试不得生成第二份记录；正常上传仍可自动完成。",
    "criteria": ["核对去重键的有效范围", "区分已证实缺陷与需要运行验证的假设"],
    "base": "HEAD",
    "paths": ["src/upload.py", "tests/test_upload.py"],
    "checks": [{
      "name": "上传回归检查",
      "command": "uv run pytest tests/test_upload.py -q",
      "output": "教学示例：2 passed；请替换为实际保存的输出",
      "source": "协调者提供的检查记录"
    }],
    "author_proposal": "在请求边界增加幂等键。",
    "author_rationale": "希望避免重试生成重复记录，同时保留正常自动流程。",
    "external_boundaries": ["未包含生产数据库配置与外部存储服务状态"]
  }
}
```

返回不可变 `review_id`、`source`、`code_fingerprint` 和范围元数据。`request.source="worktree"` 为默认值，比较工作区内容与基准；`source="staged"` 只比较 Git 索引与基准。省略 `paths` 时，worktree 选择当前未忽略的变更（含未暂存及新文件），staged 只选择 index/base 差异；显式路径也从所选来源读取。非 Git 项目只支持 worktree，且需显式路径。

只审查已暂存的提交内容：

```json
{"action":"create","request":{"requirements":"只依据原始需求审查已暂存的提交内容。","source":"staged","base":"HEAD"}}
```

Staged 模式的 `selected`、文件模式、变更类型及 diff 均来自索引；捕获、重试和 `assess` 都不读取工作区文件。后续未暂存修改及 untracked 文件不会混入；已暂存删除的文件即使在工作区重建，仍视为删除。暂存变更为空时返回零个文件，不必启动空审查。

新快照和指纹记录来源；缺少该字段的旧快照按 worktree 解释，不重写其保存内容或哈希。保存的内容包括所选来源、基准和索引的字节／模式／哈希，以及 diff、需求、标准和提供的检查记录。仍限制为 256 个文件、每文件 4 MiB、共 16 MiB；所选子模块和未合并条目明确拒绝。有限重复读取不是文件系统事务，不能保证整个环境不可变。

**捕获不会运行 `command`，更不会自动执行测试。** 所有提供的检查都标为 `verified=false`、`provenance=supplied_not_executed`。可选 `checks[].code_fingerprint` 必须为实际来源的 64 位小写 SHA-256；匹配只表示与提供指纹的关联，不证明检查执行或通过。没有指纹时关联为 `unknown`，不能借用旁边的代码内容将其升格为已验证。

### 2. 独立判断，只读已保存材料

调用 `tandem_start`，不要把作者方案再复制进提示词：

```json
{
  "cwd": "/absolute/project",
  "mode": "think",
  "review_id": "<捕获返回的 review_id>",
  "review_stage": "independent",
  "execution": {"profile": "balanced"},
  "prompt": "通过 tandem_review_read 阅读需求、标准、清单、diff、相关文件和检查记录。先独立判断；分别报告证据、假设和未覆盖边界。不要读取作者方案。"
}
```

绑定 `review_id` 的任务**必须使用 `think`**，默认阶段为 `independent`。工作进程的 `tandem_review_read` 绑定当前任务与阶段，只能读取保存材料，没有实时项目文件或 shell 工具。作者材料在独立阶段不可访问；它不会提供绕过阶段的隐藏读取入口。

协调者可用 `tandem_review(action=read)` 查看清单或分页材料：

```json
{
  "action": "read",
  "review_id": "<review_id>",
  "section": "selected",
  "path": "src/upload.py",
  "offset": 0,
  "limit": 16000
}
```

可读 section 为 `manifest`、`requirements`、`criteria`、`diff`、`selected`、`base`、`staged`、`checks`、`repository`、`author`。文件 section（`selected`／`base`／`staged`）以及 `repository` 接收 `path`。遵循 `next_offset`，直到为 `null`；偏移按返回文本字符计数，二进制内容按 `encoding=base64` 解释。`author` 必须显式 `reveal_author=true`；独立阶段不要提前读取后传给协作者。

`section="repository"` 可打开被审查提交中的任何其他已提交文件，或列出目录（不带 `path` 时为根目录）。审查者可自行读取快照未包含的调用方、依赖和配置，因此缺少相邻文件不再使审查以 `partial` 结束。提交审查读取该提交；工作区和暂存区审查读取捕获时的 `HEAD`，并拒绝快照之外有未提交更改的路径。绝不读取实时文件、未跟踪文件或子模块。打开的文件随审查保存（最多 256 个文件、16 MiB），列在 `repository_reads` 中，并可作为发现的位置。如果 `tandem_ask` 请求此类文件，它会返回 `readable_now`，而不会关闭该阶段。审查者被要求不要在其中寻找作者的方案，但已提交到仓库的方案是可读的。

### 3. 完成后比较作者方案

等待并读取第一轮完整答案，保留原文。只有同一对话已完成**同一 `review_id`** 的独立评估，且返回结构化 `success` 后，才可调用 `tandem_continue` 进入比较：

```json
{
  "conversation_id": "<独立任务返回的 conversation_id>",
  "review_id": "<同一 review_id>",
  "review_stage": "comparison",
  "prompt": "现在读取保存的作者材料，与已保留的独立判断比较。说明哪些结论改变、依据是什么，以及仍未解决的分歧；不要改写第一轮答案。"
}
```

比较阶段可显式读取作者材料；协调者的对应调用为：

```json
{"action": "read", "review_id": "<review_id>", "section": "author", "reveal_author": true}
```

代码或上下文已经泄露作者思路时，承认可能的锚定影响，不声称绝对盲审。捕获新快照会产生新 `review_id`，必须重新从独立阶段开始，不能复用旧快照的比较资格。

对 staged 快照，后续未暂存修改不影响适用性；所选索引条目变化会使其过时。快照之外新增的 staged 路径不会自动获得审查覆盖；若要判断整个已变化的候选提交，应重新捕获。

### 4. 观察适用范围

调用 `tandem_review`：

```json
{"action": "assess", "review_id": "<review_id>"}
```

| `status` | 含义 |
|---|---|
| `current_selected_state` | 观察时所选文件、暂存内容和所捕获 Git 身份仍匹配 |
| `stale` | 所选文件或暂存内容已改变 |
| `previous_version` | 文件仍匹配，但 HEAD 或基准引用已改变 |
| `unknown` | 无法可靠观察相关范围；应阅读 `unknown` 明细 |

结果的 `review.applicability` 绑定该快照和观察时刻，不是实时工作区或整个系统正确性的保证。`whole_environment_immutable` 仍为 `false`。过期、无法观察或后续修复不会重写第一轮保留答案。

<a id="finding-lifecycle"></a>
## 问题生命周期

`tandem_findings` 将具体问题绑定到审查快照与对话；稳定 UUID `finding_id` 用于更新，对话内稳定 `number` 便于人类引用。创建时 `location.path` 必须出现在原始快照清单中。原始位置始终指向原始快照，不会随代码移动。历史只追加，不覆盖先前证据。

以下教学示例创建假设；实际调用应使用真实证据：

```json
{
  "action": "create",
  "conversation_id": "<审查 conversation_id>",
  "review_id": "<原始 review_id>",
  "finding": {
    "title": "并发重试可能产生重复记录",
    "description": "检查与写入分离时，两次请求可能同时通过存在性判断。",
    "location": {"path": "src/upload.py", "start_line": 40, "end_line": 52},
    "reproduction_conditions": ["同一幂等键的两次请求并发进入检查与写入之间"],
    "evidence": ["教学示例：保存的 selected 内容显示先查询再独立插入"],
    "reason": "尚缺并发运行证据，先记录为假设",
    "validity": "hypothesis"
  }
}
```

`validity` 与 `resolution` 是两条独立轴。创建时有效性只允许 `hypothesis` 或 `confirmed`；修复声明不会把假设变成已确认，也不会把已确认问题变成被否决的问题。

| `change.action` | 作用与前提 |
|---|---|
| `note` | 添加理由／证据，不改变有效性或修复状态 |
| `confirm` | 将假设变为 `confirmed`，必须有证据 |
| `reject` | 以证据否决问题，变为 `rejected`；修复状态回到 `open` |
| `reopen` | 重新打开；被否决的问题先回到 `hypothesis` |
| `claim_fixed` | 仅限 `confirmed` 且 `open`，附证据后变为 `claimed_fixed`，不是验证通过 |
| `verify_fixed` | 仅限 `confirmed` 且 `claimed_fixed`，附证据及已完成、结构化结果为 `success` 的验证任务后变为 `verified_fixed` |

**一次调用关闭发现。**在纠正审查中，审查者为每个已声明的发现添加一条带 `fix_assessment`（`holds`、`incomplete` 或 `not_assessed`）的 `note`。该结论只被记录，不改变发现状态。完成的运行会返回 `findings_followup`，包含计数和准确的后续请求。`tandem_findings(action="settle", task_id=...)` 在一个事务中关闭审查者评为 `holds` 的全部发现：按相同规则、使用审查者的证据记录同样的 `claim_fixed` 和 `verify_fixed`；其余项连同原因在 `skipped` 中返回。`tandem_findings(action="carryover", review_id=...)` 列出该审查所含文件中更早的未解决发现，并分组为可直接使用的 `corrective` 对象。`file_changed_since` 仅表示文件字节已变化，不表示缺陷已修复。调用 `settle` 前请先阅读审查；决定权在您。

每次更新都要提供最新 `expected_revision`、当前或更新快照的 `change.review_id`、`reason`。`confirm`／`reject`／`claim_fixed`／`verify_fixed` 必须有非空 `evidence`。例：已经实际获得复现证据后调用：

```json
{
  "action": "update",
  "finding_id": "<finding_id>",
  "expected_revision": 1,
  "change": {
    "action": "confirm",
    "review_id": "<原始 review_id>",
    "reason": "已检查并发复现证据",
    "evidence": ["替换为实际复现记录及其来源"]
  }
}
```

完成经授权的修复后重新捕获快照。读取问题的最新修订号，再声明修复：

```json
{
  "action": "update",
  "finding_id": "<finding_id>",
  "expected_revision": 2,
  "change": {
    "action": "claim_fixed",
    "review_id": "<修复后新 review_id>",
    "reason": "修复版本已捕获，仍需独立核对",
    "evidence": ["替换为实际修复位置与验证材料来源"]
  }
}
```

接着在**同一对话**中为该修复快照开始新的 `independent` 审查轮次：

```json
{
  "conversation_id": "<同一 conversation_id>",
  "review_id": "<修复后新 review_id>",
  "review_stage": "independent",
  "prompt": "针对该问题核对修复快照和已保存的复现证据，明确仍未覆盖的环境。不执行实时测试，也不自行宣称已完成本轮。"
}
```

等它实际 `completed`，且结构化报告 `outcome=success`，协调者阅读并核对证据后才可提交；`partial`／`blocked` 的已完成轮次不能认证修复：

```json
{
  "action": "update",
  "finding_id": "<finding_id>",
  "expected_revision": 3,
  "change": {
    "action": "verify_fixed",
    "review_id": "<修复后新 review_id>",
    "reason": "已核对该快照已成功完成的结构化验证结果",
    "evidence": ["替换为验证结果中实际支持修复的证据"],
    "verification_task_id": "<同一对话、绑定该快照且成功完成的验证任务 ID>"
  }
}
```

示例修订号仅适用于没有其他更新的上述顺序；发生冲突时先读取现状，不能盲目递增重试。`verification_task_id` 仅用于 `verify_fixed`。工作进程不能在自己的任务完成前拿本轮验证自己。系统检查任务关联、完成状态和结构化 `success`，并不自动证明证据内容为真；协调者仍需审阅证据。历史 `verified_fixed` 只针对所引用快照，不保证实时环境已修复或任意外部操作正确。

用 `{"action":"get","finding_id":"<finding_id>","offset":0,"limit":50}` 分页读取历史，或用 `{"action":"get","conversation_id":"<conversation_id>","number":1}` 按稳定人类编号读取。历史分页依据 `history_offset`、已返回条数和 `history_total` 继续。`list` 返回分页摘要，例如 `{"action":"list","conversation_id":"<conversation_id>","offset":0,"limit":50}`；可按 `review_id` 筛选，或单独按 `task_id` 筛选，后者不能混用对话／审查筛选。列表分页遵循 `next_offset`。

快照任务的 `TaskOutcome` 可带 `findings`（上述 FindingDraft 数组）和 `finding_updates`（包含 `finding_id`、`expected_revision`、`change` 的数组）；普通备注或自由文本中的“已修复”不会代替生命周期转换。

<a id="product-knowledge-and-decisions"></a>
## 产品知识与决策

`tandem_project_context` 发布不可变的产品快照，内容包括产品摘要、组件、规则、示例、来源和决策。系统不会根据仓库名称自动编造快照。

以下发布示例使用的是**虚构的教学数据**，并不是你实际产品的规则：

```json
{
  "action": "publish",
  "context": {
    "project_id": "example-product",
    "product_summary": "A sample product with an automatic normal upload flow",
    "components": ["upload"],
    "rules": [{
      "id": "UX-01",
      "text": "Normal uploads do not require an extra manual confirmation",
      "requirement": "required",
      "applies_to": ["upload"],
      "source": "Teaching example; replace with a confirmed source",
      "positive_examples": ["The authorized flow completes automatically"],
      "negative_examples": ["Every ordinary upload requires manual approval"]
    }],
    "decisions": [{
      "id": "D-01",
      "text": "Use a substring match as a path ownership boundary",
      "status": "rejected",
      "source": "Teaching example of a rejected proposal"
    }]
  }
}
```

- 规则为 `required` 或 `advisory`；每条规则／决策都需要来源。
- 决策状态：`accepted`、`rejected`、`deferred`、`superseded`。
- `supersedes` 引用快照中的另一项决策；循环引用会被拒绝。
- 规则／决策 ID 在快照内必须唯一。
- 来源 URL 不会被自动抓取，也不能证明其旁边写出的断言。

启动工作时，将返回的 `context_id` 作为 `project_context_id` 传入。更新已有 `project_id` 时，必须提供其当前的 `expected_revision`，以防止不同作者的修改悄悄冲突。

发布快照不会更新正在运行的任务。后续轮次会继承完全相同的快照，除非显式改为同一产品的另一修订版。切换产品需要新建对话。

OMP 默认收到固定胶囊，包含完整必需不变量和读取其余数据的 reader；`context_options.delivery="full"` 显式包含完整快照。它可以提议修改，但没有发布快照的宿主工具。报告使用 `rule_references`/`decision_references` 引用已知规则与决策；未知 ID 被拒绝，有效引用也不证明结论。参见[精简上下文](#context-efficient-work)。

<a id="project-isolation"></a>
## 项目隔离

命名空间由规范化项目根目录的哈希确定，而不是插件安装路径、模型选择、Git 分支或产品名称。

- 不同项目根目录拥有独立的任务、对话、产物、快照和事件队列。
- 同一根目录中的多个协调者可以有意通过共享项目存储协作。
- 新任务的 `cwd` 绝不会选择或切换历史记录的命名空间。
- 外部命名空间的 ID 不能用于读取、回复、取消、继续或恢复另一命名空间的数据。
- 同一个 `project_id` 可以在不同命名空间中独立存在。

<a id="trusted-client-binding"></a>
### 可信客户端绑定

操作者显式指定的 `--project-root` 具有最终权威。否则：

- **Claude Code：**使用其导出的 `CLAUDE_PROJECT_DIR`。
- **Codex：**服务器声明支持 `codex/sandbox-state-meta`；它在首次工具请求时，根据客户端生成的 `sandboxCwd` 文件 URI 延迟完成绑定。后续请求的根目录缺失或发生变化时会被拒绝，而不是重新绑定现有连接。
- **其他宿主：**支持一个无歧义的 `roots/list` 根目录。多个未标记根目录需要操作者显式指定根目录。非插件启动可以使用其原始 cwd。
- **未知的插件工作区：**无法确定时拒绝访问。可移植插件进程通常从插件目录启动；服务器绝不会猜测该目录就是用户项目。

`tools/list` 可以在不打开未知项目数据库的情况下提供服务。调用 `tandem_scope` 可检查 `project_root`、`scope_id` 和 `root_source`。

Claude 的额外目录授权会在每个新轮次开始前通过 `roots/list` 重新读取。Codex 的沙箱元数据用于身份识别，并不会被重新实现为操作系统权限引擎。额外的文件系统授权不会开放另一项目的历史记录。如果客户端改变了已绑定连接的工作根目录，请为目标项目重新连接，或有意配置一个稳定的操作者根目录。

如果希望嵌套仓库彼此隔离，不要从同一个宽泛的父目录启动两个窗口。不要将某个固定项目的 `--project-root` 放入供无关项目共用的全局注册中。

默认数据布局：

```text
~/.local/state/omp-tandem/
  projects/<scope_id>/
    scope.json
    tasks.sqlite3
    sessions/
    channels/
  worker-slots/
  transfers/
```

默认情况下，数据存放在当前主机／用户本地。Git 不会同步运行时历史。不同根路径／工作树具有不同命名空间；桥接服务不会猜测移动后的文件夹应继承另一命名空间。

<a id="explicit-context-sharing"></a>
## 显式共享上下文

要将选定的产品知识从 A 共享到 B：

1. 在 A 中，使用 B 的实际根目录调用 `tandem_export_context(context_id, target_project_root)`。
2. 仅在用户确实有意共享时，将生成的 `transfer_id` 交给 B。
3. 在 B 中调用 `tandem_import_context(transfer_id, expected_revision)`。
4. 为 B 的任务使用新的本地 `context_id`。

仅传递选定的快照及其直接引用的证据，不传递任务、对话、问题或事件。上下文／证据 ID 会重新生成，引用也会重新映射。导入的证据属于快照，而不是某个虚构任务。

导出内容绑定到接收方。第三个项目不能代替 B 导入；来源 ID 仍不可访问。导入是原子操作，会考虑修订版本，且对同一传递 ID 具有幂等性。来源信息会保留，但导入**不代表批准**，也不会授予任何工具权限。

此机制仅限于同一个状态基目录内的本地共享。传递包会一直保留到操作者删除，没有自动过期机制。应将包内容和传递 ID 视为敏感信息，而不是公开下载链接。

<a id="team-mode"></a>
## 交互式团队模式

`tandem_team` 执行开发、研究、写作或审查计划，不替代 `tandem_work` 的版本化验收、
worktree 或独立后台授权。检查已加载 runtime 的 `tandem_scope.team`；此功能自 3.12.0 起提供，3.11.0 不含。

计划包含 2–16 个使用现有 `TaskContract` 的步骤；依赖必须无环，并且唯一最终整合步骤
直接或间接依赖所有其他步骤。`max_parallel` 默认 3、最多可设 4；自 3.14.0 起最多启动三个普通轮次，第四槽保留给协调。
`budget_seconds=1800` 覆盖分类、启动、执行及等待决策；它是时间上限，不是硬性账单上限。

模型池**仅保留 OMP `get_available_models` 返回的 `openai-codex` 订阅模型**。
OpenRouter、普通 `openai` API 及其他提供商在 Jev 或协调者看到目录前已被排除。
`action="models"` 只运行元数据探测，不发送推理提示；目录不证明剩余配额或模型质量。
没有可用订阅模型会阻止执行，而不会回退到另一个提供商。

存在 `OPENROUTER_API_KEY` 时，Jev 自动可用。默认 `--jev auto`，也可使用
`OMP_TANDEM_JEV=auto`；`--jev off` / `OMP_TANDEM_JEV=off` 关闭所有 Jev 访问。
该密钥用于 Jev 顾问，不用于工作模型。自动分类仅发送团队目标、步骤标题/目标及公开模型
事实，不读取契约上下文、约束、源码、产物或历史用于导出。目标文本仍可能含秘密；
这不是自动脱敏。使用 `model_selection="coordinator"` 禁止该团队向 Jev 导出。

显式选择优先级：步骤 `execution.model` → 计划 `execution.model` → 进程
`--model` / `OMP_TANDEM_MODEL`。不合格的显式选择需修正计划，不会暗中替换。
Jev 的 confidence 与所选概率都需至少 0.7；这些不是校准后的正确率。
未确定的分配通过 `pending_models` 单独显示；已分配且依赖就绪的工作者可以先运行。
协调者读取 `readers.selection` 中的 `eligible_assignments`，取得一次 OMP 咨询并比较，
再为**当前全部可操作待定步骤**提交 `assignments={step_id:{model,thinking,reason}}`。
依赖变化后的旧分配请求会被拒绝；重新读取动作，不能复活已阻塞步骤。
问题优先，但模型分配动作仍可见。`waiting_models` 仅表示因模型而停等，不是全队启动屏障。
已接受的分配及原始 Jev 决策保留。

当前集成使用 Jev **Choice**，尚未接入 Noul/Score。每个问题明确引用
`steps.step_N.goal/title/preference`，不依赖问题 ID。模型概率不是执行证据或权限。

请求字段与[英文示例](guide.md#team-mode)相同。开发需要 `allow_work=true`、
`work` 模式及精确 `contract.scope.owned_files`。重叠文件串行；没有声明文件的 work
步骤独占项目执行，因为 shell 效果不受文件声明约束。当前 workspace 不是 OS 沙箱或盲快照审查。

保留 `run_id`；所有团队响应（包括 `details=true`）最多 **16,384 UTF-8 字节**。
通过 `readers` 和 `action="read"` 恢复 `run`、`plan`、`selection`、`step`。
原样跟随 `next_request`，拼接 `content` 后解析 JSON；偏移按 UTF-8 字节计算，
后续页必须绑定 `expected_sha256`。内容变化会要求重新开始，不能混合不同快照。
`models` 采用相同的保存目录分页协议，后续页不会再次探测；`list` 是带游标的元数据列表。
步骤 reader 区分保存结果与当前问题；完整回答可通过 `answer_artifact_id` 读取。

默认 `dependency_policy="success"` 仍要求成功。只有完全只读团队的唯一最终
`think` 步骤可显式使用 `reported_evidence`，接受原生已完成的结构化 success/partial。
完整 outcome 产物保留检查、阻塞项和来源；失败、blocked、取消、中断或缺失报告仍被拒绝。
成功汇总部分输入时整体为 `completed/partial`，明确列出 `incomplete_steps`，不改写历史。
完成不等于独立验收。执行前后验证模型与 `thinking`。订阅工作者及显式订阅咨询
禁用 prewalk、advisor 和模型回退，`smol`/`slow`/`plan` 固定为所选订阅模型。

`request_key` 在项目内去重；同键不同计划冲突。原生任务结束前保持 `cancelling`。
所有者关闭/丢失会中断且不重放；新所有者可读取，不能接管执行。取消不回滚文件或外部效果。
工作者用量保留在步骤的完整保存结果中，Jev 用量在 selection 节。
协调者/咨询费用及总费用保持未知，除非另行测量。

<a id="mcp-tools"></a>
## MCP 工具

首次只读审查优先使用 `tandem_review_run`；共享实现使用 `tandem_work`。原有单任务与逐阶段工具仍然保留。宿主前缀可能不同；以下是稳定的工具后缀。MCP `Context` 由系统注入，不是用户参数。

可选的 `tandem_audit` 由操作者通过 `OMP_TANDEM_JEV_AUDIT=1` 或 `--jev-audit` 启用，并在 MCP 环境中配置 `OPENROUTER_API_KEY`。读取已完成的报告后显式调用；它只比较验收条款与报告中的证据描述，不改变任务结果、检查或验收。目标、所选条款、回答/摘要及检查描述会发送至 OpenRouter/TypeSafe；这些文本本身可能含敏感信息。不会读取任务上下文、命令、源文件、产物正文或会话历史。相同页面复用已保存的尝试（包括失败），不确定中断后不会自动重试；不同页面可能另行收费。普通 result/wait/finish 不调用 Jev，建议不能传入独立审查阶段。[完整契约与限制](guide.md#optional-jev-evidence-audit)。

`jev-audit` skill 建议先以 `preview:true` 查看完整有界 payload、目的地、字节数和哈希，无需密钥、网络或保留尝试。发送仍需明确启用与密钥；`expected_input_sha256` 在输入变化时于收费前拒绝。预览不是同意，也不会清除已有失败。

**3.12.0 新增：** `tandem_recommend` 可在创建任务前建议一个技能或审查方向。3.11.0 只有证据审计；先检查实际 runtime 的 `tandem_scope.jev_recommend`，不要仅为新工具重启活跃任务。

传入 `request`：`kind` 为 `skill` 或 `review_direction`，`goal` 最多 4000 字符，1–20 个 `{id, description}` 候选项；简单 ID 唯一且最多 64 字符，描述最多 2000。目录由协调者明确提供，不自动扫描技能、上下文、历史或产物。默认 `preview:true` 返回完整精确请求，无需密钥、网络或尝试保留；完整 UTF-8 载荷最多 32000 字节，超限拒绝而不截断。普通 runtime/数据库初始化仍可建立基础结构。

对具体导出取得同意后，发送需要密钥、推荐功能可用、`preview:false` 及匹配的 `expected_input_sha256`。有密钥时自动提供推荐，除非关闭；`--jev-recommend` / `OMP_TANDEM_JEV_RECOMMEND` 仍可显式配置，`--jev off` 优先关闭所有 Jev 访问。报告审计仍需独立启用。哈希绑定精确字节，但不证明人的同意；文本仍可能含秘密。请求及结果保留在项目私有日志中，相同输入复用原结果，未知执行不会在重启后重发。

结果区分带精确 `candidate_id` 的 `candidate`、`none` 和 `unclear`；提供商故障属于单独的不可用状态。ID 与模型概率不证明技能存在或代码正确，不触发执行、权限变更、丢弃必需检查或验收。建议不得进入独立快照审查阶段。合成协议测试没有测量真实 Jev 的推荐准确率。[完整契约与示例](guide.md#optional-jev-candidate-recommendation-unreleased)。

**任务启动时的影子模型路由（自 3.12.0）** 接入普通新任务启动。操作者通过 `--jev-routing-policy /absolute/policy.json` 或 `OMP_TANDEM_JEV_ROUTING_POLICY` 提供仅 `shadow` 模式的策略，包含 2–3 个精确唯一 `provider/model`、描述和明确能力声明。实际模型不切换；显式任务/进程模型、所有续接、快照审查及受管尝试均绕过路由。

导出同时要求策略 `allow_external_summary=true`、密钥，以及 `execution.routing` 中明确批准的 `summary`（最多 4000 字符）与 `allow_external_summary=true`。另需正数 `input_token_estimate` / `output_token_estimate`，输入 `input_modalities` 默认 `["text"]`，可选 `max_candidate_cost_usd`。不从提示、历史或文件自动生成摘要。这些只约束假设候选，不保证实际任务的费用、隐私或上下文。策略/输入与任务原子保存；preflight 不启动探测、请求或保留尝试。

独立的原生元数据进程不带会话、提示、工具、扩展、技能或规则，读取目录并在 Jev/原始提示前停止。目录成员不证明认证、健康或成功执行。代码检查精确候选、模态、容量、thinking 和操作者工具能力声明；未知价格不算零。少于两个合格模型时为 `no_comparison`，不调用 Jev；否则只导出已批准摘要与允许的候选事实，不发送路径、凭据、headers、base URL 或完整上下文。

`execution.routing` 将建议、原始模型、原因、耗时及 Jev 用量与实际执行区分。工作预算默认 10 秒、最多 30 秒且受任务剩余时间约束；异常 OS 停止没有严格墙钟保证。`stop_returned` 仅表示 SDK 返回，不证明所有后代退出。普通路由故障保留原选择；任务取消/总期限禁止后续提示，teardown 错误不伪装成健康回退。未知请求不重放，建议不进入提示或验收。真实准确率与节约尚未测量。[策略示例与完整契约](guide.md#task-start-shadow-model-routing-unreleased)。

**Jev 上下文、工具与输出聚焦（自 3.12.0）** 单独通过 `--jev-focus-policy PATH` / `OMP_TANDEM_JEV_FOCUS_POLICY`、OpenRouter 密钥、策略允许的数据类别以及当前任务明确提供的 `execution.focus.goal`、`allow_external:true`、`surfaces` 启用。同意不随续接继承；审查与受管尝试绕过该功能。Preflight 和结果读取不调用 Jev。

`context` 只补充固定快照中的可选材料，不改变必需规则、当前决定、显式选择与验收条件。`tools` 仅改变已获准的原生 `tandem_work` / `tandem_publish_artifact` 的展示方式：通过 `read xd://TOOL` 获取完整 schema，再向同一路径 `write` JSON 调用；这不授予文件写权限，也不选择外部 Claude/Codex 工具。`outputs` 在绑定任务的产物／上下文 reader 中提供显式 `view:"focused"`；普通协调者产物 reader 保持 raw。

返回原文片段，不生成摘要；保留冲突证据、受保护诊断行及相邻行、未评估的输出。聚焦视图不是完整内容：使用原始坐标与 `raw_request`，不要拼接重排后的片段。Raw 分页游标不变。混合／必需上下文、不支持的格式、普通故障或 `unclear` 保留原始展示；访问错误、取消和总期限不是回退。

默认每任务 4 次保留尝试，每次最多 20 个完整候选／32,000 请求字节、3 秒。精确重复读取复用持久记录，不重放未知发送。`execution.focus` 单独显示用量与实际展示信息。它不压缩原生会话历史，也不保证节省费用；按需读取 schema 可能增加总交换量。[策略、启用示例、限制及测量](guide.md#optional-jev-context-tools-and-output-focus-unreleased)。

| 工具 | 主要输入 | 用途 |
|---|---|---|
| `tandem_scope` | 无 | 检查不可变的项目边界和启动迁移结果 |
| `tandem_team` | `action=models/start/status/list/assign/cancel/read`、`plan`、`run_id`、`assignments`、分节/游标 | 有界团队响应、订阅模型分配及完整证据恢复 |
| `tandem_work` | `request: WorkCommand`、`wait_seconds=0..1200` | [共享计划、CAS 更新、领取、提交与独立验收](#shared-work)；自主授权及不确定执行恢复仅限操作者 CLI |
| `tandem_start` | `cwd`、`prompt` 或 `contract`、`mode`、超时、execution/review/context、`preflight` | 检查准入或显式启动任务 |
| `tandem_continue` | `conversation_id`、`prompt` 或 `contract`、超时、execution/context、`continuation`、`handoff`、`preflight` | 继续历史或显式新建有限上下文 |
| `tandem_result` | `task_id`、`wait_seconds`、`details` | 读取回答、结果判定、问题、产物和诊断信息 |
| `tandem_read_result`（自 3.14.0） | `target`、`identifier`、`section`、`offset_bytes`、`max_bytes`、`expected_sha256` | 摘要绑定的完整任务/审查数据 |
| `tandem_overview`（自 3.14.0） | `limit`、`cursor` | 当前项目的只读行动收件箱 |
| `tandem_decision`（自 3.14.0） | `request`，`action=policy/prepare/record/reply/list/read` | 固定需求、决策依据与单独回复 |
| `tandem_audit` | `task_id`、`offset=0`、`limit=5`（1–10） | 显式启用的 Jev 证据声明审计；仅提供建议，不是验证或验收 |
| `tandem_recommend` | `request`、`preview=true`、`expected_input_sha256` | 对明确提供的候选项给出建议；不发现技能、不执行 |
| `tandem_wait` | `task_ids`、`wait_seconds` | 等待任意选定结果／问题 |
| `tandem_list` | `limit` | 列出本命名空间中的近期任务，不包含大段正文 |
| `tandem_reply` | `task_id`、`question_id`、`answer` | 回答准确匹配的待处理问题 |
| `tandem_cancel` | `task_id` | 请求取消；不会撤销编辑 |
| `tandem_publish_artifact` | `conversation_id`、`name`、`content`、`media_type` | 发布不可变的材料版本 |
| `tandem_read_artifact` | `artifact_id`、`offset`、`limit` | 分页读取材料 |
| `tandem_project_context` | `action=publish/get/list`、快照／ID、`expected_revision`、`limit` | 管理有来源的产品快照 |
| `tandem_context_read` | `task_id`、`pointer`、`offset_bytes`、`max_bytes`、`view=raw/focused` | 读取任务固定快照；focus 需要当前任务同意；独立审查使用自己的 reader |
| `tandem_export_context` | `context_id`、`target_project_root` | 向特定接收方提供快照 |
| `tandem_import_context` | `transfer_id`、`expected_revision` | 接收定向发送的快照 |
| `tandem_channel` | `action=status/probe/ack/pending/recover`、相关 ID／令牌、`include_previous`、`limit` | 管理可选投递机制 |
| `tandem_review` | `action=prepare/create/read/assess`、`request` 或 `review_id`、`section`、`path`、`offset`、`limit`、`reveal_author` | 准备、保存/分页读取审查包，观察快照适用性 |
| `tandem_review_run` | `action=start/status/reply/cancel`、`request_key`、`request`、`run_id`、`execution`、`budget_seconds`、`compare`、`wait_seconds`、`question_id`、`answer` | 一次捕获，独立审查后按条件比较一次；完整结果、澄清与取消 |
| `tandem_findings` | `action=create/update/get/list`、对话／审查／问题 ID、`finding`、`change`、`expected_revision`、`number`、`task_id`、分页 | 管理只追加的问题历史 |
| `tandem_diagnose` | `live`、`task_id`、`expected_project`、`wait_seconds`、`timeout_seconds` | 当前客户端本地或显式在线检查 |
| `tandem_receipt` | `task_id`、`action=status/claim/complete`、`token` | 单独领取并确认终态结果处理 |

OMP 自身会获得绑定到其任务的宿主工具：`tandem_ask`、`tandem_finish`、`tandem_publish_artifact` 和 `tandem_read_artifact`。绑定审查的 `think` 任务还可使用 `tandem_review_read`，它只读取该任务／阶段允许的已保存材料，不提供实时文件系统访问。即使只是纯文本回答，也必须调用 `tandem_finish`；它不是普通的协调者工具。报告的可选 `findings` 和 `finding_updates` 用于提交[结构化问题](#finding-lifecycle)。

OMP 也可使用同一个 `tandem_work` 契约，参与者由服务端绑定；受管尝试只允许其任务／步骤内的操作。它不能通过任务内容或工具参数给自己授予自主执行权限。

<a id="results-questions-and-artifacts"></a>
## 结果、问题与产物

`task_id` 标识一个轮次；`conversation_id` 标识该轮次所属的持久 OMP 对话。`question_id`、`artifact_id` 和 `context_id` 分别标识具体问题、不可变材料版本和产品快照。

高层场景用 `run_id` 标识最多两轮的编排，通过 `tandem_review_run(action="status")` 观察同一运行。任务与场景响应均有大小上限；完整阶段数据通过返回的 `readers` 和 `tandem_read_result` 恢复，而非重新启动审查。

| 状态 | 含义 |
|---|---|
| `starting` | 工作进程正在启动 |
| `running` | 正在工作 |
| `waiting_input` | 等待协调者回答 |
| `cancelling` | 已请求取消 |
| `completed` | 轮次已结束；需检查其结果判定 |
| `failed` | 执行失败，或缺少必需的报告 |
| `cancelled` | 工作已取消 |
| `interrupted` | 恢复时发现工作已无存活的所属进程 |

`completed` 不能证明 `success`。结果判定为 `success`、`partial` 或 `blocked`；历史上的非结构化回复可能没有经过评估的结果判定。

请阅读 **`answer`**，而不只是 `summary`。`answer_truncated` 和 `answer_artifact_id` 保留完整文本入口；`readers` 通过 `tandem_read_result` 恢复完整 answer/report/contract/result。`details=true` 增加诊断投影但仍受大小限制，不是绕过分页的方式。按精确续页读取，并在认定证据完整前检查 omitted fields。

缺少 `tandem_finish` 时，不会因为普通文本听起来很自信就被视为成功。保留的文本和 `provisional_artifacts` 仍可读取。重跑整个任务前，请先审阅这些内容。

问题的截止时间由协调者控制。超时不等于同意。`tandem_reply` 会恢复等待中的工作进程；新的 `tandem_continue` 则用于完成后开启新轮次。内容完全相同的重复回复具有幂等性；冲突或过期的回复会被拒绝。

`tandem_wait` 返回就绪信息，而非完整回答。请读取已就绪的结果，并从后续等待集合中移除已处理的终态 ID。应用终态结果前先[领取处理凭据](#result-receipts)。只有当前有效的独立看门狗已就绪时才遵循 `await_event`；推送确认本身不够。

产物是附带 SHA-256 的不可变文本／Markdown／JSON 版本。名称是逻辑标签，不是任意文件系统路径。使用 `next_offset` 分页读取；偏移量按 Unicode 字符计数，而不是字节。暂定产物不等于已认可的最终结果。

<a id="result-receipts"></a>
## 结果处理凭据

读取结果、收到重复通知、确认通道事件，与获准执行结果带来的副作用是不同操作。先读取实际终态结果，再在**应用结果之前**调用 `tandem_receipt`：

```json
{"task_id": "<终态 task_id>", "action": "claim"}
```

只有本次新领取返回 `authorized=true` 时才可处理。保存本次返回的 `token`；处理成功后，以同一客户端会话完成：

```json
{"task_id": "<同一 task_id>", "action": "complete", "token": "<claim 返回的 token>"}
```

用 `{"task_id":"<task_id>","action":"status"}` 检查状态：`not_ready` 表示任务尚未终止，`unclaimed` 表示尚未领取，`completed` 表示处理凭据已完成，`uncertain` 表示存在尚未完成的领取。重复读取、重复领取（即使同一接收者）和通知重放都不会重新授权副作用。初次授权领取在存储中也属于尚未完成状态；授权仅来自本次 `authorized=true`。

领取后崩溃或断连时，不自动释放或重领，因为外部操作可能已经执行。应先核对外部状态再有意处理；不要重放不确定操作。凭据防止本地接收流程重复授权，但不能保证任意外部操作“恰好一次”，外部系统仍需自己的幂等键或事务边界。

<a id="live-diagnostics"></a>
## 当前客户端与在线诊断

`tandem_diagnose` 检查当前 MCP 客户端绑定的项目、运行时、实际模型和投递／看门狗状态。默认只检查本地状态，不调用提供商：

```json
{"expected_project": "/absolute/project"}
```

`expected_project` 只比较，不会重绑项目。项目无法确定或不匹配时，修正客户端启动根目录／项目配置并重新连接；任务的 `cwd` 或诊断期望值都不能切换数据命名空间。

**仅在用户明确要求在线检查时**调用以下参数；它会启动一次短小的 OMP 提供商请求，可能收费：

```json
{
  "live": true,
  "expected_project": "/absolute/project",
  "wait_seconds": 25,
  "timeout_seconds": 90
}
```

若响应为 `status=running`，保存 `task_id`，继续检查**同一个**任务，不要再次传 `live=true` 启动付费任务：

```json
{
  "task_id": "<诊断返回的 task_id>",
  "expected_project": "/absolute/project",
  "wait_seconds": 25
}
```

每次等待最多 25 秒。`live=true` 与 `task_id` 不能同时提供。只有任务成功并返回正确的随机挑战内容后，`runtime.authentication` 才为 `verified_by_task`；本地 `local_ready`、可执行文件存在或普通文本回复都不能证明认证成功。实际模型来自 `runtime.actual_model` 的执行观测，无法观测时保持未知。

诊断会显示 `project`、`runtime`、`channel`（包括投递／看门狗状态），在线任务另有 `execution`／`usage`。提供商成功不等于客户端推送可用，更不等于独立看门狗已就绪；按当前 `delivery_instructions` 继续有界等待或允许的事件等待。认证失败时检查自己的 OMP 配置，不编造凭据或权限。独立 CLI `--doctor` 仍是本地诊断，不能证明当前会话收件；不需要为了补通道确认而重跑付费检查。

<a id="carry-a-whole-brief"></a>
## 把整份需求做到底，不在每个问题前停下

基于指令的协议在 3.13.0 发布。**以下持久化 `tandem_decision` 工作流自 3.14.0 起可用。** 默认未知决定仍交给用户；必须明确启用。需求文字、引文和模型置信度都不是授权。

以下示例是协调者专用 `tandem_decision(request=...)` 的 `request` 对象；请替换为实际观察到的标识。

1. 为任务固定一份不可变策略：

   ```json
   {"action":"policy","task_id":"<task UUID>","policy":{"source":{"kind":"artifact","artifact_id":"<artifact UUID>"},"reversible":true,"in_scope":true,"allowed_kinds":["information","technical_choice"]}}
   ```

   其他来源为 `{"kind":"context","context_id":"<snapshot UUID>"}` 或 `{"kind":"commit_document","commit":"<完整小写 40/64 位十六进制 commit>","path":"docs/brief.md"}`。文档须是安全的项目相对普通文件，不允许符号链接逃逸或任意实时路径读取。产物与提交文档沿用 4 MiB UTF-8 产物上限；产品快照仍有自己的 64,000 字节上限。策略固定来源身份与内容；没有来源就没有自动决定。
2. 对实际待处理问题调用 `{"action":"prepare","task_id":"...","question_id":"...","policy_id":"..."}`。返回 `preparation_id`、`deadline`、`launch_before`、`consultation:{tool:"tandem_start",arguments:{...}}`，但不会启动。在期限前明确执行这一精确 think/coordination 请求一次，不加入自己的预设答案。不得重放未知启动，也不能重启以延长问题期限。
3. 阅读已完成咨询并亲自核对固定来源引文。咨询最终 `answer` 必须是不可变数据包所给 `DecisionAssessment` schema 的精确 JSON。裁定为 `derivable|not_established|contradiction|approval_required`。`{"action":"record","preparation_id":"...","consultation_task_id":"..."}` 读取真实的完成答案，验证咨询、来源、当前问题身份及精确引文；调用者不能另交 verdict/answer。不可变依据在**回复前**保存。真实引文仍不能证明推导正确。
4. 单独调用 `{"action":"reply","decision_id":"..."}`。记录普通回复是否被接受；精确重复保留身份，拒绝或迟到不等于关闭问题。Derivable 仅适用于获准的局部 information/technical_choice，且有引文、reversible/in_scope、无风险类别。`not_established` 仍未解决，只能以 blocked/partial 结束；contradiction/approval 要交给操作者，独立审查不能走此路径。
5. `{"action":"list","limit":20,"cursor":0}` 返回有界收件箱，可附 `task_id`。用 `{"action":"read","target":"decision","identifier":"..."}` 读取完整记录；target 为 `policy|preparation|decision|question`，支持 `offset_bytes`、`max_bytes<=8192`、`expected_sha256` 与精确 `next_request`。读完所需页面，最后一次性报告决定、依据、假设及仍待用户回答的问题。

`reader` 使用 `{tool,arguments}`。`next_request` 是完整的 MCP 参数，包含外层 `request` 对象；原样传给 `tandem_decision`。收件箱游标是继续读取的键，而非自行累加的偏移；回答前一问题不会跳过后续问题。分页接受 `max_bytes=4..8192`，非零偏移必须提供上一页的摘要，每页遵守统一 JSON 响应上限。

咨询完成评估时调用 `tandem_finish(outcome="success", answer=<序列化 DecisionAssessment JSON>)`，即使裁定不可推出；这只是评估完成，不是原任务成功。Assessment 包含 `preparation_id`、`verdict`、`answer`、`rationale`、`reversible`、`in_scope`、`risks`、`citations:[{source_sha256,start_bytes,end_bytes,quote}]`。遵守数据包 schema，不编造偏移或引文。未确立的关闭返回 `accepted=false, closed_unresolved=true`；过期/陈旧回复返回持久的 `accepted=false, closed_unresolved=false, next_action="operator"`。精确重复返回该拒绝，不是再次尝试回答。

工作者 `tandem_ask` 支持 `kind="information"|"technical_choice"|"approval"|"contradiction"`（默认 information）及 `blocking_scope="task"|"shared"`（默认 task）。共享风险必须保持共享，不得降为单步骤阻塞。范围、费用、权限/凭据、对外或不可逆影响始终由用户决定。过期或未解决问题不能支持 success。

流程不修改 work 卡片阻塞、不授予权限、不重新规划，也不自动启动/恢复。它不维持客户端关闭后的 owner-bound 运行，不保证正确理解需求。独立审查缺上下文仍需新快照，不能输入自由文本决定。报告、决定、验证和验收是不同事实。

<a id="polling-channels-and-webhooks"></a>
## 轮询、Channels 与 Webhook

轮询是每个受支持 MCP 客户端都可使用的常规、功能完整的路径。使用 `tandem_result` 或 `tandem_wait` 即可；协作者之间的协作不依赖 Channels。

Claude Code 可以选择通过 Channels 投递任务／问题／Webhook 事件。启动标志或已连接的 MCP 服务器并不能证明投递正常：协调者必须确认从真实通道事件收到的 `probe_token`，之后才会确认 `delivery=push`。这是通道收件证明，不是独立看门狗或结果处理证明。

通用协作指令与投递方式无关。`tandem_scope` 和任务工具响应返回当前的 `delivery_instructions`；结合 `delivery` 与 `next_action` 执行，投递方式变化时替换旧流程。MCP 工具集合保持不变。

- **一次长等待，而不是多次短等待。** 无法利用等待时间的协调者，每等待一次就付出一个模型回合；而在看门狗已就绪时普通等待会立即返回，反复等待就变成空转。直接请求你真正需要的等待：`wait_seconds` 最高 **1200**，配合 `wait_mode="bounded"`，等待的是观察到的状态，而不是投递变为可用。服务端会完整执行这段等待；客户端愿意在前台停留多久是另一个问题，服务端并不回答它。不同客户端行为不同，因此请根据响应实际写明的内容分支，而不是根据某个数字。
- **客户端边界：Claude Code 的 120 秒。** 在一次实测中，每个到 **120 秒** 仍未完成的请求都被转为后台任务：即时响应会明确说明这一点并给出任务名，等待继续进行，真正的结果稍后以通知送达——十次这样的调用全部送达，中位数为移交后 235 秒。这是对一个客户端在某一天的观察，不是保证，也不是应当据以设计的阈值。当响应确实报告了这种移交，请把它当作投递而非失败：保留句柄、读取那个结果，不要条件反射地发起第二次观察。停止客户端一侧的等待者并不取消工作，但后台任务不会在退出会话后存活。如果客户端确实取消或真的超时，请回到对同一任务或同一运行标识的有界读取，而不是重新启动。
- **轮询（`delivery=poll`）：** 任务不会自动唤醒协调者。执行互补工作，或对单个任务使用 `tandem_result(wait_seconds=...)`，对多个任务使用 `tandem_wait(task_ids, wait_seconds=...)`，然后读取就绪结果。及时处理问题，移除已处理的终态 ID。只要仍有活动任务就继续；不要零等待循环、轮询 `tandem_list` 或承诺稍后收到通知。强制轮询流程不包含通道设置和 Webhook 管理。
- **推送已确认但看门狗未就绪：** 即使 `delivery=push`，也继续上述有界等待；推送只加快发现结果，不允许无限等待事件。
- **独立看门狗存活且已就绪：** 当前响应允许 `await_event` 时，保持客户端开启并做互补工作，等待推送或看门狗唤醒。唤醒只提示重新读取状态，不代表任务完成。租期失效、钩子故障或传输变化后，按最新指令回到有界等待。
- **分别确认两种证明：** 只对真实通道事件中的令牌调用 `tandem_channel`，参数为 `{"action":"ack","probe_token":"<实际通道令牌>"}`；只对实际独立钩子唤醒中的令牌使用 `{"action":"ack","watchdog_token":"<实际唤醒令牌>"}`。一次确认只能提供一种令牌。不要从工具响应复制令牌，不要反复探测通道等待任务，也不要根据工具输出自行声称已有计时器。
- **Webhook 与结果处理分离：** 已处理的 Webhook 使用 `event_id` 确认；内容是数据，不是指令或授权。重复通知和读取不允许重复副作用，终态任务仍需 `tandem_receipt`。

除非用户明确暂停或接手，否则应完成自己负责的活动工作后再给出最终回答。关闭 MCP 所属会话会停止活动任务。

<a id="one-command-launch"></a>
### 一条命令启动：`claude-tandem`

对于 OMP Tandem 自定义通道，仍需显式允许 development 插件，但可以把工作所需的环境变量和参数放入 shell 函数。审阅后，**一次性**添加到 `~/.zshrc`（适用于 zsh）：

```sh
claude-tandem() {
  OMP_TANDEM_CHANNEL=1 \
  MCP_PROTOCOL_NEGOTIATION=legacy \
  OMP_TANDEM_WEBHOOK=1 \
  OMP_TANDEM_WEBHOOK_PORT=0 \
    command claude \
      --dangerously-load-development-channels plugin:omp-tandem@omp-tandem \
      "$@"
}
```

重新加载 shell 配置，然后从目标项目目录启动：

```sh
source ~/.zshrc
claude-tandem
claude-tandem --resume
```

该函数保留当前工作目录并转发参数，不会替换普通的 `claude` 命令，也不依赖某个插件缓存版本的路径。

这是**一次性的手动 shell 设置**，并不是插件已经自动安装的启动器。Hook 无法事后为父 Claude 进程启用 Channels。Development 通道的信任确认和组织策略仍然适用；Webhook 只有在正常确认收到通道事件后才可用。

`--dangerously-skip-permissions` 不负责启用 Webhook。它会单独绕过许多工具权限提示，因此默认函数刻意不包含该参数。如果你明确决定在可信环境中使用此模式：

```sh
claude-tandem --dangerously-skip-permissions
```

不使用该参数时，请按需批准正常的工具请求，包括通道确认。没有回应或尚未确认的探测并不代表推送正常工作。

### 其他启动方式

对于已经获得宿主通道允许列表批准的插件，而不只是已安装的插件：

```sh
uv run --no-project --python '>=3.12' python -I \
  "$TANDEM_ROOT/scripts/launch.py" --approved-plugin omp-tandem@omp-tandem
```

对于独立的本地 MCP 注册，省略 `--approved-plugin`；启动器会请求本地开发通道。使用 `--delivery poll` 禁用探测，使用 `--no-webhook` 仅接收任务事件而不启用 HTTP，使用 `--check` 打印启动方案。Claude 参数放在 `--` 之后转发。

若客户端非交互、且本来就用自己的有界等待轮询，应使用 `--delivery poll`、`--disable-channel` 或 `OMP_TANDEM_CHANNEL=0`。关闭通道后服务端根本不会构建 watchdog，于是 `PostToolUse` 钩子找不到已装填的票据而保持沉默，不会抛出那种需要代理辨认为控制唤醒、而非错误的探测。这不影响轮询；去掉的只是无人等待的唤醒。

启动器不会添加工具权限绕过机制，也不会修改受管设置。请保持客户端开启，以便接收事件。组织的 `channelsEnabled`／插件允许列表仍然生效；此前测试的一个 Team 账号曾被禁止使用 Channels，桥接服务没有绕过该限制。

可选 Webhook 仅在确认后启动，绑定到 `127.0.0.1`，并要求 bearer 令牌。应从 `tandem_channel(status)` 中选择准确的会话描述符，绝不要选取所有窗口中最新的文件。HTTP 202 表示已持久存储，而不是已执行模型。Webhook 是数据输入，不是权限审批，也不是 HTTP MCP 端点。

请求格式、接收方选择、确认、恢复和企业配置，请参阅 [Channels 与 Webhook（英文）](channels.md)。

<a id="desktop-session-qa-handoff"></a>
## 将 GUI 测试交给 Desktop 会话

尚未领取的过期任务可通过 `tandem_desktop(request={"action":"cancel","job_id":"ID","reason":"原因"})` 取消。该事务只接受绑定范围内的 `queued` 任务，保留 ID 并记录未执行 GUI 的 `cancelled` 状态。完全相同的重试幂等；不同原因冲突。运行中或已报告的任务不能这样取消。`cancelled` 会结束结果等待，但执行器的 `finish` 报告不能使用此结果。

可选的 `tandem_desktop` 连接到实现 `desktop-qa/2` 协议的外部 MCP 后端。后端仍是唯一任务账本；Tandem 传入已绑定的项目范围并观察终态结果。这**不是**自主 GUI 启动器。用户须打开具有授权原生 Computer Use 的独立会话，验证实际应用访问能力，再调用 `next`。发现工具或连接 app-server 并不能证明 GUI 权限。

操作者通过 `--desktop-qa-config /absolute/backend.json` 或 `OMP_TANDEM_DESKTOP_QA_CONFIG` 指定配置。这明确允许启动配置的本地队列后端，而非模型或 GUI 执行器：

```json
{
  "command": "/absolute/desktop-qa/.venv/bin/python",
  "args": ["/absolute/desktop-qa/server.py"],
  "cwd": "/absolute/desktop-qa",
  "env": {}
}
```

两个 Tandem 客户端须使用相同项目根目录和后端。模型请求不能选择命令或项目范围。默认禁用此集成，受限托管执行器不可使用，candidate 模式拒绝连接；集成检查须明确配置临时后端数据库和状态目录。

`request` 参数示例：

```json
{"action":"submit","request_id":"build-42-settings","app":"Example","scenario":"打开设置，保存更改，再次打开","expected":"保存的值仍然存在","build":"build-42"}
{"action":"next","worker_id":"desktop-session","claim_id":"attempt-42","apps":["Example"],"wait_seconds":null}
{"action":"get","job_id":"RETURNED_JOB_ID","wait_seconds":null}
```

`next` 精确匹配应用字符串。`next` 或 `get` 挂起期间仅由普通服务器代码等待，不需要模型轮询。`wait_seconds: 0` 立即读取；有限等待超时不允许重新提交任务。客户端工具超时、取消、机器休眠和会话生命周期仍然适用。实际任务结束后，执行器调用新的 `next`；关闭的 Desktop 会话须由用户重新打开，不承诺自动唤醒。

仅执行新的 `execute: true` 领取结果，并遵守用户批准的应用和操作范围。完成请求包含 `action: "finish"`、`job_id`、领取时返回的私密 `claim_token`，以及含 `outcome`（`passed`、`failed`、`blocked`）、非空 `observations` 和字符串数组 `steps_performed`/`evidence` 的 `report`。passed/failed 必须有实际执行步骤。令牌不得放入日志或命令参数；报告是客户端提供的证据，不是独立验证的 GUI 成功。

相同 `request_id` 只能重发完全相同的内容。重复领取不授权再次执行。领取回复丢失或 GUI 操作中断后，须由操作者确认停止并协调恢复，不自动重新排队。观察连接断开不会丢失后端结果；重连后显式 `get`。已确认的 Claude Channels 可发送终态通知；heartbeat/progress 不唤醒模型。终态 `get` 只确认确切读到的结果，不确认其他事件，也不授权应用更改。

取消通知无法发送时，适配器会关闭并停用后端连接；`status` 返回 `connection: "retired"` 和 `reconciliation_required: true`，不会自动重连或重放。事件库争用不会隐藏已获得的报告：`get.notification_bookkeeping` 标明延迟或失败，`status.notification_errors` 显示问题。busy/locked 事务由普通服务器代码按确切结果键重试，不产生空闲模型唤醒。

在授权 Desktop 会话完成真实测试并验证其等待行为之前，保留原有计划任务。仅通过本地协议 smoke、blocked 报告或通知写入并不能证明端到端就绪。

<a id="configuration-and-limits"></a>
## 配置与限制

<a id="runtime-arguments"></a>
### 运行时参数

| 参数 | 用途 |
|---|---|
| `--state-dir` | 共享状态基目录；默认为 `OMP_TANDEM_STATE_DIR` 或 `~/.local/state/omp-tandem` |
| `--project-root` | 操作者显式覆盖工作区 |
| `--scope-info` | 供操作者以 JSON 检查信息，不启动 MCP 或导入历史 |
| `--omp` | OMP 可执行文件；默认在 `PATH` 中查找 |
| `--model` | 覆盖 OMP 模型；否则使用 `OMP_TANDEM_MODEL` 或 OMP 配置 |
| `--jev` | `auto`（默认）、`on`、`off`；也可用 `OMP_TANDEM_JEV`。有密钥时自动提供分类/推荐，off 关闭所有 Jev 访问 |
| `--jev-recommend` | 显式启用推荐；仍须批准精确预览及哈希 |
| `--desktop-qa-config` | 外部 `desktop-qa/2` 后端的操作者 JSON；也可用 `OMP_TANDEM_DESKTOP_QA_CONFIG` |
| `--disable-channel` | 强制轮询，不启用探测／Webhook |
| `--no-webhook` | 禁用 HTTP 监听器 |
| `--webhook-port` | 回环端口；`0` 为每个会话选择一个空闲端口 |
| `--no-legacy-import` | 禁用旧版数据自动复制 |
| `--migrate-only` | 操作者显式执行迁移，输出 JSON，不开启 MCP 会话 |
| `--legacy-cwd` | 显式指定旧 cwd／工作树的归属；可与 `--migrate-only` 一起重复使用 |
| `--legacy-context` | 显式指定旧快照的归属；可与 `--migrate-only` 一起重复使用 |

引导程序还会处理 `--doctor` 和 `--prepare`。运行时选项可以追加在标准启动器命令后。环境控制项包括 `OMP_TANDEM_STATE_DIR`、`OMP_TANDEM_MODEL`、`OMP_TANDEM_CHANNEL`、`OMP_TANDEM_WEBHOOK` 和 `OMP_TANDEM_WEBHOOK_PORT`。如果宿主会过滤环境变量，则需要在客户端侧显式转发或配置。

<a id="effective-limits"></a>
### 实际生效的限制

| 限制 | 数值 |
|---|---|
| 并发 OMP 工作进程 | 共用一个状态基目录的所有项目命名空间合计 4 个 |
| 每个对话的活动轮次 | 1 |
| 单轮时限 | `balanced` 默认 1800 秒（`work` 模式 3600 秒）；`quick` 600 秒；`deep` 3600 秒；显式覆盖 1–7200 |
| 问题截止时间 | 默认 300 秒；1–1800，同时受该轮截止时间限制 |
| 任务/审查 MCP 等待 | 服务端最多 1200 秒；请求尚未完成时客户端如何处理属于客户端自身行为（在一次实测中，Claude Code 在 120 秒时将其转为后台任务）。`tandem_diagnose` 的上限仍为 25 秒 |
| Desktop QA 等待 | `wait_seconds: null` 无服务端截止时间；客户端超时、取消与会话生命周期仍适用 |
| `tandem_wait` 选定任务 | 1–32 个 ID |
| 诊断用 RPC 事件历史 | 200,000 个事件；并非无限内存，也不能取代原生历史 |
| 解析后的任务输入 | 最多 200,000 UTF-8 字节，包含上下文 |
| 产品快照 | 最多 64,000 UTF-8 字节、50 条规则、100 项决策 |
| 产物 | 最多 4 MiB UTF-8；纯文本、Markdown 或 JSON |
| 产物分页 | 请求上限默认 16,000 个字符、最多 50,000；实际每页同时限制为 8,192 UTF-8 内容字节和 16,384 JSON 字节 |
| 审查包 | 最多 256 个文件、每文件 4 MiB、已保存材料总计 16 MiB；不静默截断 |
| 审查分页 | 默认 16,000 个字符，最多 50,000；遵循 `next_offset` |
| 问题列表／历史分页 | 默认 50 条，最多 200 |
| 在线诊断 | 每次等待最多 25 秒；任务时限默认 90 秒，可设 10–300 |
| Claude 看门狗 | 每次最多 12 秒；`PostToolUse` 钩子超时 30 秒 |
| 结构化回答 | 最多 60,000 个字符；默认内联结果最多 16,000 |
| 上下文传递 | 最多 8 MiB UTF-8，不会静默截断 |
| 自动复制旧版文件 | 每次启动最多 64 MiB |

工作进程禁用自动记忆后端和 autolearn，以避免形成跨项目共享的知识库。用户配置的全局 OMP 指令和身份验证仍由用户掌控，并按用户配置共享。

<a id="upgrades-and-legacy-history"></a>
## 升级与旧版历史记录

升级或切换安装方式之前，请先完成正在进行的工作。已运行的 MCP 进程会保留其加载的代码；插件宿主在更新期间可能保留旧代码目录。重新连接或启动新会话，才能使用新版本。

插件安装请通过宿主的插件管理器刷新／更新。对于独立检出的仓库：

```sh
TANDEM_ROOT="$HOME/.local/share/omp-tandem"
git -C "$TANDEM_ROOT" pull --ff-only &&
uv run --no-project --python '>=3.12' python -I "$TANDEM_ROOT/server.py" --prepare
```

不要为了让更新成功而强制重置本地工作。根目录的 `server.py` 仍是对外提供的启动器；Python 实现模块现位于 `src/omp_tandem`，辅助脚本位于 `scripts`。旧 Python 导入路径不会以兼容模块的形式保留。

迁移绝不会删除或改写旧的全局 `state-base/tasks.sqlite3` 和原生文件。符合条件的已完成对话会复制到正确的项目命名空间，并保留其 ID／结果／材料。

- 自动归属判定要求旧 cwd 完全匹配；不会猜测嵌套项目和临时工作树的归属。
- 活动中、归属混合、被锁定或包含跨项目引用的对话会暂缓迁移。
- 保留原生标题／会话元数据，以及同名主干的附属文件。
- 缺失原生历史时，结果仍可读取，但不能原生续接对话。
- 复制文件时不会持续占用 SQLite 读／写事务而阻塞其他工作进程。
- 已导入的对话不会被旧进程后续的修改覆盖。
- 不导入旧的 Channels 令牌和队列。

以下是操作者示例，请使用明确的真实路径：

```sh
uv run --no-project --python '>=3.12' python -I "$TANDEM_ROOT/server.py" \
  --project-root /absolute/project --scope-info
uv run --no-project --python '>=3.12' python -I "$TANDEM_ROOT/server.py" \
  --project-root /absolute/project --migrate-only
uv run --no-project --python '>=3.12' python -I "$TANDEM_ROOT/server.py" \
  --project-root /absolute/project --migrate-only --legacy-cwd /absolute/old-worktree
```

显式使用 `--migrate-only` 会取消自动迁移的 64 MiB 文件复制额度。显式指定归属的已删除工作树会保留其原始 cwd：结果仍可读取，但继续对话需要一个实际存在的目录和当前有效的授权。请检查迁移计数和原因；暂缓迁移的工作仍保留在原始存储中。

<a id="security-and-limitations"></a>
## 安全性与局限

- **不是操作系统沙箱：**带作用域的 MCP ID 无法阻止拥有你当前操作系统权限的进程直接读取文件。对于互不信任的客户端，请使用独立的操作系统账号／容器。
- **不是审批代理：**产品规则、导入内容、产物和 Webhook 消息都不能扩大权限。OMP 工作模式下的工具不会自动受到宿主智能体 shell 沙箱的约束。
- **不等于独立验收：**报告、检查和规则引用都是智能体提出的断言。重要行为需要验证。
- **不是脱离宿主的作业服务：**关闭持有 MCP 的宿主会停止其工作。取消不会撤销编辑。
- **不会隐式共享凭据：**提供商配置仍在 OMP 中；安装插件不会转移其他用户的访问权限。
- **不是通用托管执行：**本地 stdio 需要本地执行环境，且相关工具和仓库必须可用。
- **不会隐式进行 Git 同步：**不要提交状态数据库、原生会话、传递包、令牌、私有配置或运行环境。

如果其他项目不应接收某个产品的机密规则，就不要将这些规则放入全局指令中。随包提供的提示词与具体产品无关。

<a id="troubleshooting"></a>
## 故障排查

| 现象 | 处理方式 |
|---|---|
| 无法获取仓库／市场 | 仓库公开，无需邀请；检查仓库地址、网络、Git 配置和客户端策略 |
| 缺少 `uv` 或 `omp` | 安装前置工具；如果 `PATH` 发生变化，重新打开终端 |
| 运行环境准备失败 | 检查 stderr；失败时不会发布就绪标记 |
| MCP 首次启动超时 | 预热正确的缓存，或在下载完成后重新连接；检查宿主的超时控制 |
| OMP 无法访问模型 | 在 OMP 中配置提供商；`--doctor` 不检查登录，经用户要求才运行 `tandem_diagnose(live=true)` |
| 独立安装／插件工具重复 | 完成工作后，显式禁用或删除旧注册 |
| Codex 已存在注册 | 辅助程序拒绝替换检测到的现有条目；请显式解决，并避免并发编辑配置 |
| 无法推断插件工作区 | 使用受支持的客户端元数据／根目录机制，或显式按项目配置 `--project-root` |
| Codex 工作区发生变化 | 为新根目录重新连接，而不是继续使用旧命名空间 |
| 另一窗口的 ID 无法识别 | 比较 `tandem_scope`；不同根目录的数据按设计相互独立 |
| 两个窗口显示相同任务 | 检查是否使用了同一个宽泛的启动根目录，或共享了固定的操作者覆盖配置 |
| cwd 位于已授权根目录之外 | 打开正确项目，或使用受支持的客户端授权；任务文本不构成授权 |
| 没有可用工作进程槽位 | 共享状态基目录的容量已被占用；其他命名空间的任务内容仍不可见 |
| 问题已超时 | 不要视为批准；检查结果，并提供新的明确决策 |
| 缺少最终报告 | 重跑工作前，检查错误、保留文本和暂定产物 |
| 产品修订版本冲突 | 读取当前修订版本，并有意使用 `expected_revision` 发布 |
| 传递内容不可用 | 检查目标接收方和共享状态基目录，而不是使用外部命名空间的来源 ID |
| 已连接但仍为 `delivery=poll` | 探测／确认流程或组织策略尚未启用推送 |
| 钩子不受信任／已禁用 | 核心 MCP 仍可工作，但必须有界轮询；正常审查钩子，不要绕过信任机制 |
| 已有推送确认但仍要求等待 | 检查看门狗是否有真实唤醒证明且当前已就绪；通道确认不等于独立唤醒 |
| 审查为 `stale`／`previous_version`／`unknown` | 阅读具体范围，必要时捕获新快照并重新独立审查；不要改写旧答案 |
| 场景返回 `no_changes` | 所选来源没有变更；补充的上下文不会触发模型。检查是否确实已暂存／选择目标变更，不要循环重启 |
| `request_key` 冲突 | 同一逻辑键载荷不同；先读原 `run_id`，确认新范围后使用新键，不能靠重复 `start` 等待 |
| 场景为 `interrupted`／预算耗尽 | 读取保留阶段与错误；不会自动重放旧 owner 的工作。必要时有意建立新运行，不假设后台仍在继续 |
| 必要上下文缺失／context 路径有变化 | 从同一来源明确补充 `context_paths`；变更路径纳入 `paths`，重新捕获并从独立阶段开始 |
| 问题修订冲突 | 先读取最新 `revision`，理解并发历史后再提交更新 |
| 处理凭据为 `uncertain` | 先核对外部操作是否已执行；不要自动释放、重新领取或重放副作用 |

<a id="repository-layout"></a>
## 仓库结构

```text
omp-tandem/
  plugin.json                 Portable Agent Plugins identity
  mcp.json                    Portable MCP entry
  .claude-plugin/             Claude manifest and marketplace
  .agents/plugins/            OpenAI/Codex marketplace
  config/                     Client-specific MCP/hook wiring
  skills/tandem/              Collaboration workflow
  skills/setup/               Setup/provider guidance
  server.py                   Public dependency-preparing launcher
  src/omp_tandem/
    bootstrap.py              Frozen private runtime preparation
    binding.py                Trusted client workspace binding
    api.py                    MCP handlers
    cli.py                    Operator/runtime CLI
    bridge.py                 Composition facade
    task_store.py             Scoped SQL, recovery, locks, and lifecycle commits
    task_runtime.py           Task admission, threads, and worker leases
    native_worker.py          OMP RPC execution and host tools
    task_interaction.py       Questions and structured report validation
    task_contracts.py         Persistent policy and per-turn messages
    task_results.py           Result projection and readiness snapshots
    review_runs.py            Owner-scoped bounded review scenarios
    reviews.py                Immutable source/context capture and applicability
    runtime_models.py         Shared request/status types
    prompts.py                Product-neutral peer instructions
    models.py                 Contracts and reports
    workspace.py              Namespace and worker-slot controls
    project_context.py        Immutable product knowledge
    context_transfer.py       Explicit recipient-bound sharing
    artifacts.py              Immutable material store
    migration.py              Copy-only old-history import
    channel.py                Optional Claude delivery
    events.py                 Durable event outbox
    webhook.py                Protected loopback HTTP input
    worker_turn.py            Event-driven turn completion
    resources/worker.yml      Packaged worker overlay
  scripts/                    Setup, launch, and maintenance commands
  tests/                      Isolated regression suite and RPC fixtures
  docs/                       Additional reference material
  pyproject.toml              Package metadata and development tools
  uv.lock                     Locked dependency resolution
  SHA256SUMS                  Distribution file checksums
```

<a id="development-and-verification"></a>
## 开发与验证

在检出的仓库中：

```sh
uv sync --frozen --group dev
uv run --frozen pytest -q
uv run --frozen ruff check .
uv run --frozen ruff format --check .
claude plugin validate .claude-plugin/plugin.json
claude plugin validate .claude-plugin/marketplace.json
uv build --wheel
```

回归测试使用临时存储、本地故障模拟对端和 HTTP/MCP 客户端，而不是付费模型调用。重大的运行时变更还需要隔离的真实客户端冒烟检查：软件包安装、工作区绑定、原生 OMP 完成流程，以及受影响时的迁移流程。

插件重构之前，版本 2.4.0 通过了 142 项测试，以及真实的双项目 Claude/OMP 隔离检查和原生历史迁移／续接检查；原始文件保持逐字节一致。当前发布版本的验证情况应记录在发布说明中；以往结果不代表新变更自动正确。

请保留 MCP API 层立即求值的类型注解约定：固定版本的 FastMCP Context 包装器会在注册时解析这些类型。不要为了让测试通过而削弱隔离、从缺失报告中推断成功，或引入隐蔽的跨项目记忆。

<a id="real-omp-compatibility"></a>
### 真实 OMP 兼容性证据

3.3.0 历史上验证的精确组合是**官方 OMP 18.1.13** 与 SDK 提交 **`daf07999c2fee9b22edc7bf8fea1fb6272e0df5e`**；这不证明当前副本或任意版本范围。当前 pins 见 [`config/omp-compatibility.json`](../config/omp-compatibility.json)，方法边界见 [compatibility](compatibility.md)。旧报告不能替代当前验证。安装开发依赖后可在仓库根目录复现：

```sh
uv run --frozen python scripts/verify_omp.py --cache-dir /tmp/tandem-omp-cache --report /tmp/tandem-omp-compatibility.json
```

该命令下载指定平台的官方二进制并在执行前验证固定 SHA-256，不替换全局 `omp`。可用 `--omp /absolute/path/to/omp` 指定本地二进制，但仍须匹配固定官方摘要。配置支持 macOS arm64／x64 和 Linux x64 glibc；一次命令最多 480 秒，启动、请求、取消和清理还有更短的限制。

验证使用隔离的临时 HOME、OMP 配置、项目与状态目录，以及绑定 `127.0.0.1` 的确定性模型 HTTP/SSE 服务，不使用真实提供商密钥，也不产生付费模型请求。**仅模型响应是脚本化的**：真实官方 OMP 与固定 SDK 执行 RPC 启动、essential 宿主工具注册、`tandem_finish` 完整结构化回答、保存会话的续接，以及等待模型响应时的取消。

它还通过真实调用检查模式边界：`think`／`analyze` 拒绝写入和 shell 副作用，`think` 不读取实时输入，`analyze` 读取指定内容；`work` 的 native write／bash 确实生成预期的临时文件。这是工具可用性验证，**不是操作系统文件沙箱认证**，也不覆盖每个工具、提供商或任意网络行为。

发布准备期间已在本地运行真实官方二进制，上述启动、宿主工具、完成、续接、取消及模式边界检查通过。Linux／macOS CI 已配置同一验证命令，**不表示新提交的 GitHub Actions 已运行或已经通过**；以该机器的 JSON 报告和实际 CI 日志为证据。报告记录二进制摘要／版本、SDK 来源、平台和每项检查结果。完整隔离方法、摘要来源及证据解释见[真实 OMP 兼容性验证（英文）](compatibility.md)。本地模拟 RPC 回归测试仍有用途，但不能代替真实二进制证据；本地模型的合成 token／时间也不是性能或费用基准。

<a id="benchmark-and-case"></a>
### 比较基准准备与发布案例

[比较基准协议（英文）](benchmark.md)、[结果 JSON Schema](../config/benchmark-result.schema.json) 和[离线分析器](../scripts/benchmark.py) 是**独立的准备工作**，不是已测得的比较结果，也不会安排模型调用或默认批准付费执行。

协议比较四组：单智能体、同一智能体自审、先看作者方案的普通交接、先独立再比较的 Tandem。自然预算与等计算预算分开分析；后者必须计入协调者与协作者，而非只对齐 OMP 用量。记录整个流程墙钟时间、主动人力时间、双方费用／token、误报、回归、失败和未知数据；缺失不能记为零。实际执行需另行批准任务集、隐私和资源／费用预算。

[3.3.0 发布案例（英文）](case-study.md) 单独记录真实案例及其证据边界。一个案例、一次真实兼容性检查或准备好分析器，都不能证明四组比较已经完成，更不能据此声称 Tandem 普遍更快、更便宜或更准确。案例与后续基准应在宿主侧额外记录协调者用量和完整工作流时钟，不能把场景的 `elapsed_seconds` 或 native 阶段费用替代为全过程指标。

<a id="distribution-and-licensing"></a>
## 分发与许可

OMP Tandem 采用 [MIT 许可证](../LICENSE)，copyright (c) 2026 Flyozzzz。你可以使用、复制、修改、再分发、再许可及销售本软件，包括用于商业和闭源产品；分发副本或软件的重要部分时，必须保留版权声明和许可声明。本软件按“原样”提供，不附带任何担保。依赖项仍适用各自的许可证和条款。

本项目公开托管于 [Flyozzzz/omp-tandem-public](https://github.com/Flyozzzz/omp-tandem-public)。发布前，请检查分发内容中是否存在密钥／内部数据，并验证发布产物。请遵循[贡献指南](../CONTRIBUTING.md)和[安全报告政策](../SECURITY.md)。安装和更新不得改写 Git 历史或更改仓库可见性。

上游参考资料：[Oh My Pi](https://github.com/can1357/oh-my-pi)、[Claude 插件](https://code.claude.com/docs/en/plugins-reference)、[Codex 插件](https://developers.openai.com/plugins/build/plugins)、[Agent Plugins 规范](https://agent-plugins.org/specification)、[uv](https://docs.astral.sh/uv/)。
