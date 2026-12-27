# Git & AI assistance

## Git (safe subset)

```sh
dayo-studio git-init <project> --yes
dayo-studio git-status <project>
dayo-studio git-add <project>
dayo-studio git-commit <project> "message" --yes
dayo-studio git-log <project>
dayo-studio git-diff <project> [--staged]
dayo-studio git-branch <project> [name --yes]
dayo-studio git-remotes <project>
```

Commits need your git identity (Studio never invents
one) and explicit confirmation. There is no push/pull
in Studio by design — your terminal, your credentials.

## AI developer assistant

Local (offline, no consent needed):

- `dayo-studio ai-explain <file>` — AST summary
- `dayo-studio ai-error "<output>"` — error class +
  safe next steps
- `dayo-studio ai-tests <file>` — unittest skeleton
  (explicit skips; review before running)
- `dayo-studio ai-perms <project>` — permissions in
  plain language

Optional LLM explanation delegates to Phase 17
(`dayo_ai`) only when a provider is configured and you
pass consent. AI output is text to review — Studio
never applies it silently, never runs it, and never
sends project files except the exact text you submit.
