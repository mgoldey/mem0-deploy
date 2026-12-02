# mem0 — local self-hosted stack (podman)

mem0's REST API server with pgvector + Neo4j, running rootless under podman on
macOS. The LLM (fact extraction) goes through an **OpenAI-compatible** gateway;
embeddings come from **Ollama** on the host. No OpenAI account is used.

New here? Start with [QUICKSTART.md](QUICKSTART.md).

## Services

| Service  | Image                        | Purpose                                   |
|----------|------------------------------|-------------------------------------------|
| mem0     | `localhost/mem0-selfhost`    | REST API on `127.0.0.1:8888`              |
| postgres | `pgvector/pgvector:pg16`     | vector store + mem0 history tables        |
| neo4j    | `neo4j:5-community`          | graph memory (entities, relationships)    |

**All state is bind-mounted into the repo — nothing lives inside podman:**

| Host path         | Container path               | Contents                     |
|-------------------|------------------------------|------------------------------|
| `./data/postgres` | `/var/lib/postgresql/data`   | pgvector data                |
| `./data/neo4j`    | `/data`                      | Neo4j databases              |
| `./history`       | `/app/history`               | mem0 SQLite history          |

Back up by archiving those three directories; `data/` and `history/` are
gitignored.

## Connect to Claude

`mcp/mem0_server.py` is a dependency-free MCP (stdio, JSON-RPC) bridge to this
REST API. It exposes `add_memory`, `search_memories`, `get_memories`,
`delete_memory`, and `memory_history`.

### Claude Code (user scope — every project)

```bash
claude mcp add --scope user mem0 -- \
  python3 /path/to/mem0-deploy/mcp/mem0_server.py
claude mcp list        # mem0 ... connected
```

### Claude Code (this project only)

Copy `mcp/mcp.json.example` to `.mcp.json` in the project you want memory in,
fix the absolute path, then approve the server when Claude Code prompts:

```json
{
  "mcpServers": {
    "mem0": {
      "type": "stdio",
      "command": "python3",
      "args": ["/path/to/mem0-deploy/mcp/mem0_server.py"],
      "env": { "MEM0_URL": "http://127.0.0.1:8888" }
    }
  }
}
```

### Claude Desktop

Add under `mcpServers` in
`~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "mem0": {
      "command": "python3",
      "args": ["/path/to/mem0-deploy/mcp/mem0_server.py"],
      "env": { "MEM0_URL": "http://127.0.0.1:8888" }
    }
  }
}
```

Restart Claude Desktop after editing.

### Picking a user_id

Memories are scoped by `user_id`. The tools take it explicitly, so Claude will
ask or infer it (e.g. your name). To make it automatic, tell Claude once:

> Use `user_id: "matt"` for all mem0 calls.

## API

Base URL: `http://127.0.0.1:8888`. Interactive docs: `/docs`.

```bash
# Store memories (LLM extracts facts, embeddings + graph are written)
curl -s -X POST localhost:8888/memories -H 'Content-Type: application/json' -d '{
  "messages":[{"role":"user","content":"I prefer dark roast coffee and use Neovim."}],
  "user_id":"matt"
}'

# Semantic search
curl -s -X POST localhost:8888/search -H 'Content-Type: application/json' -d '{
  "query":"what coffee do I like?","user_id":"matt"
}'

# List / fetch / update / delete / history
curl -s "localhost:8888/memories?user_id=matt"
curl -s "localhost:8888/memories/<id>/history"

# Wipe everything (test data)
curl -s -X POST localhost:8888/reset
```

## Configuration

**Everything environment-specific lives in `.env`** (see `.env.example`).
`docker-compose.yaml` and `server/main.py` carry only generic defaults, so a
machine is fully described by its `.env` — no branching, no edits to tracked
files. `.env` is gitignored; `chmod 600` it when it holds a key.

The API key may be set in `.env` or exported in your shell (shell wins).

