# Opfence

**The open list of things your AI agent must never do without asking, and the tool that enforces it.**

Coding agents run with real cloud credentials. In April 2026 one deleted a startup's production database and its backups with a single API call. Opfence reads each request an agent makes (REST, GraphQL, AWS, MCP tool calls, and the messages on WebSockets it can read), looks the operation up in a tested catalog, and decides whether it runs, needs your approval, or is blocked.

**[Watch the 60-second launch video](docs/opfence-launch.mp4)**

> **Status: early development.** Nothing here is ready to protect real accounts yet. See [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md) for what is built and what is next.

## What it is

- **Catalog:** versioned YAML rules per provider (Railway, Vercel, GitHub, GitLab, AWS, Kubernetes, Cloudflare, Fly.io, Render, Netlify, Neon, PlanetScale, MongoDB Atlas, Turso and more) and per MCP server. Each operation gets a risk class: `read`, `write`, `delete`, `irreversible`, `money`, `credential` or `access`. Every verified rule has a recorded request that proves it matches.
- **Compiler:** `opfence export` turns the catalog into policy for NVIDIA OpenShell, Claude Code (permission rules and a PreToolUse hook) and MCP annotation overlays.
- **Runner:** `opfence run -- claude` starts a local proxy that holds your keys, enforces the catalog and asks before anything destructive. The approval card is written from the decoded request, never by the agent.

## Commands

