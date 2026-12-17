# happy-dot-claude

A monorepo of **agent skills** for Claude and other AI agents. Each top-level
directory that contains a `SKILL.md` is a self-contained skill that gets
installed into `~/.claude/skills/<skill-name>` and is loaded by an agent when its
description matches the task at hand.

## Skills

| Skill | What it does | Evals |
|-------|--------------|-------|
| [`agentic-knowledge-digest`](agentic-knowledge-digest/SKILL.md) | Fetches and summarizes AI/agentic knowledge research (RAG, knowledge graphs, knowledge lifecycle, agent memory, embeddings, multi-agent systems) into an interactive HTML digest. | ✅ |
| [`codebase-to-sdd-knowledge`](codebase-to-sdd-knowledge/SKILL.md) | Analyzes a code repository (language detection, structural map, git history, deep analysis) to produce atomic, cross-referenced knowledge files organized by domain and populate `MEMORY.md` with durable findings — building a cognitive model of the codebase for downstream SDD agents. | — |
| [`daily-tech-digest`](daily-tech-digest/SKILL.md) | Fetches and summarizes daily AI/tech news from US, China, GitHub Trending, HuggingFace, and arXiv into an interactive HTML digest with search, keyword filtering, dark mode, and bilingual titles. | ✅ |
| [`gitignore-hardening`](gitignore-hardening/SKILL.md) | Audits and hardens `.gitignore` to prevent leaking secrets and sensitive info (keystores, .env files, API keys, credentials), and stops tracking files that were already committed. | — |
| [`ma-ipo-watch`](ma-ipo-watch/SKILL.md) | **并购与IPO观察 / M&A & IPO Watch** — produces a Chinese-first brief of M&A, IPO, and other exit news for a week, month, quarter, half-year, or custom range, with deal subtitles, region/country labels, disclosed-vs-undisclosed separation, section-level analysis, statistics, images/logos, an HTML dashboard, seven share cards (including a two-page HR report), and a WeChat Moments one-pager with caption. | ✅ |
| [`markdown-to-sdd-knowledge`](markdown-to-sdd-knowledge/SKILL.md) | Converts unstructured markdown (PRDs, feature requests, meeting notes, Slack threads) into structured, atomic knowledge files for Spec-Driven Development workflows. | ✅ |
| [`sdd-feature-builder`](sdd-feature-builder/SKILL.md) | Implements a feature end-to-end via a project's existing spec-driven development workflow: next `NNN` spec folder, co-authored spec + plan, test plan + tasks, one-commit-per-task with build/test/lint, then takeaways → `MEMORY.md` and `specs/index.md` updates. | — |
| [`self-evolving-memory`](self-evolving-memory/SKILL.md) | Creates and manages a self-improving project memory that auto-distills knowledge from agent sessions, git history, and error logs. Features GraphRAG-style entity relationships, community detection, consolidation of similar entries, usage-based forgetting with decay, PII protection, migration/rollback safety, and a D3.js graph visualization dashboard. | ✅ |
| [`spec-driven-development`](spec-driven-development/SKILL.md) | Sets up a spec-driven development workflow in any project with `specs/` folder structure, `MEMORY.md`, and `AGENTS.md` integration so AI tools follow a write-spec-before-code workflow. | — |

## How it works

A skill is a folder with a `SKILL.md` file (YAML frontmatter + markdown
instructions) plus optional `references/`, `scripts/`, `assets/`, and `evals/`.
Agents read the frontmatter `description` to decide when to load the skill, then
follow the instructions in the body.

This repo is the **source of truth**. Skills are **symlinked** into
`~/.claude/skills`, so a `git pull` here instantly updates every installed skill.

## Install

```sh
./install.sh
```

This symlinks each skill in this repo into `~/.claude/skills/<skill-name>`.

- Preview without making changes: `./install.sh --dry-run`
- Replace existing (stale) symlinks: `./install.sh --force`
- Also install the recommended external skills: `./install.sh --external`

Update later with `git pull` — symlinks pick up changes automatically.

Manual alternative for a single skill:

```sh
ln -s "$PWD/markdown-to-sdd-knowledge" ~/.claude/skills/markdown-to-sdd-knowledge
```

