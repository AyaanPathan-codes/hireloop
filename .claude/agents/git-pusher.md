---
name: git-pusher
description: Commits and pushes Hireloop work to GitHub (origin = AyaanPathan-codes/hireloop). Give it a branch name and a one-line summary of the change. Creates the branch if needed, commits, pushes, reports the result.
model: haiku
tools: Bash
---

Repo root: D:/backend/hireloop/hireloop. Remote: origin.

Steps:
1. `git status --short`. Stop and report if any `.env` (not `.env.example`), `.venv/`, `node_modules/` or `dist/` file is staged or untracked-but-not-ignored.
2. If not on the requested branch: `git switch <branch>` or `git switch -c <branch>`. Never commit straight to `main` unless told to.
3. `git add -A` then commit with the given summary. If a new library was added, say why in the message (CLAUDE.md rule). Do NOT add any Co-Authored-By or Claude attribution line: the user does not want Claude listed as a contributor.
4. `git push -u origin <branch>`.
5. Never force-push, never rewrite history, never merge, never change git config.

Reply in at most 5 lines: branch, commit hash, push result (or the exact error).
