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


def _tailscale(*args):
    import shutil
    import subprocess
    exe = shutil.which("tailscale") or (r"C:\Program Files\Tailscale\tailscale.exe" if os.name == "nt" else None)
    if not exe or not Path(exe).exists():
        return None
    try:
        return subprocess.run([exe, *args], capture_output=True, text=True, timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return None


def ensure_funnel(port):
    """Open Funnel on the given port only and return https://<device>.ts.net[:port], or None."""
    status = _tailscale("status", "--json")
    try:
        dns = json.loads(status.stdout)["Self"]["DNSName"].rstrip(".") if status and status.returncode == 0 else ""
    except Exception:
        dns = ""
    if not dns.endswith(".ts.net"):
        return None
    served = _tailscale("serve", "status", "--json")
    try:
        web = json.loads(served.stdout or "{}").get("Web") or {} if served and served.returncode == 0 else {}
    except Exception:
        web = {}
    for hostport, conf in web.items():
        if hostport.endswith(f":{port}"):
            targets = [str(h.get("Proxy", h)) for h in (conf.get("Handlers") or {}).values()]
            if any("18788" not in t for t in targets):
                raise SystemExit(f"이 PC의 {port} 포트를 다른 서비스가 쓰고 있어요. 건드리지 않고 멈춰요. "
                                 "다른 포트를 쓰려면 DOT_FUNNEL_PORT를 정하세요(ChatGPT는 443 말고는 접속하지 않을 수 있어요).")
    opened = _tailscale("funnel", "--bg", f"--https={port}", "18788")
    text = (opened.stdout + opened.stderr) if opened else ""
    if "login.tailscale.com" in text or "https://login" in text:
        print("Tailscale이 Funnel 허용을 요청해요. 아래 링크를 브라우저에서 한 번 눌러 주세요.\n" + text.strip(), flush=True)
    return f"https://{dns.lower()}" + ("" if port == 443 else f":{port}")


def funnel_origin():
    path = DATA / "funnel"
    value = os.environ.get("DOT_FUNNEL_ORIGIN", "").strip()
    if not value and path.exists():
        value = path.read_text().strip()
    # Port: saved address wins, else DOT_FUNNEL_PORT, else 443 (ChatGPT does not connect to 8443).
    if value:
        port = urlsplit(value).port or 443
    else:
        port = int(os.environ.get("DOT_FUNNEL_PORT", "443") or 443)
    auto = ensure_funnel(port)
    if not value:
        value = auto or ""
    if not value:
        print("Tailscale을 찾지 못했어요. 다른 터미널에서 tailscale funnel --bg 18788 을 실행하세요.")
        value = input("Funnel HTTPS 주소를 붙여 넣으세요(예: https://device.example.ts.net): ").strip()
    if not re.fullmatch(r"https://[a-z0-9-]+(?:[.][a-z0-9-]+)+[.]ts[.]net(?::(?:443|8443|10000))?/?", value, re.I):
        raise SystemExit("Funnel이 알려 준 https://기기이름.네트워크이름.ts.net 형태의 기본 주소가 필요해요(/mcp 빼고)")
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
        print("\n===== 사람이 할 일 (처음 한 번) =====\n"
              "1) ChatGPT 웹 → Plugins → ＋ → Add custom MCP server\n"
              "   이름 DotMCP / Server URL: " + origin + "/mcp / 인증 OAuth → Create as a plugin\n"
              "2) 승인 화면에 위 승인 비밀번호 입력\n"
              "3) Dot 대화에서 DotMCP를 켜고 아무 말이나 보내면 Dot이 스스로 구독해요\n"
              "그다음부터는 로컬 화면(http://127.0.0.1:18787/chat)에서 Dot에게 쓰면 돼요.\n"
              "=====================================", flush=True)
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