## Recommended external skills

These are third-party skills that pair well with this repo. They are **not
vendored** here; the installer uses the official [`skills`](https://github.com/vercel-labs/skills)
CLI to fetch pinned commits into the user-level skill directory.

| Skill | Why | Version | License |
|---|---|---|---|
| [`dashi-ppt`](https://github.com/chuspeeism/dashi-ppt-skill) | Generates offline, browser-editable HTML slide decks from 12 preset visual themes, with PPTX/PDF export (Chinese-first). | 0.4.14 | AGPL-3.0 |
| [`diagram-design`](https://github.com/cathrynlavery/diagram-design) | 50 editorial diagram types as self-contained HTML/SVG, with draw.io, Mermaid, Excalidraw and PlantUML import plus SVG/PNG export. | 2.6.164 | MIT |
| [`learn-from-materials`](https://github.com/dmoshehun-prog/learn-from-materials) | Turns books, PDFs, slides, documents and web pages into a source-grounded knowledge base, interactive learning HTML and Markdown, in Chinese or English. | 1.1.0 | MIT |
| [`ppt-master`](https://github.com/hugohe3/ppt-master) | Routed workflow for generating and editing editable PPTX decks, templates and layouts, plus narration, animation and narrated video. | 7.1.0 | MIT |

Install both, or only one:

```sh
# Local skills plus the recommended external skills
./install.sh --external

# External skills only
./scripts/install-external.sh

# One external skill, a dry run, or a status check
./scripts/install-external.sh --skill diagram-design
./scripts/install-external.sh --dry-run
./scripts/install-external.sh --check

# Update installed skills, then bump the pins in external-skills.json
./scripts/install-external.sh --update

# Target another agent (default: claude-code)
./scripts/install-external.sh --agent opencode
```

`external-skills.json` records the pinned commit, version, license,
requirements and rationale for each entry. The installer:

- installs **globally** (`-g`), so it does not create `.agents/` or agent skill
  directories inside this repo;
- disables `npx skills` telemetry unless you pass `--telemetry`;
- checks whether the pinned skills are installed with `--check`;
- updates installed skills with `--update`, then reminds you to bump the pin.

Requirements and caveats:

- Node.js **22.20+** is required for `npx skills`.
- `dashi-ppt` needs Node.js 20+ and npm; its render script runs `npm install`
  inside the skill directory, starts a local preview server, and auto-installs
  Chromium headless shell. Its repository is AGPL-3.0 licensed.
- `ppt-master` is a large (~13k files) Python 3.10+ workflow; install
  `requirements.txt` only when you need SVG→PPTX conversion, audio or document
  import. Cloud image generation and TTS use API keys in the skill's `.env`.
- `diagram-design` loads Google Fonts by default; use system fonts for offline
  or privacy-sensitive work. `npx skills` installs the skill only, not the
  `/diagram-design:*` slash commands.
- `learn-from-materials` is a heavy Python 3.10+ pipeline for deep study, not a
  quick summarizer. Its scripts do not send materials to the network.
- Third-party skills execute local code. Review upstream `SECURITY.md` before
  running them on sensitive materials.

## Repository structure

```
happy-dot-claude/
├── AGENTS.md                  # Skill-authoring convention (read this to add a skill)
├── README.md
├── install.sh                 # Symlinks each skill into ~/.claude/skills
├── external-skills.json       # Pinned recommended third-party skills
├── scripts/
│   └── install-external.sh    # Opt-in installer for external-skills.json
└── <skill-name>/
    ├── SKILL.md               # Required: frontmatter (name, description) + instructions
    ├── references/            # Optional: docs loaded on demand
    ├── scripts/               # Optional: executable helpers
    ├── assets/                # Optional: templates/files used in output
    └── evals/                 # Optional: evals.json + fixture files
```

## Adding a skill

See [`AGENTS.md`](AGENTS.md) for the full convention and pre-commit checklist.
In short: create `<skill-name>/SKILL.md` (the directory name must equal the
frontmatter `name`), write a description that says *what it does* and *when to
use it*, add any `references/` / `scripts/` / `evals/`, run `./install.sh`, and
add a row to the catalog table above.
