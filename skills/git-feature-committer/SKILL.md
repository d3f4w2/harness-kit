---
name: git-feature-committer
description: Use when a coding agent (Claude or any other) has finished a small feature slice and should verify git state, stage only related files, write a clear commit, push if requested, or update this skill when git workflow mistakes or better practices are discovered. 中文触发：「提交 / 提交改动 / commit 一下 / 帮我提交这个功能 / 只加相关文件别 git add . / 提交并推上去」——做完一小块要进 git 提交流程时用（不含 rebase/改写历史/解冲突，那些不走本 skill）。
---

# Git Feature Committer

> 本 skill 遵守 [_宪法.md](../_宪法.md)（体系八原则 + 回写纪律）。它是 impl-harness 流水线⑥"提交+勾表"的执行者。

## Purpose

Use this workflow after each small completed feature or documentation slice. The goal is to keep history reviewable: one coherent change per commit, a clear message, and no accidental dependency, build, secret, or nested-repository artifacts.

## Workflow

1. Verify the repository before staging.
   - Run `git rev-parse --is-inside-work-tree`.
   - If it fails but `.git` exists, inspect whether `.git` is empty or invalid before running `git init`.
   - Run `git status --short --branch` and identify unrelated changes.
   - Confirm the current branch is the intended target **right before committing**. Session-start snapshots go stale (the user or another session may switch branches mid-session), and plain `git status --short` without `--branch` never shows the branch name.

2. Protect the repository before the first commit.
   - Ensure `.gitignore` excludes dependency and generated folders such as `node_modules/`, `dist/`, `.cache/`, logs, env files, and runtime trace outputs.
   - For nested repositories, do not blindly `git add .`. Decide whether they are ignored, vendored intentionally, or added as submodules.

3. Stage only the current feature slice.
   - Prefer explicit paths: `git add README.md .gitignore`.
   - Use `git diff --staged --stat` and `git diff --staged -- <path>` before committing.
   - Never stage unrelated user changes just because they are present.

4. Commit with a clear message.
   - Use concise Chinese messages with a conventional scope (examples):
     - `chore: 初始化仓库`
     - `docs: 添加模块设计文档`
     - `feat: 添加 trace harness 扩展`
     - `docs(skill): 添加 Git 小步提交工作流`
   - Body is optional, but add one when the commit has multiple moving parts or important verification notes.
   - For multi-line messages, mind which shell you use. The Bash tool is POSIX sh — use a `git commit -F - <<'EOF' … EOF` heredoc (single-quoted marker keeps `$`/backticks literal). Do **not** paste PowerShell `@'…'@` here-string syntax into the Bash tool: the `@` markers are treated as literal lines and end up as a stray `@` on the subject/last line. If it already happened, `git commit --amend -F -` with a correct heredoc fixes it (safe while unpushed).

5. Verify after commit.
   - Run `git status --short`.
   - Run `git log --oneline -5` when preparing to report or push.

6. Push only when requested or clearly part of the task.
   - Ensure remote is correct with `git remote -v`.
   - Use `git push -u origin main` for the first push of `main`.
   - If push fails due authentication/network, report the exact failure and do not rewrite history.

## Update Rule

When a new git mistake, environment issue, or better practice appears, update this skill in the same session and commit that update separately.

Examples from this project:

- An empty `.git` directory is not a valid repository; verify with `git rev-parse` after initialization.
- Run `.gitignore` setup before broad staging so failed dependency installs do not get committed.
- Avoid `git add .` when the workspace contains nested repositories such as `pi/`.
- If a nested repository is only a local upstream checkout/reference, ignore the whole directory, not only its `.git` and generated artifacts.
- If a nested repo reports dubious ownership, do not change global trust unless the operation truly requires inspecting that nested repo.
- On Windows, avoid saving `SKILL.md` with a UTF-8 BOM; if validation fails unexpectedly, rerun validation with `PYTHONUTF8=1` and inspect the first bytes/frontmatter.
- Mirror-image trap for `.ps1`: Windows PowerShell 5.1 parses a BOM-less UTF-8 script as ANSI — Chinese comments become mojibake and the parser throws bogus syntax errors (e.g. `Unexpected token '}'` far from any real problem). Tools that emit BOM-less UTF-8 (e.g. the Write tool) produce broken .ps1 files; fix by rewriting with `[System.Text.UTF8Encoding]::new($true)`. Rule of thumb: SKILL.md must NOT have a BOM, .ps1 MUST.
- A commit once landed on an unexpected `human` branch: the session-start snapshot said `main`, the branch was switched mid-session, and `git status --short` (without `--branch`) never surfaced it. Re-check the branch immediately before every commit; if a commit lands on the wrong branch, report to the user and let them decide (merge/cherry-pick), do not move it silently.
- Staged leftovers are a trap: the staging area may already hold files prepared earlier (by the user or a prior step). `git add X && git commit` commits ALL staged content, not just X — a hygiene commit once swallowed five unrelated feature files this way (message said .gitignore, content was a CI gate; fixed with `git reset --soft HEAD~1` + selective `git restore --staged`, safe while unpushed). Run `git diff --staged --stat` immediately before EVERY commit and verify the list equals exactly the intended slice — mandatory, not optional.
- 2026-07-04 触发自检（V4 3.5，10 变体 + 3 干扰）：10/10 命中但 1 条偏弱、干扰 0 误触（rebase/改写历史/解冲突均正确不触发）。弱点=description 原为纯英文，而本项目全中文，最口语的"提交/提交改动/commit 一下"无中文触发词、匹配偏弱 → **已补一句中文触发子句**（含排除边界"不含 rebase/改写历史/解冲突"）。这是本轮 5 个 skill 唯一需改 description 的。

