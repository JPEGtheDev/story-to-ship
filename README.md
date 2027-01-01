# story-to-ship

SDLC (Software Development Life Cycle) governance for Claude Code -- behavioral constraints, evidence gates, and ceremony systems covering the developer loop from story through merged branch.

Existing skill packages automate SDLC tasks: generate changelogs, scaffold pipelines, write PR descriptions. This governs behavior: blocks forward progress without inline evidence, enforces ceremony gates before implementation, requires root-cause analysis before any fix.

**Scope:** Requirements, planning, implementation, testing, code review, CI/CD (Continuous Delivery), documentation, retrospective. Does not cover deployment, monitoring, or security review.

## Table of Contents

- [Install](#install)
- [Skills by Phase](#skills-by-phase)
- [Agents](#agents)
- [How It Works](#how-it-works)
- [Repository Layout](#repository-layout)
- [C++ and OpenGL](#c-and-opengl)
- [License](#license)

## Install

### Claude Code

```shell
/plugin marketplace add jpegthedev/story-to-ship
/plugin install story-to-ship@story-to-ship
```

### OpenCode

```shell
opencode plugin https://github.com/jpegthedev/story-to-ship
```

or add to your project's `opencode.json`:

```json
{
  "plugin": ["https://github.com/jpegthedev/story-to-ship"]
}
```

OpenCode resolves the package manifest and loads `opencode/plugin.ts`. The plugin adds the bundled
`skills/` directory to OpenCode's skill search paths, so the same skills are available through the
native `skill` tool without copying them manually. Claude Code agents remain Claude-specific. The
hook adapter also maps the supported Claude lifecycle hooks onto OpenCode plugin events; hooks
without an OpenCode equivalent remain Claude Code-only.

### Antigravity (agy)

- **Global plugin install (`agy plugin install`):** Install the plugin globally from GitHub or from a local checkout:

```shell
agy plugin install https://github.com/jpegthedev/story-to-ship
```

  Or from a local checkout:

```shell
agy plugin install /path/to/story-to-ship
```

  Antigravity reads `.antigravity-plugin/plugin.json`, loads the bundled `skills/` directory, applies the always-on `rules/AGENTS.md` (kept synced with `.agents/rules/AGENTS.md`), and activates lifecycle hooks from root `hooks.json` (`python3 hooks/agy/dispatch.py`).
- **Workspace dogfooding in this checkout:** Opening a local checkout of this repository in Antigravity automatically discovers all 43 bundled skills from the canonical `skills/` directory via `.agents/skills.json` (`{"entries": [{"path": "skills"}]}`) and loads always-on runtime rules from `.agents/rules/AGENTS.md` with zero file copying and zero symlinks.
- **Using the skills from another local repository:** Add a `.agents/skills.json` file in the target repository pointing at your local checkout's `skills/` directory so Antigravity loads the canonical skills without copying them:

```json
{
  "entries": [
    {
      "path": "/path/to/story-to-ship/skills"
    }
  ]
}
```

  Note that `.agents/skills.json` discovers skills only and does not auto-inherit `.agents/rules/AGENTS.md` into an external workspace. External workspaces must copy or reference `.agents/rules/AGENTS.md` separately if they want those runtime rules.
- **Scope limitations:** `.antigravity-plugin/plugin.json`, `rules/AGENTS.md`, and root `hooks.json` wire global packaging for Antigravity, while declarative Claude agent frontmatter under `agents/*.md` remains Claude-specific and skills are loaded manually via `read_file` per `session-bootstrap`.
- **Lifecycle hook adapter tests:** Run `python3 -m unittest discover -s hooks/agy/tests` from the repository root to verify the native Antigravity hook adapter (`.agents/hooks.json` and `hooks/agy/dispatch.py`).

## Skills by Phase

### Behavior (Always Active)
| Skill | Purpose |
|-------|---------|
| `honesty` | Evidence gate -- bans unverified completion claims, enforces inline verification |
| `communication` | Plain-language gate -- defines jargon in user-facing text, treats hedged agreement as unclear writing not approval, keeps reasoning terse, and requires evidence before conceding to a correction |
| `verification-before-completion` | Hard stop before any "done" claim |

### Requirements and Discovery
| Skill | Purpose |
|-------|---------|
| `brainstorming` | Design gate -- required before committing to any approach |
| `three-amigos` | Acceptance criteria ceremony -- blocks implementation until criteria are clear |
| `defining-done` | Definition of Done ratification interview -- elicits the owner's ruling on each verification layer: always, conditional, or not applicable |
| `greenfield-discovery` | Domain model interview for new projects -- blocks code decisions until the domain is documented |
| `greenfield-architecture` | Language, runtime, and initial architecture advisor for new projects -- asks familiarity with the candidate stacks before recommending, and records each deferred decision with a measurable revisit condition |
| `greenfield-bootstrap` | Starter project writer for new projects -- writes a runnable skeleton for one of seven supported stacks (README, smoke workflow, issue templates, hello world) and runs the hello world when the stack's toolchain is installed |
| `user-story-generator` | INVEST (Independent, Negotiable, Valuable, Estimable, Small, Testable)-aligned story authoring |
| `user-story-estimation` | T-shirt sizing and effort estimation |

### Planning
| Skill | Purpose |
|-------|---------|
| `writing-plans` | Scope gate -- builds todo list before any code is written |

### Implementation
| Skill | Purpose |
|-------|---------|
| `execution` | Commitment and right-wrongs protocol (acknowledge the mistake, state what was wrong and the correct answer, state its impact, and fix it without minimizing) for any non-trivial implementation |
| `code-quality` | Formatting, naming, and static analysis gates |
| `exception-philosophy` | Challenges each planned catch block: surface, log and rethrow, or handle |
| `session-bootstrap` | Session initialization -- loads context and routing table |
| `subagent-driven-development` | Delegation protocol for dispatching subagents |
| `two-stage-review` | Spec compliance review after each todo, quality review once over the whole branch (per todo for a risky todo) |
| `dispatching-parallel-agents` | Fan-out investigation across multiple files |
| `using-git-worktrees` | Parallel agent isolation via git worktrees |
| `running-a-sprint` | Launcher loop that runs several story issues through coordinator subagents, one pull request each |
| `sprint-close-out` | Close-out steps after a sprint pull request merges: confirm the merge, compare patches, remove the worktree and branch, fast-forward main, tick the epic checkbox, reconcile, and write the scorecard |

### Testing and Verification
| Skill | Purpose |
|-------|---------|
| `testing` | TDD (Test-Driven Development) gate -- no production code without a failing test first |
| `contract-testing` | Interface and abstract base class test coverage |
| `systematic-debugging` | Root-cause protocol -- no patches without tracing to root |
| `dod-canon-check` | Definition of Done canon gate -- in a repo with a ratified `docs/DOD.md`, no completion claim passes without inline evidence for every always-required and fired conditional layer |

### Code Review
| Skill | Purpose |
|-------|---------|
| `requesting-code-review` | PR preparation and review request protocol |
| `receiving-code-review` | Acting on feedback without rationalization |
| `reviewing-outside-contributions` | Tone and wording rules for review comments to non-owner contributors on public PR and issue threads |

### CI/CD and Release
| Skill | Purpose |
|-------|---------|
| `workflow` | GitHub Actions and CI configuration standards |
| `versioning` | Conventional commit enforcement, version bumps, PR protocol |
| `finishing-a-development-branch` | Branch-ready-to-merge checklist |

### Documentation and Knowledge
| Skill | Purpose |
|-------|---------|
| `documentation` | Creating and reviewing project documentation |
| `summarization` | Structured summarization of external resources |
| `writing-skills` | Skill file authoring standards |

### Retrospective
| Skill | Purpose |
|-------|---------|
| `session-postmortem` | Behavioral retrospective -- audits agent behavior for rationalization patterns |
| `self-evaluation` | Session close checklist |

### C++ and OpenGL
| Skill | Purpose |
|-------|---------|
| `architecture-review` | Layer boundary compliance and class hierarchy review |
| `infrastructure-review` | CI, build configuration, and packaging manifest compliance review |
| `oop-principles` | Is-A/Has-A (inheritance vs. composition) and SOLID (Single Responsibility, Open/Closed, Liskov Substitution, Interface Segregation, Dependency Inversion) gate before any class hierarchy change |
| `cpp-patterns` | OpenGL resource management and public interface documentation patterns |
| `cpp-safety` | RAII (Resource Acquisition Is Initialization) and destructor safety for resource-owning classes |
| `visual-regression-testing` | Visual baseline management and render regression testing |

---

## Agents

| Agent | Role |
|-------|------|
| `implementer` | Feature implementation in a git worktree |
| `skeptic` | Plan gap analysis before implementation begins |
| `plan-reviewer` | Plan soundness, sequencing, and enforceability review (paired with the Skeptic) |
| `spec-compliance-reviewer` | Stage 1 post-todo review: spec compliance |
| `code-quality-reviewer` | Stage 2 review: code quality, once over the whole branch (per todo for a risky todo) |
| `explorer` | Read-only multi-file research |
| `researcher` | Hypothesis confirmation or denial |
| `architecture-reviewer` | Architecture and design principle compliance review |
| `infrastructure-reviewer` | CI/build/packaging compliance |
| `postmortem-reviewer` | Session retrospective analysis |
| `amigo` | Three Amigos ceremony participant |
| `skill-reviewer` | Skill file quality audit |
| `rehearsal-subject` | Coordinator under test in a behavioral rehearsal of skill or agent text |
| `story-coordinator` | One story issue run end to end as a coordinator subagent: plan, child dispatches, two-stage review, pull request, hand-back |
| `summarization-method` | One of three parallel summarization methods -- Abstractive, Extractive, or State/Assign/Action/Complete (SAAC) |
| `summarization-quality` | Summary faithfulness evaluation |
| `synthesizer` | Multi-method summary synthesis |
| `claim-enrichment` | Analytical claim enrichment |
| `behavior-indexer` | Lists every new or changed behavior from a prepared chunk folder, with read and search tools only, judging no intent |

## How It Works

Installing this plugin adds:
- 43 skills to `.claude/skills/` (Claude Code) or as `Skill` tool definitions (OpenCode) -- invoked via the `Skill` tool or loaded on demand
- 19 agents to `.claude/agents/` (Claude Code only; OpenCode has no agent-dispatch tool in the plugin API yet)
- Hooks from `hooks/hooks.json` (the shipped plugin wiring), registering five events: `SessionStart` (injects the Honesty Gate and Iron Laws at every startup), `UserPromptSubmit` (active per-turn enforcement), `PreToolUse` (the bootstrap gate, which holds tools until `session-bootstrap` loads and holds edits and subagent dispatches after a compaction or resume until the skills loaded before it are re-invoked; the shell-write guard; the inline-edit guard; the outbound hygiene guard; and the workflow model guard), `PostToolUse` (records each completed `Skill` call for the bootstrap gate, and runs the dispatch-output check after each `Agent` call), and `SubagentStop` (the same dispatch-output check)

Skills load on demand. The hooks enforce behavioral standards across all sessions without injecting all skill content at startup. The Iron Laws -- TDD gate, evidence gate, root-cause gate, ceremony gates -- are always active. This repo's own dogfood config, `.claude/settings.json`, additionally registers a `Stop` hook that logs each turn.

### OpenCode adapter

The repository doubles as an OpenCode plugin. The package entry point (`main` in `package.json`) is `opencode/plugin.ts`. It adds the bundled `skills/` directory to OpenCode's skill search paths, so both runtimes share one skill corpus, and it runs the shared hook scripts on OpenCode events: `session-start.sh` on a session's first user message and after a compaction, `pre-message-gates.sh` and `pre-message.sh` on each user message, `bootstrap-gate-pre.sh` before every tool call, `bootstrap-gate-post.sh` after each call to `skill` (OpenCode's name for the `Skill` tool), and `stop-turn-log.sh` when the session goes idle. The workflow model guard is a no-op there because OpenCode has no `Workflow` tool, and the shell-write and inline-edit guards also run there, through the plugin's tool map, while the outbound hygiene guard does not, because that map has no entry for it. After a compaction, the plugin also denies `subagent`, `execute`, `edit`, `write`, `patch` and `shell` calls in a main session until `session-bootstrap`, `honesty` and `communication` are reloaded.

- **OpenCode plugin tests:** Run `bun test opencode/` (or `BUN_BE_BUN=1 opencode test opencode/` using OpenCode's embedded Bun runtime) from the repository root to verify the OpenCode plugin adapter.

## Repository Layout

- **Source of truth:** the root `skills/`, `agents/`, and `hooks/` directories are canonical. Edit these.
- **Self-hosted dogfooding:** `.claude/` wires this repo to run on its own framework. `.claude/skills` is a symlink to `../skills` and `.claude/agents` is a symlink to `../agents`. `.claude/hooks/` contains per-file symlinks -- both the `.md` docs and the `.sh` scripts point to `../../hooks/*`. There are no real files inside `.claude/hooks/`.
- **Plugin distribution:** `.claude-plugin/` packages the framework for the Claude Code plugin marketplace. Consumers who install the plugin get their own `.claude/` wiring and never see this repo's symlink internals.
- **Antigravity plugin and workspace config:** `.antigravity-plugin/plugin.json`, `rules/AGENTS.md`, and root `hooks.json` form the native Antigravity plugin package, while `.agents/skills.json`, `.agents/rules/AGENTS.md`, and `.agents/hooks.json` configure workspace dogfooding for this checkout with zero file duplication or symlinks.

Dual-wiring hazard: editing a skill while this repo is itself installed as a plugin writes into `~/.claude/plugins/cache/...`, a frozen snapshot outside this git repo that is not reflected in the source files. Contributors must edit this repo's files directly, not the plugin cache.

See CONTRIBUTING.md for how to add a skill and the CI gates.

## C++ and OpenGL

C++ and OpenGL-specific skills (`architecture-review`, `infrastructure-review`, `oop-principles`, `cpp-patterns`, `cpp-safety`, `visual-regression-testing`) are bundled in this plugin. No separate install required.

## License

MIT -- see [LICENSE](LICENSE)
