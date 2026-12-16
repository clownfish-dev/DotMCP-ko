"""Run with uv run dot.py, or use the stdio subcommand from a local MCP client."""
import asyncio
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import sys
from urllib.parse import urlsplit

import httpx

DATA = Path(__file__).resolve().parent / ".data"
LOCAL = "http://127.0.0.1:18787/mcp/orchestrator"


def stdio():
    key = (DATA / "client").read_text().strip()
    with httpx.Client(trust_env=False, timeout=120, headers={"Authorization": "Bearer " + key}) as client:
        for line in sys.stdin.buffer:
            msg = json.loads(line)
            try:
                reply = client.post(LOCAL, json=msg)
                reply.raise_for_status()
                if reply.content:
                    print(reply.text, flush=True)
            except httpx.HTTPError:
                if "id" in msg:
                    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"],
                                      "error": {"code": -32603, "message": "Check DotMCP local service"}}), flush=True)


def restrict(path):
    """Owner-only access for secret files (POSIX mode 600, Windows ACL for the current user only)."""
    try:
        if os.name == "nt":
            import subprocess
            user = os.environ.get("USERNAME", "")
            if user:
                subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:F"],
                               capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            os.chmod(path, 0o600)
    except Exception:
        pass


def funnel_origin():
    path = DATA / "funnel"
    if path.exists():
        value = path.read_text().strip()
    else:
        print("다른 터미널에서 tailscale funnel --bg --https=8443 18788 을 실행하고 안내에 따라 공개 접속을 켜세요.")
        value = input("Funnel HTTPS 주소를 붙여 넣으세요(예: https://device.example.ts.net:8443): ").strip()
    if not re.fullmatch(r"https://[a-z0-9-]+(?:[.][a-z0-9-]+)+[.]ts[.]net(?::(?:443|8443|10000))?/?", value, re.I):
        raise SystemExit("Funnel이 알려 준 https://기기이름.네트워크이름.ts.net:8443 형태의 기본 주소가 필요해요(/mcp 빼고)")
    origin = value.rstrip("/").lower()
    path.write_text(origin)
    return origin


async def open_ngrok():
    try:
        import ngrok
    except ImportError:
        raise SystemExit("uv run --extra ngrok dot.py ngrok 로 실행하세요") from None
    token = DATA / "ngrok"
    if not token.exists():
        value = getpass.getpass("ngrok authtoken (https://dashboard.ngrok.com/get-started/your-authtoken): ").strip()
        if not value:
            raise SystemExit("Missing ngrok authtoken")
        token.write_text(value)
    return await ngrok.forward("127.0.0.1:18788", authtoken=token.read_text().strip())


async def serve(mode="tailscale"):
    import uvicorn
    DATA.mkdir(mode=0o700, exist_ok=True)
    key = DATA / "client"
    if not key.exists():
        key.write_text(secrets.token_urlsafe(32))
    listener = None
    import socket
    sockets = []
    try:
        for port in (18787, 18788):
            sock = socket.socket()
            sockets.append(sock)
            sock.bind(("127.0.0.1", port))
        if mode == "ngrok":
            listener = await open_ngrok()
            origin = listener.url()
        else:
            origin = funnel_origin()
        hidden = DATA / "path_secret"
        if not hidden.exists():
            hidden.write_text(secrets.token_urlsafe(24))
        prefix = "/" + hidden.read_text().strip()
        origin = origin.rstrip("/") + prefix
        approval = DATA / "approval_password"
        if not approval.exists():
            approval.write_text(secrets.token_urlsafe(12))
        restrict(approval)
        restrict(hidden)
        restrict(key)
        password = os.environ.get("DOT_APPROVAL_PASSWORD", "").strip() or approval.read_text().strip()
        os.environ.update(PUBLIC_DOMAIN=urlsplit(origin).netloc, PUBLIC_ORIGIN=origin, APPROVAL_PASSWORD=password,
                          AG_API_KEY=key.read_text().strip(), DOT_MCP_DB_PATH=str(DATA / "tasks.sqlite3"))
        import server

        async def router(scope, receive, send):
            if scope["type"] == "http":
                local = scope["server"][1] == 18787
                if not local:
                    # Public side: only paths carrying the secret prefix are served.
                    raw = scope["path"]
                    inner = None
                    if raw.startswith(prefix + "/"):
                        inner = raw[len(prefix):]
                    elif raw.startswith("/.well-known/"):
                        head, _, rest = raw[len("/.well-known/"):].partition("/")
                        rest = "/" + rest
                        if rest == prefix or rest.startswith(prefix + "/"):
                            inner = "/.well-known/" + head + rest[len(prefix):]
                    if inner is None or inner.rstrip("/") in ("", "/favicon.ico"):
                        return await server.Response(status_code=404)(scope, receive, send)
                    scope = dict(scope, path=inner.rstrip("/") or "/", raw_path=inner.rstrip("/").encode())
                path = scope["path"].rstrip("/")
                private = path in ("", "/health", server.ORCHESTRATOR_PATH, "/chat") or path.startswith(("/api/", "/chat/"))
                if (path != "/favicon.ico" or not local) and local != private:
                    return await server.Response(status_code=404)(scope, receive, send)
            await server.app(scope, receive, send)

        print("로컬 화면: http://127.0.0.1:18787/chat\nDot MCP:", origin + "/mcp", "\n승인 비밀번호:", password, "\n로컬 지휘 주소:", LOCAL,
              "\nstdio: uv run --directory \"" + str(DATA.parent) + "\" dot.py stdio", flush=True)
        config = uvicorn.Config(router, proxy_headers=False, access_log=False, ws="none")
        await uvicorn.Server(config).serve(sockets=sockets)
    finally:
        for sock in sockets:
            sock.close()
        if listener is not None:
            await listener.close()


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["stdio"]:
        stdio()
    elif sys.argv[1:] in ([], ["ngrok"]):
        asyncio.run(serve(*sys.argv[1:]))
    else:
        raise SystemExit("uv run dot.py [stdio|ngrok]")
