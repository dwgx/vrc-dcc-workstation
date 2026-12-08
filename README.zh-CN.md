# vrc-dcc-workstation

## 一个仓库链接，能接续的改模流程

把本仓库链接交给 Agent，从 [DROP_ON_AGENT](docs/DROP_ON_AGENT.md) 开始。
已有任务走[修复优先](docs/REPAIR_FIRST.md)，先保住满意的外观、衣柜与功能；
复用上下文，不再问一遍安装问卷。失败进入[迭代闭环](docs/AGENT_EVOLUTION.md)，
先有反例和回归，再更新方法，不靠增加规则数量证明进步。

```sh
python -B scripts/vrc_agent_bootstrap.py --check --json
python -B scripts/repair_review.py fit tests/fixtures/fit-depth-regression.json
python -B scripts/repair_review.py lesson templates/LESSON.example.json
```

坏候选示例应退出 **2**；经验示例仅说明记录格式可供审阅，不证明真人验收。
本仓库不含私人模型，不会自动安装本机未审阅的实验求解器。下文旧版本为历史默认，
不是让 Agent 卸载或降级用户现有工具。实际工具连接、候选应用和客户端效果分别核验。


<!-- I18N:START -->
[English](README.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md)
<!-- I18N:END -->

便携 **VRChat DCC** 工作站的**骨架仓库**：**Blender 5.x LTS**（网格 / 权重 / 口型）+ **Unity 2022.3**（Modular Avatar / NDMF / PhysBone / 菜单），由 AI agent 经 MCP 驱动。世界 / Udon 使用[现有工具制作流程](docs/i18n/zh-CN/WORLD_PRODUCTION.md)与 `skills/vrc-world`，具体世界产品保留在各自工程。

任意 agent（Claude Code / Codex / Cursor / Gemini / Copilot / Grok）或人 clone 后，按 [docs/i18n/zh-CN/I18N.md](docs/i18n/zh-CN/I18N.md) 选定界面语言。**装站 / 初始化本 clone** 才走 [AGENTS.zh-CN.md](AGENTS.zh-CN.md) 问卷（先问再 `bootstrap.ps1 -Apply`）。改模干活走 [`templates/JOB.md`](templates/JOB.md) / [中文](templates/i18n/zh-CN/JOB.md)（按意图分类，不要口令）。本树是**参考骨架**：保留自己的 Blender / Unity / 提示词（`OWNER.example.md` → gitignore 的 `OWNER.md`）。主人要求时 agent 可以**改这个 clone**；聊天不能取消红线（[docs/i18n/zh-CN/MAINTAIN.md](docs/i18n/zh-CN/MAINTAIN.md)）。**对话用中文**；git 提交说明保持英文。本仓库不含角色工程。

任务结束后用 `skills/vrc-review` 打分并写入 `notes/`。[docs/AGENT_EVOLUTION.md](docs/AGENT_EVOLUTION.md)。工位自身怎么变好（无默认角色、身份失败即停、工具白名单 / JOB lease）：[docs/i18n/zh-CN/ITERATION.md](docs/i18n/zh-CN/ITERATION.md)。底模和 ZIP **不进** git：[docs/i18n/zh-CN/SOURCES.md](docs/i18n/zh-CN/SOURCES.md)。

**把仓库丢给 agent：** [docs/DROP_ON_AGENT.md](docs/DROP_ON_AGENT.md)（英文提示词；[中文说明](docs/i18n/zh-CN/DROP_ON_AGENT.md)）。装站先问再做。技能留在**本 clone**，不要拷进用户全局，以免别的仓库写代码被拐去改模。本机没有 Blender / Unity 也可以只用文档。

> **不分发 Blender / Unity / VRChat 二进制，也不含角色工程。** 见 [DISCLAIMER.zh-CN.md](DISCLAIMER.zh-CN.md)。

---

## 这个仓库里有什么

