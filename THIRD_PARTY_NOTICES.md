# Third-party notices

This repository is deploy glue around other projects. No third-party binaries,
model weights, or container images are redistributed here; everything is pulled
at build or run time.

| Component | License | How it is used |
|---|---|---|
| [mem0](https://github.com/mem0ai/mem0) | Apache-2.0 | `server/main.py` is derived from mem0's API server `main.py`; only the configuration block is changed. Copyright mem0ai. |
| [Bifrost](https://github.com/maximhq/bifrost) | Apache-2.0 | Referenced only as an OpenAI-compatible endpoint; not bundled. Any compatible gateway works. |
| [pgvector](https://github.com/pgvector/pgvector) | PostgreSQL License | Container image pulled at run time. |
| [Neo4j Community](https://neo4j.com/licensing/) | GPLv3 | Container image pulled at run time. Running it as a service imposes no source obligation; redistributing the image requires offering corresponding source. |
| [EmbeddingGemma 2](https://ai.google.dev/gemma/terms) | Gemma Terms of Use | Model weights pulled by Ollama at run time, not redistributed. The Gemma Terms and their prohibited-use policy apply to use and to any redistribution. |
| [Ollama](https://github.com/ollama/ollama) | MIT | Run locally on the host. |
| Python dependencies | Per package (see `uv.lock`) | Installed from PyPI at build time. |

`LICENSE` covers the original code in this repository (compose file, Dockerfile,
MCP bridge, scripts, documentation). The derived `server/main.py` remains
Apache-2.0, Copyright mem0ai, per the terms above.
