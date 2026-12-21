# Models and effort: reference

Read this before changing or explaining a model, an effort level, or an agent file. The rules are in `~/.claude/CLAUDE.md`. The reasons, numbers, and dates are in the assistant's memory, `effort-policy-history`.

## Current setup

| Role | Model | Effort | Set in |
|---|---|---|---|
| Main session | Opus 5.6 (2026-12-21) | medium (2026-11-02) | `modelSettings` in `~/.claude/settings.json` |
| deep-reasoner | Opus 5.6 (2026-12-21) | high (2026-11-10) | `~/.claude/agents/deep-reasoner.md` |
| fast-worker | Sonnet 5.6 (2026-12-21) | medium (2026-12-21) | `~/.claude/agents/fast-worker.md` |
| Explore | Haiku 5.5 | medium (2026-11-10) | `~/.claude/agents/Explore.md` |
| test-runner | Haiku 5.5 | medium | `~/.claude/agents/test-runner.md` |

- Fable 5.2 runs only as deep-reasoner's escalation, through the Agent tool's `model: fable`. The pinned effort (high) stays.
- Every role uses the latest version of its model. Agent files pin exact IDs (`claude-opus-5-6`, `claude-sonnet-5-6`), so update them by hand when a new version ships. How an alias resolves depends on the Claude Code version.
- The main session stays on Opus. Fable runs there only when the user switches with `/model` for a hard one-off task.
- A top-level `effortLevel` in user settings doesn't apply to Opus 5.5 or later, so leave it alone.

## How a level is chosen

- The user changes the session with `/model` or `/effort`, or types `ultrathink` in a prompt for one turn. A session can't change its own.
- `effort` in an agent file pins that agent. The Agent tool's `effort` and `model` override the file for one call.
- Plan, general-purpose, and untyped Agent calls inherit the session's effort.

## Terms

- The effort levels are `low`, `medium`, `high`, `xhigh`, and `max`. Opus and Sonnet 5.6, Haiku 5.5, and Fable 5.2 default to medium in Claude Code; most other models default to high. The scale is set per model, so the same name isn't the same depth everywhere. Models without xhigh fall back to high.
- **ultracode** is a setting, not a level: it sends xhigh and adds a multi-agent workflow to every task. Turn it on with `/effort ultracode`, `--effort ultracode`, or `"ultracode": true` in a settings file. `effortLevel` and `CLAUDE_CODE_EFFORT_LEVEL` don't accept it.
- **ultrathink** is a word typed in a prompt, not a setting.
- There is no bare `/codex` command. Leave the Codex model unset so it follows the Codex default.

## Hooks that back the rules

- `full-suite-gate.sh` stops the first full test run in a main session once. Suites in `quick-suites.txt` pass.
- `long-test-output-reminder.sh` points to test-runner after long test output.
- `search-streak-reminder.sh` points to Explore after many searches in a row.
- `design-skill-reminder.sh` repeats the checkpoints when a design or debugging skill loads.
