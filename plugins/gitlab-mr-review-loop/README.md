# gitlab-mr-review-loop

一个针对 GitLab merge request 运行审查—修复循环的 Claude Code 插件。

审查由内置 `/code-review` 完成。本插件负责驱动循环、承载证据、把守写操作关卡。它不包含任何领域规则：约束由你提供，并存放在你的仓库里。

## 它能做什么

给定一个 URL 或 `!123` 形式的 MR：

1. 收集你的约束，并检查审查器能否看到它们。
2. 把 MR 解析为 head_sha 和 diff。
3. 用 JSON 输出、`--fix` 关闭的方式运行 `/code-review <effort>`。
4. 重跑每条 finding 的复现命令，分为 E2（已证明）、E1（静态）、E0（丢弃）。
5. 经你确认后发布评论。
6. 修复确认的 finding，运行 L1 检查，再经你确认后提交并 push。
7. 循环直到干净或触发停止条件。

approve 和 merge 永不自动执行。

## 控制审查强度

用 `--effort` 选择内置 `/code-review` 的强度，取值为 `low`、`medium`、`high`、`max`：

```
/gitlab-mr-review-loop:mr-loop !123 --effort medium
```

优先级是命令行 `--effort` > 策略文件 `review.effort` > 默认值 `max`。`low` 只报最有把握的问题、误报少；从 `medium` 到 `max` 逐步扩大覆盖范围。effort 只改变审查覆盖范围，不改变证据等级判定。

## 选择执行哪些步骤

流水线拆成 8 个独立步骤，每个都有独立 skill 和命令，可以只跑其中若干个：

| 步骤 | 作用 | 是否写 GitLab |
|---|---|---|
| `policy` | 读策略，确定 effort 与步骤 | 否 |
| `constraints` | 收集并验证约束 | 否 |
| `context` | MR 解析为 head_sha 与 diff | 否 |
| `review` | 调用内置 `/code-review` | 否 |
| `findings` | 重跑证据、E2/E1/E0 分类、去重 | 否 |
| `publish` | 组装并发布评论 | 是（需确认） |
| `fix` | 修复并跑 L1 准出 | 否（仅本地） |
| `push` | 提交并推送 | 是（需确认） |

用 `--steps` 选步骤，可以是预设或逗号分隔的列表：

```
# 只审查和分类，不发布、不修复、不推送
/gitlab-mr-review-loop:mr-loop !123 --steps review

# 只跑指定几步
/gitlab-mr-review-loop:mr-loop !123 --steps review,findings,publish

# 完整流水线（默认）
/gitlab-mr-review-loop:mr-loop !123 --steps all
```

预设：`all`、`review`/`review-only`（到 findings 为止）、`dry-run`（含评论预览）、`fix`/`fix-only`（从 findings 到 push）。

默认会自动补齐所选步骤的依赖。比如选 `publish` 会自动补上 policy、constraints、context、review、findings。若前序产物已存在、只想重跑某一步，加 `--no-deps`：

```
/gitlab-mr-review-loop:mr-loop !123 --steps publish --no-deps
```

也可以直接调用单个步骤命令，效果等同于 `--steps <该步> --no-deps`：

```
/gitlab-mr-review-loop:mr-review !123 --effort high
/gitlab-mr-review-loop:mr-publish !123
```

每步的产物写入 `.claude/mr-loop/run-<轮次>/`，下一步从这里读取。这是跳过和续跑的基础。

## 为什么不内置约束

一个自带内核或 DPDK 规则的插件只能审查这两类仓库，而且它携带的规则副本会与仓库自己的副本逐渐偏离。本插件把约束当作不透明输入，只识别其结构，不识别其内容。

这意味着三件事归你负责：检查命令、规则、以及让审查器看到它们的可见性。

## 安装

已在 Claude Code 2.1.332 上验证。两种路径任选其一。

**路径 A — 本地使用（最快，无需 marketplace）。** 用插件目录启动 Claude Code，技能与命令只在本次会话加载。

```bash
claude --plugin-dir U:/ai_work/claude-plugins/gitlab-mr-review-loop/my-plugin
```

不需要 marketplace，也不需要 install。每次启动都要带上这个参数。适合开发和试用。

**路径 B — 通过 marketplace（可分享、持久化）。** 本目录已包含 `.claude-plugin/marketplace.json`，其中 `"./"` 为 source，即插件根目录同时是市场根目录：

