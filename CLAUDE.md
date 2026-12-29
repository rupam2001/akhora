# Akhora

Local voice practice assistant. Read `docs/BRD.md` and `docs/TRD.md` first.

## Rules
- Build one milestone at a time.
- Run tests before finishing: `cd backend && uv run pytest`.
- Keep every model behind an interface. Model names and revisions live in `models.yaml`, never in code.
- Send no user data off the machine. Do not write transcripts to logs.
- UI uses AlignUI free Base Components (MIT; keep the notice). Never add AlignUI Pro blocks or templates: their licence bans public repositories.
- Keep `docs/TRACKER.md` current: update it whenever a step finishes, is blocked or changes, and log decisions there.
