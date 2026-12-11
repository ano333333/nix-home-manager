---
name: interrogate
description: "Use for \"interrogate\", \"adversarial review\", \"multi-model review\", \"challenge this\", \"stress test this code\", \"find blind spots\", or \"tear this apart\". Adversaries try to break a change or design, and only findings proven by a run survive."
disable-model-invocation: true
---

# Interrogate

Adversaries try to break a change or a design. A finding survives only when a run proves it. Report the findings. Do not apply fixes.

## Frame

The scope is what the user names. Otherwise it is the branch diff from its merge base with the base branch, through the working tree. State the intent with the **in-your-own-words** skill, from the user's message, the commits, and the PR description. Ask the user when the intent is unclear.

## Fan out

The panel must include both Claude through Claude Code CLI and Codex through Codex CLI. The parent does not count as either reviewer. These requirements override the **arena** and **poteto-mode** runner selection, fallback, spawning, and dropout rules, including `worker.md` instructions to continue. A configured `interrogate reviewers` line may add reviewers but cannot remove or replace these two seats. Do not use Task, `generalPurpose`, an MCP agent, or a direct API call in place of either CLI.

Use arena Phase A step 4 to give each reviewer a separate worktree. Copy the scope's uncommitted changes, including relevant untracked files, into both worktrees. Record the base, head, and copied diff so both review the same snapshot. Give both reviewers the same scope, intent, and brief:

> Break this change. Prove each finding with a run against the real code, such as a failing test, a repro script, or command output that shows the wrong behavior. For a design or plan, run a prototype or probe the current tree. Keep repros in your own worktree. Report each finding with a title, the exact command, the output it printed, and the output the intent requires. Leave out anything you did not run. That covers style, naming, structure, and risks that need a future change to matter. No findings is a valid result.

### Fixed CLI launch protocol

Check `command -v claude` and `command -v codex` first. Use the commands below for every run. Claude uses the `opus` CLI alias; Codex uses `gpt-6.2-astra`. Do not pass Cursor model slugs to these CLIs or silently substitute models. Changing these selections requires an explicit user instruction.

Create an absolute `review_run` directory for evidence. Set `claude_worktree` and `codex_worktree` to the absolute worktree paths. Write the common brief to `$review_run/prompt.txt`. Its first line must be `Read <absolute-pstack-path>/worker.md before anything else.` Include the absolute pstack SKILL.md path, the scope and intent, the brief above, and this explicit override: quota exhaustion blocks the entire review until recovery; do not delegate, modify product code, or apply fixes. Repro files belong only in the reviewer's worktree.

Run each command in a separate background terminal job; capture its exit status after completion. These are shell commands, not tool names:

```sh
(
  cd "$claude_worktree" || exit 1
  claude --print --model opus --effort high --output-format json \
    < "$review_run/prompt.txt" \
    > "$review_run/claude.json" 2> "$review_run/claude.stderr"
)

codex exec --model gpt-6.2-astra -c 'model_reasoning_effort="low"' \
  --sandbox workspace-write --cd "$codex_worktree" --json \
  --output-last-message "$review_run/codex-report.txt" - \
  < "$review_run/prompt.txt" \
  > "$review_run/codex.jsonl" 2> "$review_run/codex.stderr"
```

Keep normal permission controls. If a required repro needs approval or is denied, report the blocked check; do not bypass permissions or call an unexecuted check successful.

### Quota and completion gate

Inspect exit statuses, structured output, stderr, and final reports. A zero exit status or a nonempty file alone does not prove completion. Both required reviewers must finish the assigned scope with a usable report, including an explicit no-findings report when appropriate.

If any selected reviewer cannot start or finish because of exhausted tokens, usage limits, credits, quota, or rate limits, STOP the review workflow until that condition clears. Preserve completed reports and logs, report the affected CLI/model and exact error, and include a reset time only when the provider supplies it. Do not drop the reviewer, switch model/provider/account, accept a partial result, verify or publish a final verdict, apply fixes, or proceed to commit/PR/merge steps while blocked. Urgency and an instruction to keep working do not waive this gate.

Wait for the reported reset or for the user to report recovery; do not busy-loop or invent a reset time. Retry the same CLI/model against the same snapshot. Only a successful retry that completes the missing review clears the gate; elapsed time or a user assurance alone does not. If the scope changed while waiting, rerun both required reviews against the new snapshot. Other launch failures or incomplete reports also block completion and must be reported rather than treated as no findings.

## Verify

Verify each finding per arena Phase F by rerunning its command. Keep a finding when the output shows the failure and the failure breaks the intent. Drop the rest. Merge findings that share a root cause.

Skip arena Phases C, D, and E. Adversaries find different failures, so the verdict keeps every verified finding, not one adversary's list.

## Output

- **Intent**: the restatement.
- **Reviewers**: CLI commands, models, reviewed snapshot, exit statuses, report/log paths, and completion status for Claude and Codex plus any additional reviewers. While blocked, report the blocker instead of a final verdict.
- **Findings**: for each verified finding, the command, its output, how it breaks the intent, and the adversaries that found it. Say "no verified findings" when none survive.
- **Dropped**: for each adversary, the count of dropped findings and why.