```json
{
  "name": "mr-loop-marketplace",
  "owner": { "name": "shenyt" },
  "plugins": [
    {
      "name": "gitlab-mr-review-loop",
      "source": "./",
      "description": "使用内置 /code-review 的 GitLab MR 审查—修复循环。"
    }
  ]
}
```

entry 的 `name` 必须与 `plugin.json` 里的 `name` 一致。然后注册市场并安装：

```bash
claude plugin marketplace add U:/ai_work/claude-plugins/gitlab-mr-review-loop/my-plugin
claude plugin install gitlab-mr-review-loop@mr-loop-marketplace
```

因为 source 是本地路径，插件在会话启动时就会加载，无需单独 install；`install` 命令的作用是把插件注册到你的用户范围，让它出现在 `/plugin` 里。如果你跳过这一步，可以改为在 `~/.claude/settings.json` 的 `enabledPlugins` 中加入 `"gitlab-mr-review-loop@mr-loop-marketplace": true`。

检查结果：

```bash
claude plugin list
claude plugin details gitlab-mr-review-loop
```

之后在会话中应能使用 `/gitlab-mr-review-loop:mr-loop`。

`glab` 是可选的，仅在切换到内置的 `--comment` 路径时需要。本插件默认禁用该路径，因为它会在你确认之前就发布。

## 项目设置

在**每个要使用本插件的项目**里运行：

```
/gitlab-mr-review-loop:mr-loop-setting
```

它会引导你配置并写入项目 `.claude/mr-loop/settings.local.json`：

```json
{
  "version": 1,
  "gitlab": {
    "instance": "gitlab.com",
    "url": "https://gitlab.com/api/v4/mcp",
    "token_env": "GITLAB_TOKEN"
  },
  "review": { "effort": "max" },
  "steps": "all",
  "configured": true
}
```

- `instance`：`gitlab.com` 或 `self-managed`。
- `url`：自托管实例填 `https://<your-host>/api/v4/mcp`。
- `token_env`：**只填环境变量名，不填 token 值**。插件不保存凭证明文。
- `review.effort` 和 `steps`：默认值，可被命令行覆盖。

配置文件必须加入项目的 `.gitignore`。插件不会把它提交到版本控制。

token 由你自己的环境提供：shell 导出，或写入 `~/.claude/settings.json` 的 `env` 块：

```json
"env": { "GITLAB_TOKEN": "你的 PAT" }
```

`mr-loop-setting` 的 `check` 只报告该环境变量是否已设置，不读取也不回显值。

插件的 `.mcp.json` 给 `GITLAB_MCP_URL` 和 `GITLAB_TOKEN` 都加了默认值，所以未设置时插件仍可加载，不会在安装时报「缺少环境变量」。但 GitLab 相关步骤会因无凭证失败——这不是配置错误，是凭证缺失。设置环境变量后需要**重启会话**才会生效。

查看当前设置：

```
/gitlab-mr-review-loop:mr-loop-setting
```

## 一次性初始化

运行：

```
/gitlab-mr-review-loop:mr-loop-init
```

初始化分两步：先调用 `mr-loop-setting` 引导你完成项目设置，再展示打算加入仓库 `CLAUDE.md` 的确切 `@` 行并等待确认，不触碰该文件的其他内容。那一行是：

```markdown
## 审查约束
@.claude/mr-loop/constraints.md
```

为什么需要它：`/code-review` 作为独立审查进程运行，只读取磁盘上的 `CLAUDE.md`，包括每个改动文件的父目录及其 `@` 导入。它不读 `REVIEW.md` —— 那是 GitHub 托管审查服务用的，在这里无效。它也看不到你会话里的变量。约束必须落盘并位于 `@` 链上。

不要把约束写在命令的 effort 级别之后，那部分文字会被当作审查目标。

## 提供约束

三种方式，按顺序尝试：

**A. 仓库自带。** 提交 `.claude/review-rules/INDEX.md`、它的叶子文件，以及 `.claude/mr-loop/policy.yaml` 里的 `verify.commands`。插件直接使用，不作询问。这是推荐做法。

**B. 参数路径。**

```
/gitlab-mr-review-loop:mr-loop !123 --constraints .claude/review-rules/INDEX.md config/checks.yaml
```

**C. 运行时文本。** 触发循环时直接给出约束文本。插件把它写入 `.claude/mr-loop/constraints.md`，这要求上面那一行 `@` 已存在。

三种方式之后仍无法解析的约束会让循环停止。插件不会带着猜测的规则审查。

## 如何编写 L2 叶子规则

一套 L2 规则由一个索引和若干叶子组成：

