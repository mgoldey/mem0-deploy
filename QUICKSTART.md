# Quickstart

Zero to "Claude remembers things" in five steps.

## Prerequisites

- Podman machine running: `podman machine start`
- `uv` installed (`brew install uv`) — it builds the image env from `uv.lock`
  and runs the linters
- Ollama running on the Mac with the embedding model:
  ```bash
  ollama pull embeddinggemma-2:latest
  ollama list | grep embeddinggemma
  ```
- An API key for your OpenAI-compatible gateway — mem0 uses it for the LLM that
  extracts facts. It goes in `.env` (or your shell, which wins).

## 1. Configure

```bash
cd ~/mem0-deploy
cp .env.example .env
chmod 600 .env
# then edit .env: LLM_API_KEY, LLM_BASE_URL, MEM0_LLM_MODEL, and anything else
# that differs on this machine. This file is the only thing that changes
# between machines.
```

The defaults are already what this repo uses:

| Setting | Value |
|---|---|
| LLM | `gpt-4o-mini` via your gateway |
| Embeddings | `embeddinggemma-2:latest` via host Ollama (768 dims) |

## 2. Build

Only needed once, or after changing the `Dockerfile` / `server/main.py`:

```bash
mkdir -p certs && cp /path/to/your-ca.pem certs/corp-ca.crt
make build
```

## 3. Start

```bash
make up
make ps       # wait until mem0 shows (healthy)
```

## 4. Verify

```bash
make smoke
# == add ==      extracted: ['Favorite board game is Settlers of Catan']
# == search ==   0.321  Favorite board game is Settlers of Catan
# PASS
```

If that passes, the API, pgvector, Neo4j, the gateway and Ollama are all wired
correctly.

## 5. Connect Claude Code

One command, user scope (available in every project):

```bash
claude mcp add --scope user mem0 -- \
  python3 /path/to/mem0-deploy/mcp/mem0_server.py
```

Check it:

```bash
claude mcp list          # mem0 ... connected
```

The bridge has no dependencies — it is plain stdlib Python talking to
`http://127.0.0.1:8888`. If you move the repo, update the path.

### Try it

In a Claude Code session:

> Remember that I always deploy with podman, never docker.

> What do I use to deploy? (use mem0)

> Do I have any memories about my editor preferences?

Claude will call `add_memory`, `search_memories`, or `get_memories` as needed.

### Claude Desktop instead

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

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

Restart Claude Desktop afterwards.

## Everyday commands

```bash
make up          # start
make down        # stop (keeps ./data and ./history)
make logs S=mem0 # follow logs
make smoke       # end-to-end check
make reset       # wipe memories (keeps schema)
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `make ps` never shows healthy | postgres/neo4j still booting | `make logs S=postgres`, wait 30s |
| `mem0 unreachable at ...:8888` | stack not up | `make up` |
| `connection refused ...:11434` in mem0 logs | Ollama not running | start Ollama; `curl localhost:11434/api/tags` |
| `model 'embeddinggemma-2:latest' not found` | model not pulled | `ollama pull embeddinggemma-2:latest` |
| add_memory returns 500 with gateway 403 | model not allowed on virtual key | pick an allowed model in `.env` |
| build fails on `files.pythonhosted.org` cert | proxy CA missing from build context | `cp /path/to/your-ca.pem certs/corp-ca.crt` |
| `expected 1536 dimensions, not 768` | changed embedder with old data | `make destroy && make up` (destructive) |