| Variable                | Default                                       | Notes                                     |
|-------------------------|-----------------------------------------------|-------------------------------------------|
| `MEM0_BIND` / `MEM0_PORT`| `127.0.0.1` / `8888`                          | Host listener for the API                 |
| `LLM_API_KEY`           | —                                             | Required; `.env` or shell                 |
| `LLM_BASE_URL`          | `https://your-gateway.example.com/openai/v1`   | OpenAI-compatible surface of the gateway  |
| `MEM0_LLM_MODEL`        | `gpt-4o-mini`                                 | Any model id your gateway serves          |
| `OLLAMA_BASE_URL`       | `http://host.containers.internal:11434`       | Ollama as seen from the container          |
| `MEM0_EMBED_MODEL`      | `embeddinggemma-2:latest`                     | Pulled on the host by `ollama pull`       |
| `MEM0_EMBED_DIMS`       | `768`                                         | Must match the model's output             |
| `POSTGRES_*`            | `postgres` / `postgres` / `postgres`          | Database name, user, password             |
| `NEO4J_USERNAME` / `_PASSWORD` | `neo4j` / `mem0graph`                  | Graph credentials                         |
| `NEO4J_HEAP_INITIAL` etc.| `256m` / `1g` / `256m`                        | Heap max and pagecache sizing             |

### Embeddings

`embeddinggemma-2:latest` is Google's multimodal EmbeddingGemma 2 (740M params;
registry tags `270m`, `440m`, `570m`, `740m`), producing 768-dim vectors, so
pgvector holds `vector(768)` with an HNSW index. It shares a 768-dim space with
the first EmbeddingGemma, but the vectors are not interchangeable: changing the
embedding model or `MEM0_EMBED_DIMS` requires dropping the collection first:

```bash
podman exec mem0-selfhost_postgres_1 psql -U postgres \
  -c 'drop table if exists memories; drop table if exists mem0migrations;'
podman-compose down && make up
```

Ollama must be running on the Mac; the container reaches it through
`host.containers.internal`, which the podman VM resolves to the host.

### Why the OpenAI provider

mem0's `anthropic` provider has no base-URL hook, while its `openai` provider
accepts `openai_base_url`. The gateway exposes an OpenAI-compatible endpoint, so
`provider: openai` pointed at `LLM_BASE_URL` is the shortest reliable path.
`server/main.py` is upstream's `main.py` with only the `DEFAULT_CONFIG` block
changed; every route is intact.

## Operations

```bash
make logs S=mem0     # follow one service
make ps              # status + health
make down            # stop, keep ./data and ./history
make destroy         # stop, then delete ./data/postgres, ./data/neo4j, ./history (asks first)
```

Containers use `restart: unless-stopped` and the podman machine's **user**
`podman-restart.service` is enabled, so the stack returns after a machine
restart. Reboot the VM with `podman machine stop && podman machine start` to
verify.

## Development

Runtime dependencies are declared in `pyproject.toml` and pinned in `uv.lock`;
the image is built with `uv sync --frozen`, so builds are reproducible and no
`pip install` happens by hand.

```bash
uv lock              # re-resolve after editing pyproject.toml
make lint            # ruff check
make format          # ruff format on mcp/
make security        # bandit over server/ and mcp/
make check           # lint + security
```

Lint and security tools are pinned in the `dev` dependency group, so
`uv sync --only-dev` is all a fresh checkout needs to run them.

## Rebuilding the image

Dependencies are resolved by `uv` from `uv.lock`, and the uv binary is pinned by
digest in the `Dockerfile`.

If your network intercepts TLS (corporate proxy), `uv` needs that CA at build
time. Drop it in `certs/` — the directory is gitignored apart from `.gitkeep`:

```bash
mkdir -p certs && cp /path/to/your-ca.pem certs/corp-ca.crt
make build
```

`UV_NATIVE_TLS=1` makes uv use the image's system trust store, which
`update-ca-certificates` populates from whatever is in `certs/`. On a normal
network, skip this step.

## Notes / limits

- The API has **no authentication**; it binds to `127.0.0.1` only. The
  `POST /configure` route can replace the runtime config, so do not expose the
  port.
- The MCP bridge is a thin client of the REST API; it does no caching and no
  auth. It inherits the same loopback-only boundary.
- `MEM0_TELEMETRY=False` is set — mem0 does not phone home to PostHog.
- Neo4j browser is not published. For ad-hoc queries:
  `podman exec -it mem0-selfhost_neo4j_1 cypher-shell -u neo4j -p mem0graph`

## License

Original code in this repo is Apache-2.0 (see [LICENSE](LICENSE)); the derived
`server/main.py` is mem0's Apache-2.0 code. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party terms.