```text
.claude/review-rules/
├── INDEX.md
├── boundary-checks.md
└── error-paths.md
```

索引留在 `@` 链上。每一行给出规则名、何时适用、一句话规则和叶子路径：

```markdown
# 审查规则

- 边界校验。当改动读取命令行参数、配置或外部 API 时。在数据跨越边界处校验，内部信任类型。@boundary-checks.md
- 错误路径。当改动新增分配或错误分支时。每处获取在所有路径上都有释放。@error-paths.md
```

叶子要短，大约十行。它包含规则陈述、触发条件、例外，以及**两个可供 agent 自问的问题**，用来判断规则是否适用。最后这一点很关键：写成可检查问题的规则能存活，口号不能。

```markdown
# 边界校验

在数据跨越系统边界处校验、收窄类型并处理错误。
在该边界之内信任类型。不要让传输层或框架类型出现在公开接口上。

两个自问：
- 这份数据此刻正在跨越边界吗？如果不是，这层校验就是冗余的。
- 它能否改成由外壳调用的纯函数？如果能，就抽出来。

例外：无。说不出边界在哪的边界校验不适用。
```

在索引或 `CLAUDE.md` 中维护一张规则表，把每条规则和强制执行它的手段配对。没有执行手段的规则就是在等着再犯一次。新增规则时，说明它为什么不能编码成 L1 检查；如果能，就写检查而不是写文本。

不要把领域规则写进插件。写在你的仓库里。

## 证据等级

| 等级 | 含义 | 结果 |
|---|---|---|
| E2 | 命令已重跑，输出显示失败且该失败破坏了所述意图 | 确认，可自动修复 |
| E1 | 有源码 `file:line` 加明确的规则引用，但无法重跑 | 级别达到阈值则确认，否则转人工 |
| E0 | 凭命名、风格推断，或未来才成立的风险 | 丢弃 |

复现命令现在通过的 finding 会被证伪并丢弃。gap 绝不算通过。

## 配置

把 `config/review-policy.example.yaml` 复制为 `.claude/mr-loop/policy.yaml`。关键字段：`steps`（默认执行哪些步骤）、`review.effort`（默认审查强度）、`findings.e1_auto_fix_min_severity`、`loop.max_rounds`、`comment.mode`、`verify.commands`。命令行参数优先于这里的配置。

`verify.commands` 运行两次：一次作为 finding 的证据，一次作为修复后的准出关卡。只放安全、无破坏性的命令。删除、部署和 force-push 会被跳过并在报告中点名。

## 初始化后的仓库布局

```text
你的仓库/
├── CLAUDE.md                          # 你的内容 + 确认过的 @ 行
└── .claude/
    ├── review-rules/
    │   ├── INDEX.md
    │   └── *.md
    └── mr-loop/
        ├── constraints.md             # 运行时文本，已 gitignore
        ├── policy.yaml
        ├── warning-baseline.txt
        └── state-<project>-<iid>.json  # 已 gitignore
```

## 插件文件

主编排：

- `skills/mr-loop/SKILL.md` — 调度器，解析参数、选步骤、控轮次

8 个独立步骤 skill：

- `skills/mr-policy/SKILL.md` — 策略与 effort
- `skills/mr-constraints/SKILL.md` — 收集并验证约束
- `skills/mr-context/SKILL.md` — 把 MR 解析为 diff 目标
- `skills/mr-review/SKILL.md` — 调用内置 `/code-review`
- `skills/mr-findings/SKILL.md` — 证据关卡与分类
- `skills/mr-publish/SKILL.md` — 组装并发布评论
- `skills/mr-fix/SKILL.md` — 修复范围与 L1 检查
- `skills/mr-push/SKILL.md` — 提交与推送

设置：`skills/mr-setting/SKILL.md`，命令 `commands/mr-loop-setting.md`。

命令：`commands/mr-loop.md`、8 个 `commands/mr-*.md` 步骤命令、`commands/mr-loop-init.md`、`commands/mr-loop-setting.md`。

脚本：`scripts/steps.py`（步骤与 effort 解析）、`settings.py`（项目设置管理）、`state.py`、`parse_findings.py`、`verify_evidence.py`、`publish.py`。

## 验证

初始化后，确认循环真的读到了你的规则。在某个叶子中放入一个独特的标记字符串，对一个测试 MR 运行审查，检查是否有 finding 引用了它。如果标记从未出现，说明审查器没有读取该叶子。解决办法是把该叶子直接内联进 `CLAUDE.md`，代价是更多的上下文占用。
