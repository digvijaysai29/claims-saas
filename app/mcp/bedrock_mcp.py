"""MCP server wrapping the AWS Bedrock fallback LLM.

Exposes one tool: ``llm_complete`` that calls Bedrock Claude (ap-south-1)
with a prompt and optional system instruction.

Run with: python -m app.mcp.bedrock_mcp
"""

import asyncio
import json
import sys

import structlog

from app.infra.llm.bedrock_client import BedrockClient

logger = structlog.get_logger(__name__)

_TOOL_SCHEMA = {
    "name": "llm_complete",
    "description": (
        "Generate a text completion using AWS Bedrock Claude (India region). "
        "Use for recommendation rationale, natural-language summaries, and "
        "structured JSON extraction that Sarvam could not handle. "
        "MUST NOT be called with raw PII outside a claims processing context."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "prompt": {
                "type": "string",
                "description": "User-turn prompt text.",
            },
            "system": {
                "type": "string",
                "description": "Optional system instruction.",
                "default": "",
            },
            "max_tokens": {
                "type": "integer",
                "description": "Maximum tokens in the response (default 1024).",
                "default": 1024,
            },
        },
        "required": ["prompt"],
    },
}


async def _handle_request(request: dict) -> dict:
    """Dispatch an MCP JSON-RPC 2.0 request to the correct handler.

    Args:
        request: Parsed JSON-RPC 2.0 request dict.

    Returns:
        JSON-RPC 2.0 response dict.
    """
    method = request.get("method", "")
    req_id = request.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "bedrock-mcp", "version": "1.0.0"},
            },
        }

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": [_TOOL_SCHEMA]},
        }

    if method == "tools/call":
        return await _handle_tool_call(req_id, request.get("params", {}))

    return _error_response(req_id, -32601, f"Method not found: {method}")


async def _handle_tool_call(req_id: object, params: dict) -> dict:
    """Execute the llm_complete tool.

    Args:
        req_id: JSON-RPC request ID for correlation.
        params: Tool call parameters containing ``name`` and ``arguments``.

    Returns:
        JSON-RPC result with completion text or error content.
    """
    tool_name = params.get("name")
    if tool_name != "llm_complete":
        return _error_response(req_id, -32602, f"Unknown tool: {tool_name}")

    args: dict = params.get("arguments", {})
    prompt: str = args.get("prompt", "")
    system: str = args.get("system", "")
    max_tokens: int = int(args.get("max_tokens", 1024))

    if not prompt:
        return _error_response(req_id, -32602, "prompt is required")

    logger.info("bedrock_mcp.tool_call.start", max_tokens=max_tokens)

    try:
        client = BedrockClient()
        text = await client.complete(prompt=prompt, system=system, max_tokens=max_tokens)
        logger.info("bedrock_mcp.tool_call.done")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": text}],
                "isError": False,
            },
        }
    except Exception as exc:
        logger.error("bedrock_mcp.tool_call.error", error=str(exc))
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": f"Error: {exc}"}],
                "isError": True,
            },
        }


def _error_response(req_id: object, code: int, message: str) -> dict:
    """Build a JSON-RPC error response."""
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }


async def _stdio_loop() -> None:
    """Read newline-delimited JSON-RPC from stdin; write responses to stdout."""
    while True:
        try:
            raw = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
            if not raw:
                break
            request = json.loads(raw)
            response = await _handle_request(request)
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
        except (json.JSONDecodeError, EOFError):
            break
        except Exception as exc:
            logger.error("bedrock_mcp.loop_error", error=str(exc))


if __name__ == "__main__":
    asyncio.run(_stdio_loop())
