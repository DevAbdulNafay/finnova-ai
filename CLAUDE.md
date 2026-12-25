@AGENTS.md

# Claude Code notes

- Read `docs/BUILD_PLAN.md` and work on exactly one milestone per session.
- Use plan mode for Milestones 3, 4, 5, 6a and 6b (metrics, findings, verifier and narration, API and persistence, web UI) before writing code.
- For independent work (for example ingest/metrics, the API, and a web app built against the API in `FIXTURE_MODE`), use separate git worktrees or subagents, but only after `schema.py` is merged and the OpenAPI types are generated, because every module depends on those contracts.
- `web/` has its own commands (see `AGENTS.md`). A session that changes an API response must re-export OpenAPI and regenerate the web types.
- After finishing a milestone, run `uv run pytest -q`, `uv run ruff check .`, and (when `web/` has code) `cd web && npm test && npm run lint && npm run typecheck`, then summarize what changed and what remains.