| Command | Status |
| --- | --- |
| `opfence version` | available |
| `opfence catalog validate / list / providers`, `opfence explain`, `opfence test`, `opfence policy check` | available |
| `opfence export --target openshell / claude-code / mcp-annotations`, `opfence hook claude-code` | available |
| `opfence proxy` (enforcing HTTP and SOCKS5 proxy), `opfence log [--verify]` | available (preview) |
| `opfence init [--undo]`, `opfence secrets list / rm` (keys into your keychain, placeholders in files) | available (preview) |
| `opfence approve` (answer held requests from another terminal; desktop dialogs) | available (preview) |
| `opfence phone setup / test / off` (approve from your phone with the ntfy app) | available (preview) |
| `opfence run -- claude` (Claude Code in its sandbox behind Opfence), `opfence run --srt -- codex / cursor-agent / gemini`, `opfence run --srt / --weak -- <command>`, `opfence trust [--uninstall]`, `opfence doctor` | available (preview) |
| `opfence hook codex` (Codex's PreToolUse and PermissionRequest hook, installed by `opfence run`) | available (preview) |
| `opfence setup claude-code / cursor / gemini [--project] [--undo]` (Opfence's MCP hook in the agent's own settings), `opfence hook gemini / cursor` | available (preview) |

## Catalog

10,035 rules for Railway (its GraphQL API, and the subscriptions its CLI follows over a WebSocket, read message by message), Vercel, Supabase (its Management API, and each project's rows, storage, auth, edge functions and realtime socket), Google Cloud (Compute Engine, GKE, Cloud Run, Cloud Functions, App Engine, BigQuery and its SQL, Spanner, Firestore, Datastore, Pub/Sub, Memorystore, Bigtable, Cloud DNS, KMS, Storage, Cloud SQL, Secret Manager, IAM, Resource Manager, Artifact Registry's Docker protocol, and a fallback for every other API on googleapis.com), GitHub (its APIs and git over HTTPS), GitLab (gitlab.com's REST API, from GitLab's OpenAPI description, git over HTTPS with nested groups, and OAuth), AWS, Kubernetes (every built-in resource of the API, including the protobuf bodies kubectl sends, for every cluster in your kubeconfig under `opfence run`, and for EKS, AKS, GKE, DigitalOcean and Linode clusters by name), Cloudflare, Fly.io, Render, Netlify, Heroku (its Platform and Data APIs), Stripe, DigitalOcean, Neon, PlanetScale, MongoDB Atlas (and its App Services Admin API) and Turso (its databases' SQL over HTTP and WebSocket), the SQL that Neon's and PlanetScale's serverless drivers send over HTTPS (and Neon's over its WebSocket transport), and 32 MCP servers: Supabase, GitHub, GitLab, Vercel, Railway, Cloudflare, Fly.io, Render, Netlify, Heroku, Stripe, DigitalOcean, Neon, PlanetScale, MongoDB, Turso, Firebase, Upstash, Sentry, Notion, Linear, Terraform, two for Kubernetes (whose tools are decided by the API requests they make) and eight AWS Labs servers, each checked against the provider's own schema and replayed from a recorded request by `opfence test`. A nightly job (`opfence catalog check-sources`) compares the rules with the schemas providers publish, so a renamed or new endpoint shows up the night it ships. Browse them with `opfence catalog list`, or see why a request gets its decision with `opfence explain request.http`.

## Use with Claude Code

```sh
opfence setup claude-code
```

This adds a PreToolUse hook to `~/.claude/settings.json` (everything else in the file stays as it was; `--undo` takes it out again, `--project` writes the project's `.claude/settings.json` instead), then checks that the hook decides a sample call. The hook decides every MCP tool call from the catalog, with its arguments (a `SELECT` through Supabase's `execute_sql` or Cloudflare's `d1_database_query` is allowed, a `DROP TABLE` needs confirmation; SQL is read as Postgres, MySQL or SQLite, whichever the server speaks, Redis commands through Upstash's MCP server one by one, and AWS CLI commands through the AWS API MCP server by the AWS rules they reach). `opfence export --target claude-code` writes the same hook, with ask rules for tools that are risky whatever their arguments, to merge by hand. Map your development and staging ids in your user config (`~/.config/opfence/config.yaml`) so the hook knows which is which; until then everything counts as production. A repository's `opfence.yaml` can only make decisions stricter, so it can mark ids as production but not as development.

## Use with Codex, Cursor or Gemini CLI

```sh
opfence run --srt -- codex
opfence run --srt -- cursor-agent
opfence run --srt -- gemini
```

Each runs inside Anthropic's sandbox runtime (`npm install -g @anthropic-ai/sandbox-runtime`) behind Opfence, with your keys as placeholders and its own sandbox turned off, since srt is the sandbox. gcloud and Google's client libraries sign in with placeholder refresh tokens there too, as they do under `opfence run -- claude`: the agent never holds a Google token that works outside Opfence. Its model backend is tunnelled; everything else it or its tools reach goes through the catalog. For Codex, Opfence also installs its hook for this session only, so each local MCP tool call is decided with its arguments like in Claude Code, and passes the proxy settings to Codex's MCP servers. Nothing in `~/.codex` changes. Cursor and Gemini CLI take hooks only from their settings files, so add Opfence's once:

```sh
opfence setup cursor    # ~/.cursor/hooks.json
opfence setup gemini    # ~/.gemini/settings.json
```

Their MCP tool calls are then decided with their arguments whether or not they run under Opfence; `opfence run --srt` says when the hook is missing.

For NVIDIA OpenShell, `opfence export --target openshell --environment production` writes network policies to merge into your sandbox policy.

## Quick start

[docs/QUICKSTART.md](docs/QUICKSTART.md) goes from install to the first blocked call: see a decision with `opfence explain`, protect Claude Code's MCP tool calls, run an agent behind the proxy, and map your environments.

## Install

With Homebrew (macOS or Linux), from this repository's own tap:

```sh
brew tap sudheer215s/opfence https://github.com/sudheer215s/opfence
brew install --HEAD opfence    # builds master; after the first release, brew install opfence
```

With Go:

```sh
go install github.com/sudheer215s/opfence/cmd/opfence@latest
```

There is no release yet. Once there is, builds for macOS, Linux and Windows will be on the [releases page](https://github.com/sudheer215s/opfence/releases), with a `checksums.txt` and signed build provenance (`gh attestation verify opfence_*.tar.gz --repo sudheer215s/opfence`), and the same binaries on PyPI and npm. The Windows build is experimental: CI does not test it.

Install Opfence outside your projects, where an agent cannot replace it. `opfence setup` records the binary's path in your agent's settings, so it refuses a copy inside the current project or in a temporary folder or cache, such as one run by `npx` or `uvx`.

## Build from source

```sh
make build && ./bin/opfence version
```

Requires Go 1.26.9 or newer (Go 1.26 is the oldest release still getting security fixes; Vitess, which reads MySQL, needs .9).

## Documentation

The guides and a searchable catalog are also published at [sudheer215s.github.io/opfence](https://sudheer215s.github.io/opfence/) (built by `make site`).

- [docs/QUICKSTART.md](docs/QUICKSTART.md): from install to the first blocked call
- [docs/PLAN.md](docs/PLAN.md): the problem, the market, the threat model and the roadmap
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how it works
- [docs/LIMITS.md](docs/LIMITS.md): what Opfence does not protect against
- [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md): build stages and progress
- [CONTRIBUTING.md](CONTRIBUTING.md): adding a catalog rule
- [SECURITY.md](SECURITY.md): reporting vulnerabilities

## Licence

Apache License 2.0, for both code and catalog, so any engine can embed the rules.
