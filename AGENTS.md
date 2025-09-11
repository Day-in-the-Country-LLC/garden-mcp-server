# Agents

Developer environment details and conventions for this repository.

- Primary machine: Apple MacBook with Apple Silicon (M2).
- OS: macOS (ARM64).
- Preferred Python: 3.11 or newer (universal2/arm64 build on macOS).
- Package & environment manager: `uv` (always use `uv`).

Notes for Apple Silicon (M2):

- Use an ARM64 Python build to avoid Rosetta shims. On Homebrew, install with `brew install python@3.11` (or newer).
- Some scientific or network packages may offer universal wheels; if build tools are needed, install `brew install cmake pkg-config`.
- Local macOS files like `.DS_Store` are ignored by Git in this repo.

uv usage (always)

- Create environment: `uv venv --python 3.11`
- Install project (with dev tools): `uv pip install -e .[dev]`
- Run any command in env: `uv run <cmd>` (e.g., `uv run garden-mcp-server`, `uv run pytest`).
- Optionally, generate a lockfile: `uv lock` (commit `uv.lock` to the repo when created).

MCP development conventions:

- All tools and server code are written in Python and organized under `src/`.
- Code is type-annotated and commented for readability.
- Ruff is used for linting; run `uv run ruff check .` before committing.
- Tests use `pytest`; run `uv run pytest` locally. Write unit tests for all new functions, and add integration tests when appropriate.

BYOT/K policy (Bring Your Own Token/Key)

- For any paid 3rd‑party API tool (e.g., Plant.id, weather providers with paid tiers):
  - Tool interfaces MUST accept a per‑request credential parameter (e.g., `plant_id_api_key`).
  - For public deployments, do NOT rely on server env keys; callers are expected to supply their own keys.
  - If an env key is supported, fallback MUST be gated behind authentication and a scope check. Use `GARDEN_INTERNAL_SCOPE` (default: `internal`) to allow only internal callers to use server‑held keys.
  - Never log or persist user‑supplied keys. Use only to call the provider.
  - Add unit tests for key selection policy (per‑request key preferred, scope‑guarded fallback, and clear error otherwise).
  - Document the parameter, the policy, and any required scopes in README.

Current implementation examples:

- Plant identification (Plant.id):
  - Tool: `tool_identify_plant(..., plant_id_api_key=None)`
  - Policy helper selects between the user key and `GARDEN_PLANT_ID_API_KEY` only if the caller has scope `GARDEN_INTERNAL_SCOPE`.

Storage and uploads (GCS)

- Prefer BYOS (Bring Your Own Storage):
  - Clients pass `image_url` pointing to their own signed URL, or `image_base64` inline.
- Optional internal helper route `/upload-url` (pre‑signed GCS URLs):
  - Controlled via `GARDEN_UPLOAD_URL_POLICY`:
    - `disabled`: do not expose the helper.
    - `internal` (default): require auth scope `GARDEN_INTERNAL_SCOPE`.
    - `public`: allow anyone (not recommended).
  - Requires `GARDEN_GCS_BUCKET` and Cloud Run SA permissions (storage.objects.create). Do not enable `public` for shared buckets.

Auth & secrets

- Repo stays public; no secrets committed.
- Inject secrets via Cloud Run with Secret Manager mappings.
- Use JWT or Cloud Run IAM to authenticate callers. Scopes: `GARDEN_INTERNAL_SCOPE` controls server‑held key fallback.


Secrets and authentication

- This repository is public; never commit API keys, OAuth tokens, or secrets.
- All tools requiring auth must read credentials from environment variables (e.g., `GARDEN_WEATHER_API_KEY`).
- The server loads a `.env` file at startup for local development. `.env` is git‑ignored.
- Usage examples:
  - `GARDEN_WEATHER_API_KEY=sk_live_... uv run garden-mcp-server`
  - Create `.env` with `GARDEN_WEATHER_API_KEY=...`, then `uv run garden-mcp-server`.
- Plant identification requires Plant.id: set `GARDEN_PLANT_ID_API_KEY` in your environment (local `.env`) or deploy and map a Cloud Secret to this env var in Cloud Run.
