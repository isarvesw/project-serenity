# CLAUDE.md

## Project

**Serenity** -- A systematic investment and trading system for US Equities + Options.
- Mission: Compound capital systematically with minimal stress, controlled risk, and long-term durability.
- Current stage: Stage 1 (Research & Learning, $5k-$15k)
- Full thesis and framework: `thesis/` directory (see `thesis/00_INDEX.md`)

## Tech Stack

- **Language:** Python 3.11+
- **Data storage:** SQLite (local) → PostgreSQL (cloud later)
- **Data format:** Parquet for bulk historical data
- **Data manipulation:** pandas, polars
- **Technical indicators:** pandas-ta or ta-lib
- **Backtesting:** Custom engine
- **Visualization:** matplotlib, plotly
- **Dashboard:** Streamlit (when needed)
- **Scheduling:** cron (local) → Airflow/Prefect (cloud later)
- **Config:** YAML/TOML
- **Testing:** pytest
- **Version control:** Git

## Worklogs Workflow

This project uses `.worklogs/` as a living knowledge base. Follow these conventions:

### Directory Structure
```
.worklogs/
├── 00-project-overview.md       # Entry point — read this first
├── 01-decisions-log.md          # Numbered decisions with rationale and status
├── 99-user-notes.md             # User's scratchpad (prompts, random thoughts, ideas to explore later — not for Claude to maintain)
├── plans/                       # Phase plans and results (01-, 02-, ...)
├── architecture/                # System architecture docs (01-, 02-, ...)
├── design/                      # Future feature design notes (01-, 02-, ...)
├── spikes/                      # Quick experiments and throwaway explorations (dated files)
├── checkpoints/                 # Session checkpoints (YYYY-MM-DD-HHMM.md)
└── questions/                   # Discovery Q&A from early sessions
```

### Conventions
- **Always read `00-project-overview.md` first** when starting a new session — it links to the latest checkpoint and all key docs
- **Decisions are numbered sequentially** in `01-decisions-log.md`. Every non-trivial choice gets logged with rationale and status (CONFIRMED, SUPERSEDED, FLAGGED, ABANDONED)
- **Files within subdirectories use `01-`, `02-`, ...** prefix for ordering
- **Checkpoints use `YYYY-MM-DD-HHMM.md`** format (multiple per day expected)
- **Architecture docs** go in `architecture/` — system design, module interfaces, data models, infrastructure diagrams. These are the technical blueprints that define *how* the system is built
- **Design notes** go in `design/` — these are future feature explorations, not implementation plans
- **Phase plans** go in `plans/` — these are concrete implementation task lists with dependencies
- **Spikes** go in `spikes/` — quick experiments to answer a specific technical question (e.g., "does yfinance return adjusted data?", "polars vs pandas benchmark"). Dated files, no ordering prefix needed. Disposable but kept for reference
- **Q&A with the user** goes in `questions/` — when you need to ask discovery or clarification questions, write them to a numbered md file (e.g., `questions/Q-004-topic.md`), present options with rationale, and record the user's answers in the same file
- **99-user-notes.md** is the user's personal scratchpad — Claude should not modify this file unless explicitly asked

### When to Create What
- **Checkpoint**: After completing a meaningful chunk of work (completed plan task, or end of session, whichever comes first). Filename: `checkpoints/YYYY-MM-DD-HHMMSS.md`. Include: summary, what changed, files modified, current config state, what to do next
- **Decision log entry**: When a non-trivial choice is made (threshold, architecture, tool selection, workflow change). Include rationale
- **Architecture doc**: When defining or significantly changing a module's design — interfaces, data flow, schema, component responsibilities. Link from relevant phase plan
- **Design note**: When discussing a future feature that needs more thought. Link from the relevant phase plan
- **Phase plan**: When starting a new implementation phase. Include tasks, dependencies, exit criteria. Plans that are abandoned should be marked `ABANDONED` with a brief explanation of why — failed experiments are valuable knowledge
- **Spike**: When you need to test a hypothesis or compare options before committing to a decision. Keep it short and focused

### Cross-References
- Always link architecture and design docs from the relevant phase in `plans/`
- Link to thesis docs when implementation decisions trace back to framework rules (e.g., `See: thesis/04_RISK_MANAGEMENT.md`)
- Update `00-project-overview.md` latest checkpoint pointer after each checkpoint
- Use relative paths for links (e.g., `../design/01-scheduling-options.md` from `plans/`)

### Staleness Policy
- `00-project-overview.md` must be updated whenever a new phase begins or a major decision changes direction
- If the overview's latest checkpoint pointer is more than 2 sessions behind, update it before doing anything else
- Stale overview = unreliable context = bad decisions

### Handling Failed/Abandoned Work
- Phase plans that don't work out: mark status as `ABANDONED` in the plan file header, add a "Why It Failed" section
- Decisions that are reversed: mark as `SUPERSEDED` in the decisions log, reference the new decision that replaces it
- Spikes that prove a hypothesis wrong: keep the file, note the negative result — knowing what doesn't work is as valuable as knowing what does

### Session Start Protocol
1. Read `00-project-overview.md`
2. Read the latest checkpoint (linked from overview)
3. Read `01-decisions-log.md` for context on past choices
4. Continue from "What To Do Next" in the checkpoint
