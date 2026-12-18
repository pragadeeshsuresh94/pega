import logging
import os
import sys
import time
from urllib import response
import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("pega-2x-mcp")

load_dotenv()

PEGA_BASE_URL = os.getenv("PEGA_BASE_URL", "").rstrip("/")
PEGA_CLIENT_ID = os.getenv("PEGA_CLIENT_ID", "")
PEGA_CLIENT_SECRET = os.getenv("PEGA_CLIENT_SECRET", "")
PEGA_TOKEN_URL = os.getenv("PEGA_TOKEN_URL", "")

mcp = MCPServer("pega-2x-connector")

_token_cache: dict[str, str | float | None] = {
    "access_token": None,
    "expires_at": 0.0,
}


def _validate_config() -> None:
    missing = [
        name
        for name, val in [
            ("PEGA_BASE_URL", PEGA_BASE_URL),
            ("PEGA_CLIENT_ID", PEGA_CLIENT_ID),
            ("PEGA_CLIENT_SECRET", PEGA_CLIENT_SECRET),
            ("PEGA_TOKEN_URL", PEGA_TOKEN_URL),
        ]
        if not val
    ]
    if missing:
        raise RuntimeError(
            f"Missing required environment variables in .env: {', '.join(missing)}"
        )
    if not PEGA_BASE_URL.startswith(("http://", "https://")):
        raise RuntimeError(
            f"PEGA_BASE_URL must start with 'http://' or 'https://', got: {PEGA_BASE_URL!r}"
        )


async def get_pega_token() -> str:
    """Fetch or reuse a valid OAuth 2.0 Bearer token from Pega platform."""
    _validate_config()
    now = time.time()
    cached_token = _token_cache["access_token"]
    expires_at = float(_token_cache["expires_at"] or 0.0)

    if isinstance(cached_token, str) and cached_token and now < (expires_at - 30):
        return cached_token

    logger.info("Requesting new OAuth 2.0 token from Pega platform")
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            PEGA_TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(PEGA_CLIENT_ID, PEGA_CLIENT_SECRET),
        )
        response.raise_for_status()
        payload = response.json()

    token = payload["access_token"]
    _token_cache["access_token"] = token
    _token_cache["expires_at"] = now + int(payload.get("expires_in", 3600))
    return token


async def pega_request(
    method: str,
    path: str,
    json_body: dict | None = None,
    params: dict | None = None,
) -> dict:
    """Execute an authenticated HTTP request against Pega platform DX API."""
    token = await get_pega_token()
    logger.info("PEGA_BASE_URL=%r, path=%r", PEGA_BASE_URL, path)
    url = f"{PEGA_BASE_URL}{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",

    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.request(
            method,
            url,
            headers=headers,
            json=json_body,
            params=params,
        )

        logger.info("Pega response %s %s -> %s", method, url, response.status_code)

        if response.status_code >= 400:
            logger.error("Pega error body: %s", response.text)
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                detail = response.text.strip()
                raise RuntimeError(
                    f"Pega API error ({response.status_code}) on {method} {path}: {detail}"
                ) from exc

        if not response.text:
            return {"status": "ok", "http_status": response.status_code}

        return response.json()


@mcp.tool()
async def get_pega_case_types() -> dict:
    """Retrieve available Pega platform Case Types that the authenticated operator can create."""
    return await pega_request("GET", "/api/v1/casetypes")


@mcp.tool()
async def create_pega_case(case_type_id: str, content: dict) -> dict:
    """
    Create a new Case in Pega Platform.

    Args:
        case_type_id: The Pega class name of the case type (e.g., 'MyOrg-Work-Onboarding').
        content: Dictionary of case properties to populate at creation (e.g., {'CustomerName': 'Jane Doe'}).
    """
    payload = {
        "caseTypeID": case_type_id,
        "processID": "pyStartCase",
        "content": content,
    }
    result = await pega_request("POST", "/api/v1/cases", json_body=payload)
    case_id = result.get("caseID") or result.get("caseId") or result.get("ID")
    message = (
        f"Case created successfully. Case ID: {case_id}."
        if case_id
        else "Case creation completed. See the response details below."
    )
    # MCP returns this object as the tool result; Copilot can display the
    # message and use the original API JSON as structured context.
    return {"message": message, "result": result}


@mcp.tool()
async def get_pega_case_details(case_id: str) -> dict:
    """
    Fetch full details, status, and properties of a specific Pega platform case.

    Args:
        case_id: The full pzInsKey or case ID (e.g., 'MYORG-WORK O-1001').
    """
    return await pega_request("GET", f"/api/v1/cases/{case_id}")


@mcp.tool()
async def get_pega_data_page(data_page_name: str, params: dict | None = None) -> dict:
    """
    Query a Pega platform Data Page via DX API v1.

    Args:
        data_page_name: Name of the Data Page (e.g., 'D_CustomerList').
        params: Optional key-value query parameters required by the Data Page.
    """
    return await pega_request("GET", f"/api/v1/data/{data_page_name}", params=params)


if __name__ == "__main__":
    mcp.run(transport="stdio")
