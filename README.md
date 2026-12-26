# JevCity — Autonomous Decision Intelligence

A simulated emergency command centre for studying how incident decisions change when reports conflict, resources are scarce, or a human needs to intervene. JevCity runs locally: seeded simulations, a deterministic policy guardrail, an append-only audit chain, and a React dashboard built on OpenStreetMap extracts of Peshawar.

**Core principle:** *Laya proposes; deterministic policy guardrail decides.* Advisory models never bypass the safety rules.

---

## Quick start

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), Node.js, and pnpm 10.34.x.

```bash
uv sync --frozen                         # Python environment
(cd dashboard && pnpm install --frozen-lockfile && pnpm build)   # dashboard → dashboard/dist
uvicorn jevcity.api.app:app --no-proxy-headers --port 8200
```

Open **http://127.0.0.1:8200** (dashboard) or **http://127.0.0.1:8200/docs** (API).
With no login configured, the app starts as an **open demo**. All runtime settings are environment variables — see [`.env.example`](.env.example).

### Test sign-in (optional)

Sign-in is off by default. To use the test account `professor` (role `admin`):

```bash
uv run python -m jevcity.api.access add professor --role admin --name "Professor"
# prompts twice for a 10–256 character password; use the test password supplied with your demo setup
JEVCITY_LOGIN=1 uv run uvicorn jevcity.api.app:app --no-proxy-headers --port 8200
```

Sign in at `http://127.0.0.1:8200/dashboard` with username `professor` and that password.
Accounts are stored hashed in `jevcity/audit/accounts.db` (gitignored; change with `JEVCITY_ACCOUNTS_PATH`).
Manage them with:

```bash
uv run python -m jevcity.api.access list
uv run python -m jevcity.api.access password <username>
uv run python -m jevcity.api.access remove <username>
```

Roles: `admin`, `manager`, `operator`, `reviewer`, `auditor`. Sessions last 12 hours. See [Sign-in and roles](docs/jevcity/USER_GUIDE.md) for details.

---

## How it works

```mermaid
flowchart TD
    SIM["Seeded simulation\nclock, reports, bad data, Sybil flood"] --> VAL["1 · Validate\nhard reject / soft flag"]
    VAL --> FEAT["2 · Features\nsimulated time only"]
    FEAT --> ML["3 · ML triad\nseverity · traffic · anomaly"]
    ML --> LAYA["4 · Laya adapter\nmock | cache | live · fail-closed"]
    LAYA --> GUARD["5 · Guardrail\n16 invariants · 18 rules"]
    GUARD --> ALLOC["6 · Allocate\ngreedy · contention honest"]
    ALLOC --> DEC["Decision record\nlineage · override tiers"]
    DEC --> AUDIT[("Append-only audit\nSHA-256 chain")]
    POL["Policy position\nRESPONSE_TIME | EQUITY | ECO"] --> GUARD
    GUARD -.->|"dry run only"| WIF["What-If sandbox\nzero live writes"]
    DEC --> API["FastAPI :8200 · 43 routes"]
    AUDIT --> API
    API --> DASH["Dashboard (React + TS + Vite)"]
```

- **Deterministic under pinned seeds:** the same policy position produces identical decisions across restarts.
- **Human authority:** overrides require an actor and reason and are server-classified into `LOW`, `HIGH`, or `BREAK_GLASS` friction tiers.
- **Tamper-evident history:** every decision and override is appended to a hash chain verifiable with `GET /api/audit/verify`.
- **What-If sandbox:** explores alternative policy positions without writing to live state.
- **Vision evidence:** uploaded images produce structured `VisionFacts` attached as evidence only, never authority (`uv sync --frozen --extra vision` for the live VLM).
- **City exercise mode:** opt-in multi-incident scenarios staged on the local street graph, including a scarcity variant.

The API (port 8200) serves the built dashboard at `/` when `dashboard/dist` exists. For frontend development, run `pnpm --dir dashboard dev` (proxies `/api` to `:8200`).

---

## Verification

```bash
uv run ruff check .                      # Python lint
uv run pytest -q                         # model-free test suite
(cd dashboard && pnpm run lint && pnpm run test && pnpm run build)
```

Model-tier evaluation (`uv run pytest -q -m model`) requires Apple Silicon and the local Laya checkpoint. Browser end-to-end checks live in `dashboard/e2e/`.

---

## Honest limitations

JevCity is an educational research application, **not production emergency software**:

- Units, availability, movement, and station coordinates are simulated; there is no live GPS or real Rescue 1122 dispatch access.
- `mock` feed mode is deterministic and seeded; `live` mode polls public weather, seismic, GDACS, EONET, flood, and news sources for advisory context only, and requires network access and configuration.
- Visual road routes are local OpenStreetMap extracts or an optional self-hosted OSRM; they are estimates, not live traffic.
- Native Laya model inference and its frozen accuracy/calibration gates require Apple Silicon and the checkpoint; portable runs use the mock adapter.

---

## Docs

- [`JevCity-Simple-Guide.pdf`](JevCity-Simple-Guide.pdf) — short guide
- [`docs/jevcity/USER_GUIDE.md`](docs/jevcity/USER_GUIDE.md) — operator guide, sign-in, live mode
- [`docs/jevcity/DEMO_RUNBOOK.md`](docs/jevcity/DEMO_RUNBOOK.md) — rehearsed demo script and pass criteria
- [`docs/jevcity/ARCHITECTURE.md`](docs/jevcity/ARCHITECTURE.md), [`docs/jevcity/API.md`](docs/jevcity/API.md) — design and endpoint reference
- [`docs/jevcity/QA.md`](docs/jevcity/QA.md), [`docs/KANBAN.md`](docs/KANBAN.md) — test-loop findings and development history
- [`BLUEPRINT.md`](BLUEPRINT.md) — ADIP research blueprint; [`.env.example`](.env.example) — configuration reference

---

## Origin and attribution

Built on the full source and git history of [`Ayyankhan101/Autonomous-Decision-Intelligence-Platform-ADIP-`](https://github.com/Ayyankhan101/Autonomous-Decision-Intelligence-Platform-ADIP-), including the underlying ADIP triage platform (`adip/`, `serving/` on port 8100).

- **Laya** model and weights: [Convai Innovations](https://huggingface.co/convaiinnovations)
- **laya-mlx**: Apache-2.0 MLX port by [mizorewww](https://github.com/mizorewww/laya-mlx)
- **Map and street data**: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0
