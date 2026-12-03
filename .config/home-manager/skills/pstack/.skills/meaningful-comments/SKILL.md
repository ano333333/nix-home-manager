---
name: meaningful-comments
description: "Write comments that carry what the code cannot, and check every comment in a diff before review. Use when adding, editing, or deleting comments, and before review."
disable-model-invocation: true
---

# Meaningful comments

A comment tells the reader what the writer knew and the code cannot show, so the reader understands the code faster. Reading a comment costs time too, so a comment earns its place only when it saves more than it costs.

## Scope

Use the caller's files or diff. Otherwise use the current diff against the base branch, default `main`, including the working tree.

## What the reader knows

Find out which documents the reader of a comment knows, such as a README, an architecture doc, or ADRs. Check memory and the repository's agent instructions (`AGENTS.md`, `CLAUDE.md`) first. If neither says, ask the user once and remember the answer. A comment may use what those documents define without explaining it. A link to other material, such as an issue or an RFC, only supplements the comment. The comment still states the reason or constraint itself.

Where module or directory level comments go, and what they hold, follows the repository's own rules. This skill does not impose one.

## Order of judgment

1. Check whether the code, the tests, and the documents the reader knows already convey the intent.
2. Encode it in structure when possible: a name, a type, a function split, an API shape, a test, or a lint. A claim like `do not remove` or `talk to X before changing` is a constraint. Encode it as the cheapest type, runtime check, test, or lint in scope. Keep a comment only for what the encoding cannot say. The **principle-encode-lessons-in-structure** skill grounds this.
3. Comment only on what the reader cannot get from the code, or would spend real effort to work out.
4. Check that the comment does not restate the code, does not contradict it, and stands without its links.

Never compensate for a bad name with a comment. Fix the name. A public API alone is not a reason for a doc comment.

```ts
// bad: compensates for a vague name.
// Keep only synced journals.
const filtered = journals.filter(isSynced);

// good: the name tells what the filter produces.
const syncedJournals = journals.filter(isSynced);
```

## What to write

- **Why not the obvious way.** Explain a choice only where you rejected the natural-looking alternative. Say what that alternative would break. State the property lost if the code were simplified, not what the code does. If a test can pin that property, write the test too.
- **The structural cause, as a `FIXME`.** If existing code forces the unnatural choice, add a `FIXME` that names that cause. Do not fix the cause when it is outside the current scope or its blast radius is unknown. The `FIXME` keeps the cause visible until a change in scope removes it.
- **Assumptions and constraints.** Inputs or states the code expects, and invariants it relies on that no type enforces.
- **Contracts callers depend on.** Call order, boundary values, errors, panics or throws, side effects. This covers internal functions as well as public ones.
- **Caveats and limits.** Costs that are easy to miss (external calls, waiting, complexity), easy misuse, known incompleteness.
- **Behavior forced from outside.** A dependency, platform, vendor, or protocol we cannot reshape.
- **Legal and license headers.**
- **User flow in tests.** Scenario or given/when/then comments that describe what the user does.

```ts
// bad: restates the condition.
// Do not overwrite if the journal is being edited.
if (journal.isEditing) return;

// good: states the property lost if the branch were removed.
// Keep journals under editing so that refetched notes do not discard unsent local edits.
if (journal.isEditing) return;

// good: states the reason, and names the structural cause that forces it.
// Keep journals under editing so that refetched notes do not discard unsent local edits.
// FIXME: Refetch replaces the whole journal list, so local edit state has no separate place.
// Keep edit state outside the journal list, then remove this check.
if (journal.isEditing) return;
```

## What not to write

- Narration of what the next lines do, section banners, and commented-out code.
- The caller's circumstances in the callee's doc, such as "not called while the editor is open". Put them on the caller side.
- Examples from one specific use case on code that many use cases pass through. Name the concrete subject and action instead.
- A lint or type suppression whose rule protects correctness or safety. Fix the code instead. A suppression of a faulty, pedantic, or style-only rule says why the rule does not apply.

## Kinds

- Doc comments state contracts that callers depend on. Do not restate the parameters and the return value.
- Line comments state design decisions and local reasons that maintainers of the internals need.
- `TODO` marks work not yet started, `FIXME` a known defect or a structural cause that forces a workaround, and `HACK` an intended compromise. Write each so that a future reader can judge from the code alone when it applies and why it exists. A `FIXME` for a structural cause also states the change that removes it. Delete or complete a marker that has no condition or reason.

## Language

Write every comment in the language the repository already uses for comments. If the repository has no comments yet, ask the user once and remember the answer.

### English: follow ASD-STE100 Simplified Technical English

- Use one word for one meaning. Use the same term for the same thing every time. Use the terms of the project and the code as technical names.
- Prefer simple, common words. Use a single verb (`remove`), not a phrasal verb (`take out`).
- Keep a noun cluster to three words or fewer.
- Keep a sentence to 20 words or fewer for an instruction, and 25 words or fewer for a description.
- Write one instruction per sentence. Write one topic per paragraph, and six sentences or fewer per paragraph.
- Use the imperative for an instruction. Use the active voice. Name the actor.
- Use the simple present, simple past, or simple future tense. Do not use `-ing` forms as verbs.
- Keep articles and demonstratives (`the`, `a`, `this`). Do not drop words to make a sentence shorter.
- Use a vertical list for a set of conditions or steps.

### Japanese

日本語のコメントは、次の規則に従う。

- 一つの概念には一つの語を使う。同じ対象は毎回同じ語で書く。プロジェクトとコードの用語をそのまま使う。
- 一文は50字以内にする。長い文は分ける。
- 一文には一つの指示、または一つの事実だけを書く。
- 主語と述語の対応をはっきりさせる。主語が文脈から明らかでなければ書く。
- 「これ」「それ」は、指す名詞が一つに決まるときだけ使う。決まらないときは名詞で書く。
- 二重否定を使わない（例:「〜しないわけではない」）。
- 修飾語は修飾する語の直前に置く。
- 条件や手順が複数あるときは箇条書きにする。
- 漢字とひらがなの使い分け、外来語の表記、数字、文体は、リポジトリの既存コメントに合わせる。既存コメントがなければ、ユーザーに尋ねて答えを記憶する。

## Accurate and concise

- Keep the information per character high. Short is fine, but do not narrow the meaning. You can write a mapping in type-annotation style, such as `IssueId -> (state, diff)`.
- When a pronoun could refer to more than one noun, use the noun.
- State the behavior on empty input, boundary values, duplicates, and errors, which names and summaries leave ambiguous.
- When conditions are complex, show input and output examples instead of piling up prose. Pick hard cases, such as empty input, boundaries, or duplicates, not the typical one.
- If the caller cannot see the meaning of a `bool` or number argument, consider a comment such as `/* useCache = */ true`. Prefer a dedicated function or type when possible.
- Imagine where a first-time reader would ask "why", and which points are easy to get wrong.

## Before review

An author defends its own comments. When possible, run this pass in a fresh subagent that did not write them. Pick its reasoning level per the Subagents section of the **poteto-mode** skill.

1. List every comment the scope adds or touches, and the comments next to changed code.
2. For each, decide one of: keep, rewrite to the rules above, encode in structure and delete, or delete. Update or delete comments the change made stale.
3. Find spots in scope that need a comment and lack one, using What to write.
4. Encodings that change application code beyond a rename go through the normal change flow. Offer them, and wait for approval unless the caller pre-approved.
5. Report counts per decision, added comments, encoding offers, and open constraints.
