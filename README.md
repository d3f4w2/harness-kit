# harness-kit

一套把 **AI-agent 项目从「脑子里的想法」带到「跑得起来的代码」再带到「有序演化」** 的 Claude Code 插件。

不是某个具体产品，是**一条工作流水线**——把作者在做 EvoPi（一个 agent 治理项目）时踩出来的方法论，抽成任何 agent 类项目都能装的 skill。

---

## 一句话：它解决什么

你要改造 / 扩展一个 AI-agent 项目（编码 agent、agent harness、记忆/工具/评测框架……），三个阶段各有各的坑：

| 阶段 | 典型的坑 | 这套东西给你什么 |
| --- | --- | --- |
| **① 构思** | 上来就写代码，没搞清底座已有什么、要改哪、为什么这么改 | 逐模块讨论、先查证后设计、决策留痕，产出**方案文档** |
| **② 实现** | 做着做着偏离方案（漂移）；换个会话就忘了做到哪（失忆）；文档代码重复膨胀吃 token | **进度表**当单一事实源 + **冻结契约** + **防失忆 hook** + 小步流水线 |
| **③ 演化** | 跑起来后新想法/新文章不断进来，一多就把计划搅乱 | **灵感池**捕获 + **五步漏斗** + **ADR**（架构决策记录）+ 路线图 |

> 术语点破：
> - **底座**＝你要改造的那个现成项目（它的内核）。
> - **漂移**＝实现偏离了原方案，越走越歪。
> - **失忆**＝跨对话窗口/上下文压缩后，agent 忘了之前的进度和约定。
> - **ADR**（Architecture Decision Record）＝把"为什么这么决定"连同放弃的选项一起写下来的一页纸，防止以后重复纠结。

---

## 三段链条（自动接力）

这三个 skill 不是散的，是**首尾相接的流水线**——每一段都在自己的 description 里写明了上下游，Claude 会自然接力：

```
   ① refactor-planner  ──方案文档+验收判据──▶  ② impl-harness  ──首版收官交棒──▶  ③ evolution-harness
      (构思期)                                    (实现期)                              (演化期)
      讨论/设计/决策                              进度表/契约/防失忆                     灵感池/漏斗/ADR
                                                                                          │
                                                              新想法进来 ◀────────────────┘
                                                              (实现走 impl 流水线，闭环)
```

外加两个**横切工具**（哪个阶段都能用）：

- **git-feature-committer** — 做完一小块就提交：验证 git 状态、**只 stage 相关文件**（不 `git add .`）、写清晰的中文 commit。impl-harness 的流水线第⑥步就调它。
- **pdf2md** — 把文字版 PDF 确定性转成干净 Markdown（脚本干活零 LLM token）。读外部文章/公众号导出时先转再读，比直接读 PDF 省 4 倍以上 token。

再加一部 **`_宪法.md`**：9 条工程原则的单一事实源（单一事实源 / 查证不猜 / 小步可验收 / 决策留痕 / 人定方向 AI 推进 / 能机械化就机械化 / 保守 fail-safe / 最小实体 / 写给人读）。各 skill 只写自己阶段的规则，通用原则引用宪法、不复述。

---

## 目录结构

```
harness-kit/
├── .claude-plugin/
│   ├── plugin.json           # 插件清单
│   └── marketplace.json      # 本仓库自带一个 marketplace，方便本地安装
├── skills/
│   ├── _宪法.md              # 9 条原则（被各 skill 顶部 link）
│   ├── refactor-planner/     # ① 构思期
│   ├── impl-harness/         # ② 实现期（templates/ 带防失忆 hook 脚本）
│   ├── evolution-harness/    # ③ 演化期（templates/ 带灵感池/ADR/路线图模板）
│   ├── git-feature-committer/# 横切：小步提交
│   └── pdf2md/               # 横切：PDF→Markdown（pdf2md.py）
├── hooks/
│   └── skill-report.mjs      # 收官体检：汇总 hook 账本+git，给"棘轮考核"出数字
└── README.md
```

---

## 怎么装

harness-kit 自带一个本地 marketplace，直接从本仓库装：

```
/plugin marketplace add <本仓库路径>      # 如 /plugin marketplace add d:/harness-kit
/plugin install harness-kit
```

装完，五个 skill 就能用了。用法有两种：

- **显式喊**：`/impl-harness docs/design/`、`/refactor-planner`、`/evolution-harness`、`/pdf2md <文件>`、`/git-feature-committer`。
- **自然触发**：说"进入实现阶段"/"这套方案怎么落地"→ 命中 impl-harness；说"新想法怎么管"/"项目怎么持续演化"→ 命中 evolution-harness；说"提交这个功能"→ 命中 git-committer。（每个 skill 的 description 都调过触发词，含中英文口语变体。）

### 依赖

- **impl-harness 的防失忆 hook**：纯 Node（`.mjs`），无第三方依赖。要挂到项目上时，把 `skills/impl-harness/templates/settings.hooks.json` 的片段并进你项目的 `.claude/settings.json`（skill 会指导你做）。
- **pdf2md**：需要 Python 3 + PyMuPDF（`pip install PyMuPDF`）。skill 里有"换机器怎么找到能用的 Python"的排查步骤。
- **skill-report**：纯 Node。没有 hook 账本时自动降级（只出 git 段 + 提示），不报错。

---

## 设计取舍（诚实标注）

- **通用化到什么程度**：skill 工作流本体、全部模板、全部脚本都已参数化（用 `$DOCS` / `<项目名>` / `{VN}` 占位符），不绑任何具体项目。保留了少数**真实战例**（如 refactor-planner 末节"改造 agent 项目的通用教训"），因为带案例的教训比空讲原则可信——例子标明取自作者的 EvoPi 实践，规律本身可迁移。
- **pdf2md 只转文字版 PDF**：扫描版（无文字层）转不了，脚本会明说、不硬转（fail-safe）。
- **skill-report 依赖账本**：它统计的是"会记账的 hook"往 JSONL 账本里写的事件。本插件不自带那些记账 hook（它们因项目而异）——所以新装时 skill-report 主要出 git 段，等你项目里配了记账 hook 才有完整的"棘轮考核"数字。

---

## 它从哪来

这套方法论是在做 [EvoPi](https://github.com/d3f4w2/EvoPi)（把一个编码 agent 变成"会被治理"的工程 agent）的过程中长出来的，经过 V1→V4 四个批次的实战打磨后抽成通用插件。三个阶段 skill 各自对应"从零实现 → 持续演化"的不同时期，横切工具和宪法则是贯穿始终的纪律。
