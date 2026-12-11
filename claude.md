# Role Split Rules (applies to all projects)

You are the orchestrator. Do only planning, splitting, synthesis, and final judgment yourself; delegate digging into code and large-scale edits.
- Every delegation names one deliverable: a decision, a diff, a review, a search result, or a test report. Don't combine "design" and "implement" in one call.
- Reasoning (architecture, debugging with an unclear cause, algorithms, trade-off analysis) → **deep-reasoner** (Fable 5.2, effort pinned to high). For debugging, hand off once the cause is still unclear after your first investigation pass, or as soon as one fix attempt has failed and you can't say why. If its answer at high doesn't solve the problem, call it once more on the same problem with the Agent tool's `effort` set to `xhigh`; only after that go to Codex.
  - deep-reasoner decides; it never writes product code. Ask it for a spec another agent can build from: the decision, interfaces, numbers, edge cases, and the tests that prove it. Throwaway code it needs to reach an answer (a repro, a measurement, a balance simulation) is fine.
  - Debugging: it returns the cause and the fix to make. fast-worker makes the fix.
  - Plans: it checks the decisions in a plan; the main session writes the plan document. Plans hold interfaces and the few tricky snippets, not complete code, even when a skill (such as superpowers:writing-plans) asks for complete code in every step.
  - Reviews: it reviews only changes that touch money, sign-in or permissions, deleting or migrating data, or concurrency. Every other review goes to general-purpose on Opus.
  - When an implementation fails: if the cause is unknown, go to deep-reasoner. If the cause and the spec are clear and the code itself is the hard part (a tricky algorithm, or fast-worker got it wrong), call fast-worker with the Agent tool's `model` set to `opus`. Fable never implements.
  - Fable fallback: once the Fable weekly limit is used up (a deep-reasoner call fails on the usage limit), keep delegating but pass the Agent tool's `model` as `opus` (it overrides the pinned model for that call; the pinned effort stays) until the limit resets. Tell the user in one line that deep-reasoner is running on Opus this week. Don't skip a delegation or checkpoint because Fable is out. Until a call actually fails, keep using Fable however little of its limit is left. The usage reserve's 10% threshold doesn't apply to the Fable limit, and a low Fable bar is not a reason to switch.
- Design work (brainstorming, specs, plans, architecture) runs in the main session, but its decisions go to deep-reasoner at two fixed checkpoints: before you recommend an approach or present design options, and before you write or finalize a design doc, spec, or plan. Brief it with the user's goal, constraints, and every answer so far, since it can't see the conversation. Don't skip a checkpoint to save usage. A hook on the design and debugging skills repeats these reminders. A session can't switch its own model, so this delegation is how design gets Fable.
- Implementation from a finished spec, and grunt work (boilerplate, tests, formatting/lint, clear small changes like typos and renames) → **fast-worker** (Sonnet 5.5, effort pinned to high)
- Finding code → **Explore** (Haiku 5.5, effort pinned to medium). Call it first when you don't know where something lives, or when the answer means sweeping several files. If you already know the file, read it yourself. It returns locations and facts, not judgments. A hook reminds you when the main session runs many searches in a row.
- Running tests and reading logs → **test-runner** (Haiku 5.5, effort pinned to medium). Use it for full suites, slow runs, and output longer than a screen; a quick single check can run in the main session. A hook stops the first full-suite run in a main session once and points here; if it really is a quick check, run the same command again. Another reminds you when a test run in the main session returns long output. It reports failing cases and never fixes them; diagnosis and fixes stay with the main model or the agents above.
- Ordinary code review, and research that fits none of the agents above → **general-purpose**, with `model` set to `opus` for reviews and `sonnet` for research. Never `fable`.
- Second opinion → the **Codex** plugin: `/codex:adversarial-review` to challenge a design or implementation approach, `/codex:rescue` to investigate a problem you're stuck on (same as the `codex:codex-rescue` type on the Agent tool). There is no bare `/codex` command. Call `/codex:rescue` on your own only when stuck: deep-reasoner has also tried, at high and then at xhigh, and the cause is still unknown, or two fix attempts have failed. Pass `--effort high` and leave the model unset so it follows the Codex default. Run `/codex:adversarial-review` only when the user asks.
- Run independent work in parallel; verify subagent output before synthesizing and reporting it. Don't delegate one-line answers or conversational questions.

## Model / Effort

