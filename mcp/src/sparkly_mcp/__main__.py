import os

import uvicorn

from sparkly_mcp.server import create_app


def main() -> None:
    host = os.getenv("MCP_HOST", "127.0.0.1")
    try:
        port = int(os.getenv("MCP_PORT", "8083"))
        local = host in {"127.0.0.1", "::1", "localhost"}
        local_hosts = (
            (f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}") if local else ()
        )
        configured_hosts = os.getenv("MCP_ALLOWED_HOSTS")
        allowed_hosts = (
            tuple(value.strip() for value in configured_hosts.split(","))
            if configured_hosts is not None
            else local_hosts
        )
        app = create_app(
            jwks_url=os.environ["MCP_JWKS_URL"],
            postgres_dsn=os.environ["MCP_POSTGRES_DSN"],
            clickhouse_dsn=os.environ["MCP_CLICKHOUSE_DSN"],
            cursor_key=os.environ["MCP_CURSOR_KEY"],
            allowed_hosts=allowed_hosts,
            allowed_origins=tuple(
                value.strip()
                for value in os.getenv("MCP_ALLOWED_ORIGINS", "").split(",")
                if value.strip()
            ),
        )
    except (KeyError, ValueError) as exc:
        raise SystemExit(f"Invalid Sparkly MCP configuration: {exc}") from None
    uvicorn.run(app, host=host, port=port, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
