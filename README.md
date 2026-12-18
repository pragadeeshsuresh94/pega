# Pega MCP Server

A Python Model Context Protocol (MCP) server that connects MCP-compatible clients to Pega Platform DX APIs. It provides tools for discovering case types, creating and retrieving cases, and querying data pages.

## Features

- OAuth 2.0 client-credentials authentication
- Automatic access-token caching and refresh
- Pega DX API v1 integration
- MCP stdio transport
- Structured JSON responses for MCP clients
- Clear configuration and HTTP error messages

## Available Tools

| Tool | Description | Parameters |
| --- | --- | --- |
| `get_pega_case_types` | Lists case types available to the authenticated operator | None |
| `create_pega_case` | Creates a Pega case | `case_type_id`, `content` |
| `get_pega_case_details` | Retrieves a case by ID or key | `case_id` |
| `get_pega_data_page` | Queries a Pega data page | `data_page_name`, optional `params` |

## Prerequisites

- Windows with Python 3.10 or later
- [uv](https://docs.astral.sh/uv/) package and environment manager
- Network access to Pega Platform
- Pega OAuth client credentials with access to the required DX APIs

## Installation

Clone or download the repository, open a terminal in the project directory, and install the locked dependencies:

```powershell
uv sync
```

## Configuration

Create a `.env` file in the project root:

```dotenv
PEGA_BASE_URL=https://your-pega-host.example/prweb
PEGA_CLIENT_ID=your-client-id
PEGA_CLIENT_SECRET=your-client-secret
PEGA_TOKEN_URL=https://your-pega-host.example/prweb/PRRestService/oauth2/v1/token
```

Configuration details:

- `PEGA_BASE_URL` - Base URL for Pega Platform. Do not include a trailing slash.
- `PEGA_CLIENT_ID` - OAuth 2.0 client ID.
- `PEGA_CLIENT_SECRET` - OAuth 2.0 client secret.
- `PEGA_TOKEN_URL` - Pega OAuth token endpoint.

The server validates all four variables at request time and requires `PEGA_BASE_URL` to use `http://` or `https://`.

> Never commit `.env` or real credentials to source control. Keep credentials in your local environment or a secret manager.

## Running the Server

Run the MCP server directly with:

```powershell
uv run server.py
```

The server uses stdio transport and is normally launched by an MCP-compatible client rather than opened in a terminal manually.

## MCP Client Configuration

For a client that supports a JSON MCP server configuration, register the server as follows:

```json
{
  "mcpServers": {
    "pega-2x-connector": {
      "command": "C:\\Users\\<your-user>\\.local\\bin\\uv.exe",
      "args": [
        "--directory",
        "C:\\path\\to\\pega-mcp-server",
        "run",
        "server.py"
      ]
    }
  }
}
```

Update both paths for your environment. The `uv` executable can also be resolved from `PATH` if the MCP client supports launching commands without an absolute executable path.

## Usage Examples

### List Case Types

Ask the MCP client:

```text
List the Pega case types I am allowed to create.
```

The client calls `get_pega_case_types`.

### Create a Case

```json
{
  "case_type_id": "MyOrg-Work-Onboarding",
  "content": {
    "CustomerName": "Jane Doe"
  }
}
```

The client calls `create_pega_case` and receives both a success message and the original Pega API response.

### Get Case Details

```json
{
  "case_id": "MYORG-WORK O-1001"
}
```

### Query a Data Page

```json
{
  "data_page_name": "D_CustomerList",
  "params": {
    "Status": "Active"
  }
}
```

## Authentication Behavior

The server requests an OAuth 2.0 bearer token using the client credentials grant. Tokens are cached in memory and reused until 30 seconds before expiration. A new token is requested automatically when the cached token expires or is missing.

Restarting the server clears the in-memory token cache.

## Project Structure

```text
.
|-- server.py                   # MCP server and Pega API tools
|-- pyproject.toml              # Project metadata and dependencies
|-- uv.lock                     # Reproducible dependency versions
|-- mcp-config.json             # Example MCP client configuration
|-- src/pega_mcp_server/        # Installed package entry point
|-- .env                        # Local secrets (not tracked)
|-- README.md
```

## Troubleshooting

### Missing environment variables

If the server reports missing variables, verify that `.env` exists in the project root and contains all required settings.

### Pega API 401 or 403 response

- Verify the client ID and secret.
- Confirm that the OAuth client is enabled.
- Confirm that the operator or OAuth client has access to the requested case type, case, or data page.

### Pega API connection failure

- Verify `PEGA_BASE_URL` and `PEGA_TOKEN_URL`.
- Confirm DNS, firewall, proxy, and TLS certificate access.
- Ensure the Pega host is reachable from the machine running the MCP server.

### MCP server not discovered

- Check the MCP client's server log.
- Verify that the configured `uv.exe` and project paths exist.
- Confirm that the MCP client invokes `server.py` with stdio transport.