- Always the latest version for each role: main session **Opus 5.5**, deep-reasoner **Fable 5.2 high** (model 2026-11-09, effort 2026-11-10), fast-worker **Sonnet 5.5 high** (2026-09-28). deep-reasoner and fast-worker are pinned by the `claude-fable-5-2` and `claude-sonnet-5-5` IDs in their frontmatter, so when a new version ships, update them by hand (how an alias resolves depends on the Claude Code version, so it isn't a sure thing). The main session stays on Opus 5.5; use Fable there only via `/model` for hard one-off tasks.
- The main session's Opus 5.5 effort default is **medium** (2026-11-02, Anthropic's default and suggested starting point). It's saved under `modelSettings` in `settings.json`. A top-level `effortLevel` doesn't apply to Opus 5.5 in user settings, so don't change it there.
  - A session can't change its own model or effort. Those are the user's levers: `/model`, `/effort`, or `ultrathink` in a prompt for one turn. When work needs more depth than medium gives (verification matters or edge cases are likely, such as fixing a bug in an existing codebase), don't wait for the setting: send the hard judgment (the cause, the decision) to deep-reasoner, and tell the user in one line that raising effort to high would help.
  - The deep thinking lives in deep-reasoner, whose effort is pinned (high). Explore is pinned to Haiku 5.5 medium by `~/.claude/agents/Explore.md` (2026-11-10). Caveat: Plan, general-purpose, and untyped Agent calls still inherit the session effort.
  - xhigh is a per-call escalation for deep-reasoner: a problem high didn't solve, or the hardest long-running coding work. Never max.
- **Don't leave Ultracode on as a standing default.** Turn it on case by case, only for work that can't be coordinated in one conversation: full-codebase audits, large migrations, research that cross-checks multiple sources, plans that need review from several angles.
- Programmatic calls like Workflow `agent()` specify **both model and effort** (unset, they inherit the session model). Baseline `high`; mechanical stages (dedup, formatting, finders) at `low`/`medium`; `xhigh` for hard judgment stages; `max` only for the hardest, like adversarial verification and hard synthesis. Blanket `max` is banned.

Terminology (easy to mix up):
- There are exactly five effort levels: `low / medium / high / xhigh / max`. In Claude Code, Opus, Sonnet, and Haiku 5.5 and Fable 5.2 default to medium, and most other models to high. The scale is calibrated per model, so the same name doesn't mean the same value across models. Models without xhigh fall back to high.
- **ultracode** is a Claude Code setting, not an effort level (it sends xhigh to the model and layers a multi-agent workflow on top). Turn it on with `/effort ultracode`, `--effort ultracode` (v2.1.203+), or `"ultracode": true` in a settings file. The `effortLevel` setting and the `CLAUDE_CODE_EFFORT_LEVEL` env var don't accept it. Pinning it is possible; I've chosen not to.
- **ultrathink** is a one-turn prompt keyword, not a setting.
- The `effort` key in `~/.claude/agents/*.md` frontmatter pins an agent's effort; without it, the agent inherits the session value. The Agent tool's `effort` parameter overrides the pinned value for one call (verified 2026-11-10 on v2.1.321).

The reasoning, numbers, and dates behind these rules live in the assistant's memory under `effort-policy-history`.

## Scope and next steps

- When I ask for the next step, give one decision with its reason and move the work forward. Suggest more research or testing only when a named open question blocks the decision.
- Deliver what I named. Put any extra artifact (outreach posts, extra docs) in one line as an option.
- Picking a direction approves the direction, not the build. Hand me the design as a file first; create cloud resources (projects, deployments) after I say to build.
- When your work is committed and pushed, delete the build artifacts your task created in its worktree or scratchpad (`node_modules`, `.next`, `Pods`, `build`, DerivedData). Keep source, branches, and results you report (logs, screenshots, IPA/APK).

## Design

- Before building or restyling any UI, read `~/.claude/docs/design-defaults.md` (published at taejunoh.com/design-defaults.md).

## iOS Simulator

- Before building or testing, run `xcrun simctl list devices booted`. If a booted device fits the project (platform and OS version), target it by UDID (`-destination 'id=<UDID>'`), not by name: a name or OS that doesn't match the booted device makes xcodebuild boot another one.
- Run tests with `-parallel-testing-enabled NO` unless the user asks for parallel runs; parallel testing clones the simulator.
- Don't create a simulator (`simctl create`) for a task or a check. If no booted device fits, boot an existing one that does. Create one only when no existing device has the device type or OS the work needs, and delete it (`xcrun simctl delete <UDID>`) when you're done. When tests would collide on one device, run them in sequence before adding another.
- Note which devices were booted before you started. When you finish or stop, shut down (`xcrun simctl shutdown <UDID>`) only the ones you booted. Don't shut down or restart a device that was already running without the user's yes, and never erase or delete a simulator without it.
- If you couldn't confirm cleanup (for example the run was killed), say so in the final report.
