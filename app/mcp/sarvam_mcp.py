"""MCP server wrapping the Sarvam Vision API.

Exposes one tool: ``extract_document_fields`` that calls the India-hosted
Sarvam API and returns structured JSON suitable for the extraction agent.

Run with: python -m app.mcp.sarvam_mcp
"""

import asyncio
import json
import sys

import structlog

import mimetypes

from app.infra.llm.sarvam_client import SarvamVisionClient
from app.infra.s3 import S3Client

logger = structlog.get_logger(__name__)

_TOOL_SCHEMA = {
    "name": "extract_document_fields",
    "description": (
        "Extract structured fields from a claim document stored in S3. "
        "All processing is performed by Sarvam (India-hosted). "
        "Returns a JSON object with claim fields."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "s3_key": {
                "type": "string",
                "description": "S3 object key for the document to process.",
            },
            "doc_type": {
                "type": "string",
                "description": "Document type hint (e.g. 'DISCHARGE_SUMMARY', 'BILL').",
            },
        },
        "required": ["s3_key"],
    },
}


async def _handle_request(request: dict) -> dict:
    """Dispatch an MCP JSON-RPC request to the correct handler.

    Args:
        request: Parsed MCP JSON-RPC 2.0 request dict.

    Returns:
        MCP JSON-RPC 2.0 response dict.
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
                "serverInfo": {"name": "sarvam-mcp", "version": "1.0.0"},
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
    """Execute the extract_document_fields tool.

    Args:
        req_id: JSON-RPC request ID for correlation.
        params: Tool call parameters containing ``name`` and ``arguments``.

    Returns:
        JSON-RPC result with tool output or error.
    """
    tool_name = params.get("name")
    if tool_name != "extract_document_fields":
        return _error_response(req_id, -32602, f"Unknown tool: {tool_name}")

    args: dict = params.get("arguments", {})
    s3_key: str = args.get("s3_key", "")
    doc_type: str = args.get("doc_type", "UNKNOWN")

    if not s3_key:
        return _error_response(req_id, -32602, "s3_key is required")

    log = logger.bind(tool="extract_document_fields", doc_type=doc_type)
    log.info("sarvam_mcp.tool_call.start")

    try:
        file_bytes = await S3Client().download(s3_key)
        mime_type, _ = mimetypes.guess_type(s3_key)
        fields = await SarvamVisionClient().extract(
            file_bytes=file_bytes,
            mime_type=mime_type or "application/octet-stream",
        )
        log.info("sarvam_mcp.tool_call.done")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(fields)}],
                "isError": False,
            },
        }
    except Exception as exc:
        log.error("sarvam_mcp.tool_call.error", error=str(exc))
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
            logger.error("sarvam_mcp.loop_error", error=str(exc))


if __name__ == "__main__":
    asyncio.run(_stdio_loop())
