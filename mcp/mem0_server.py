#!/usr/bin/env python3
"""Minimal MCP stdio server for the local mem0 REST API.

No third-party dependencies: plain JSON-RPC 2.0 over stdin/stdout, calls made
with urllib. Point Claude (or any MCP client) at this file.

Environment:
    MEM0_URL   base URL of the mem0 API (default http://127.0.0.1:8888)
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_PROTOCOL = "2024-11-05"
BASE_URL = os.environ.get("MEM0_URL", "http://127.0.0.1:8888").rstrip("/")

USER_ID_DESC = "Identifier the memory is scoped to (e.g. the person's name/handle)."


def _log(msg):
    print(f"[mem0-mcp] {msg}", file=sys.stderr, flush=True)


def _request(method, path, payload=None):
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = resp.read().decode()
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise RuntimeError(f"mem0 {method} {path} -> HTTP {e.code}: {detail[:800]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"mem0 unreachable at {url}: {e.reason}") from e
    return json.loads(body) if body else {}


TOOLS = [
    {
        "name": "add_memory",
        "description": (
            "Store a memory. mem0 extracts durable facts from the text, embeds "
            "them, and links entities in the graph. Use for user preferences, "
            "decisions, and facts worth recalling later."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Text to remember."},
                "user_id": {"type": "string", "description": USER_ID_DESC},
                "metadata": {"type": "object", "description": "Optional key/value tags."},
            },
            "required": ["content", "user_id"],
        },
    },
    {
        "name": "search_memories",
        "description": "Semantic search over stored memories for a user.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language query."},
                "user_id": {"type": "string", "description": USER_ID_DESC},
                "limit": {"type": "integer", "description": "Max results (default 5)."},
            },
            "required": ["query", "user_id"],
        },
    },
    {
        "name": "get_memories",
        "description": "List all memories stored for a user.",
        "inputSchema": {
            "type": "object",
            "properties": {"user_id": {"type": "string", "description": USER_ID_DESC}},
            "required": ["user_id"],
        },
    },
    {
        "name": "delete_memory",
        "description": "Delete one memory by its id.",
        "inputSchema": {
            "type": "object",
            "properties": {"memory_id": {"type": "string", "description": "Memory UUID."}},
            "required": ["memory_id"],
        },
    },
    {
        "name": "memory_history",
        "description": "Show the change history of one memory by its id.",
        "inputSchema": {
            "type": "object",
            "properties": {"memory_id": {"type": "string", "description": "Memory UUID."}},
            "required": ["memory_id"],
        },
    },
]


def _text(value):
    """Wrap a result as MCP content blocks."""
    return {"content": [{"type": "text", "text": json.dumps(value, indent=2)}]}


def call_tool(name, args):
    if name == "add_memory":
        payload = {
            "messages": [{"role": "user", "content": args["content"]}],
            "user_id": args["user_id"],
        }
        if args.get("metadata"):
            payload["metadata"] = args["metadata"]
        return _text(_request("POST", "/memories", payload))

    if name == "search_memories":
        result = _request("POST", "/search", {"query": args["query"], "user_id": args["user_id"]})
        limit = int(args.get("limit") or 5)
        hits = result.get("results", [])[:limit]
        return _text({"results": hits})

    if name == "get_memories":
        qs = urllib.parse.urlencode({"user_id": args["user_id"]})
        return _text(_request("GET", f"/memories?{qs}"))

    if name == "delete_memory":
        mid = urllib.parse.quote(args["memory_id"])
        return _text(_request("DELETE", f"/memories/{mid}"))

    if name == "memory_history":
        mid = urllib.parse.quote(args["memory_id"])
        return _text(_request("GET", f"/memories/{mid}/history"))

    raise ValueError(f"unknown tool: {name}")


def handle(msg):
    method = msg.get("method")
    msg_id = msg.get("id")

    if method == "initialize":
        requested = (msg.get("params") or {}).get("protocolVersion")
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": requested or DEFAULT_PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "mem0-local", "version": "1.0.0"},
            },
        }

    if method in ("notifications/initialized", "initialized"):
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        params = msg.get("params") or {}
        try:
            result = call_tool(params.get("name"), params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except Exception as exc:  # surface tool errors to the client
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }

    if msg_id is None:
        return None  # unknown notification

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main():
    _log(f"serving mem0 at {BASE_URL}")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            _log(f"ignoring non-JSON line: {line[:120]}")
            continue

        response = handle(msg)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
