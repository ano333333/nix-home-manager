### Request to PR

**You own the plan, the review gates, and the triage. Delegate the code. The operator merges.**

Use this in place of Feature when the work ends at an open PR reviewed by a bot. It starts either from a ticket (a Linear `ANO-<n>` or similar) or from a request the operator types directly. With no ticket, the operator's request is the spec: take the slug from it, and skip every ticket step below unless the operator names a ticket later.

1. **Worktree.** Cut `worktrees/<slug>` with a new branch, where `<slug>` is the ticket id or a short name for the request. Name the base branch out loud: trunk by default, or the feature branch the operator says this stacks on. Copy any untracked per-worktree config the repo's AGENTS.md lists.
2. **Investigate before design.** Trace the affected subsystem and the external API it calls. Report what exists and what is missing, then settle the shape with the operator. A product or architecture call is the operator's. Settle everything a run can settle by prototype per `prototype.md`.
3. **ADR when the shape is a decision.** When the repo keeps ADRs and the change fixes an architecture choice, draft the next-numbered ADR, run it through the repo's prose skill, and generate whatever derived format the repo publishes. Rebase onto the base branch first so the number is free.
4. **Commit plan.** Split the work into ordered commits with **principle-sequence-verifiable-units**. Every commit must build and pass the tests. Aim for about 100 changed lines each and say why a commit goes over. Mark the gate commits, the ones whose shape sets how later code is written: the first commit of a new mechanism, a new type or boundary, the first instance of a repeated replacement. Hand the plan back and wait for the operator to confirm or change the gate set.
5. **Implement one commit at a time.** For each commit:
   1. Spawn a fresh implementation subagent with the commit's scope, the named data shape, and its check. Its kickoff opens with the `worker.md` line from poteto-mode.
   2. Review its diff yourself against the plan and **principle-test-behavior-not-implementation**.
   3. Run **meaningful-comments** over the touched code.
   4. A gate commit stops here. Show the diff and wait for the operator. A non-gate commit is committed directly.

   An operator correction to an earlier commit lands as `git commit --fixup=<sha>` and `git rebase -i --autosquash` on the unpushed branch, never as a new commit on top.
6. **Rebase and run the full suite.** Rebase onto the latest base branch. Run the repo's full checks, e2e included. Fix only what this branch broke and report what the base already has.
7. **Local Codex review.** Run Codex as the adversary from **interrogate**, headless and with a working-tree sandbox:

   ```bash
   codex exec -s workspace-write -o <scratch>/codex-review.md "$(cat <scratch>/codex-brief.md)" > <scratch>/codex-review.log 2>&1
   ```

   `codex exec review --base` rejects a custom prompt, so the scope goes in the brief. The brief holds the scope (`git merge-base <base> HEAD` through the working tree), the intent restated with **in-your-own-words** from the operator's messages and the commit plan, the interrogate adversary brief verbatim, and one more line: keep repros outside the tracked tree. Then run the interrogate Verify step. Rerun each finding's command yourself, keep the ones whose output breaks the intent, and merge those that share a root cause. Confirm `git status` is clean afterwards. Hand the operator a numbered list of the kept findings, each with a proposed `fix`, `dismiss`, or `todo` per `../references/bugbot-triage.md`, and act on their numbers. Fixes are fixups into the commit that introduced the bug.
8. **Open the PR.** Push, then open it with the title and body format from **Opening a PR**. When SSH push fails, push to the HTTPS remote. Then request the bot review with `gh pr comment <pr> --body "@coderabbitai review"`, because the repo does not trigger it automatically.
9. **Bot review triage.** When the bot posts, collect its threads and CI status (Babysit's `check` mode). Hand the operator the same numbered list as step 7. Push the fixups for the numbers they accept, then reply on each thread citing the commit, per Babysit's reply rule. A reply can draw a follow-up, so check the threads once more after replying.
10. **Backlog.** File each ADR Future work item and each `todo` finding as a child ticket of the parent ticket in the tracker. With no parent ticket, list them in the reply and ask where they go. Leave merging to the operator.

**Reply:** the ticket or request, branch and base, the commit list with gate marks, the verification run, the kept and dropped Codex findings, the PR link, and what waits on the operator.