| 路径 | 内容 |
| --- | --- |
| `AGENTS.zh-CN.md` | 中文 agent 合同：何时套用、先问后做、覆盖层、MCP、红线 |
| `OWNER.example.md` | gitignore 的 `OWNER.md` 模板（本 clone 提示词） |
| `docs/i18n/zh-CN/MAINTAIN.md` | 如何改**这个**工作副本 |
| `docs/EVAL.md` | 静态合同测评（英文，像测试一样） |
| `docs/BOOTSTRAP.md` | 工程 MCP 路径 + `local.json`（缺软件就跳过） |
| `docs/i18n/zh-CN/WORKFLOW.md` | Blender → Unity → 人点 Publish（2026-09） |
| `docs/i18n/zh-CN/UNITY.md` | CoplayDev UPM + 命名 `vrc_*` |
| `docs/i18n/zh-CN/I18N.md` | 语言与初始化 |
| `CLAUDE.md` / `GEMINI.md` / `.github/copilot-instructions.md` / `.cursor/rules/` | 各客户端入口，指向 `AGENTS.md` |
| `templates/i18n/zh-CN/INIT_QUESTIONNAIRE.md` | 中文初始化问卷（装站；含技能位置、缺软件） |
| `templates/i18n/zh-CN/JOB.md` | 干活初始化（按意图；不是装站问卷） |
| `maps/` | 每角色记忆 CLI（`handshake.py` / `gate.py`）+ 模板。活的 `maps/<id>/` 被 gitignore |
| `unity/vrc-dcc-tools` | 命名 `vrc_*`（`com.vrc-dcc.tools`）挂在 CoplayDev 8080 |
| `skills/vrc-dcc/` / `skills/vrc-review/` / `skills/vrc-world/` | 改模手册、双轴审查、世界/Udon 制作（技能正文英文） |
| `docs/DOMAINS.md` / `docs/WORLD.md` / `docs/PR_SLICES.md` / `docs/AVATAR_PROFILE.md` / `docs/ITERATION.md` | 角色 vs 世界 vs 工位；World 制作与适配器路线；公开 PR 切片；无默认角色；基线怎么迭代 |
| `docs/i18n/zh-CN/SOURCES.md` | 底模/ZIP 不进 git；公开栈偷什么、拒什么 |
| `docs/DROP_ON_AGENT.md` | 英文可复制提示词：clone 地址 → 问卷或改模；不要劫持别的仓库 |
| `manifests/` | 钉选（PyPI / GitHub / VPM）。用 `scripts/refresh-pins.ps1` 复核 |
| `mcp/*.template` | 按需 MCP。绝不写进用户全局 |
| `scripts/bootstrap.ps1` | 默认 dry-run；`-Apply` 写入 gitignore 的 `local.json`、`.mcp.json`、`.cursor/mcp.json` |

英文对照表见 [README.md](README.md)。

## 快速开始

```powershell
git clone https://github.com/dwgx/vrc-dcc-workstation.git
cd vrc-dcc-workstation
# 在 AI 客户端打开本文件夹。粘贴 docs/DROP_ON_AGENT.md，或说「初始化本 clone」。
# Agent 必须先问完 templates/i18n/zh-CN/INIT_QUESTIONNAIRE.md，再 bootstrap.ps1 -Apply。
powershell -File .\scripts\bootstrap.ps1
powershell -File .\scripts\bootstrap.ps1 -Apply
```

然后：人在 Blender 点 **Start MCP Server**，和/或在**角色 Unity 工程窗口**里启动 **MCP for Unity**。Agent 只为当前任务连接。流程：[docs/i18n/zh-CN/WORKFLOW.md](docs/i18n/zh-CN/WORKFLOW.md)。

## 钉选（2026-09-01）

| 角色 | 钉选 |
|---|---|
| Blender 连接 | PyPI `blender-mcp==1.9.0`（若默认是 3.14，用 uv 的 CPython **3.11**） |
| Unity 编辑器桥 | CoplayDev `unity-mcp` **v10.1.2** / `mcpforunityserver==10.1.2` |
| Unity 命名工具 | CoplayDev 8080 上的 `com.vrc-dcc.tools`（`vrc_audit` 等）。不要加 lighfu UnityAgent |
| Blender 5.x 后备 | dcc-mcp-blender **v0.2.3** |

存在名为 TunaSync UnityMCP-VCC 的仓库；**不要拿它**（或 swax/UnityMCP-VRC）当本站默认桥。头像 MCP 用 CoplayDev + 命名 `vrc_*`。目录里有不等于要安装第二座桥。

## 禁止

- Agent 去点 VRChat SDK **Build & Publish**
- 往 2022.3 角色工程装官方 Unity 6 MCP
- 把 Blender + Unity MCP 写进四套运行时的**用户全局**配置
- 把 `skills/` 拷进用户全局技能目录（别的仓库写代码会被拐去改模）
- 两个 GUI 客户端同时控制同一 Blender 目标

本机绝对路径只写在 gitignore 的 `local.json` / `OWNER.md`，不要推进 GitHub。

## 许可

骨架 MIT。第三方工具各跟各的许可。
