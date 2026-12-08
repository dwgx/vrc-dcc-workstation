# 把这个仓库丢给 agent

2026-12-08：最新可复制入口见[统一入口](../../DROP_ON_AGENT.md)。复用已知信息，不重复问卷；[修复优先](../../REPAIR_FIRST.md)和[迭代闭环](../../AGENT_EVOLUTION.md)补充并更新下方旧流程。


英文规范（含可复制英文提示词）：[DROP_ON_AGENT.md](../../DROP_ON_AGENT.md)。

任意人 clone 后：合同读英文 `AGENTS.md`，**用主人的语言汇报**。不要抄作者机器路径。

- 装站 / 初始化本 clone → 先复用已知答案，只确认 `templates/i18n/zh-CN/INIT_QUESTIONNAIRE.md` 中缺失的重要选择，再 `bootstrap.ps1`。
- 改模 → `templates/JOB.md`，没有默认角色。先设 `VRC_DCC_JOB_HOLDER` 再 `gate.py begin`，只调命名 `vrc_*`。
- 别的软件仓库里写代码 → **不要**套用 vrc-dcc。不要把 `skills/` 拷进用户全局技能目录。
- 没有 Blender / Unity 也可以只用文档；缺什么就跳过对应 MCP。

可复制英文块和路由表以英文正文为准。
