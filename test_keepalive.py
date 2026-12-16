"""Subscriptions stay alive on their own: keepalive pings and sliding renewal."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import server


def add_sub(sub_id, client_id, expires_at):
    with server.db_connect() as conn:
        conn.execute(
            "INSERT INTO subscriptions (id, client_id, event_name, arguments_json, delivery_mode, callback_url, secret, expires_at, created_at, last_delivery_at, last_delivery_status)"
            " VALUES (?, ?, 'task.dispatched', '{}', 'webhook', 'https://example.com/hook', ?, ?, ?, 0, 'verified')",
            (sub_id, client_id, "whsec_" + "QUJDREVGR0hJSktMTU5PUFFSU1RVVldY", expires_at, time.time()),
        )


def expiry(sub_id):
    with server.db_connect() as conn:
        return conn.execute("SELECT expires_at FROM subscriptions WHERE id = ?", (sub_id,)).fetchone()[0]


class Keepalive(unittest.IsolatedAsyncioTestCase):
    async def test_ping_renews_soon_and_recently_expired(self):
        seen = []

        def hook(req):
            seen.append(json.loads(req.content))
            return httpx.Response(200)

        with tempfile.TemporaryDirectory() as tmp, patch.object(server, "DB_PATH", Path(tmp) / "t.db"):
            server.init_db()
            now = time.time()
            add_sub("soon", "c1", now + 3600)           # expires in 1h -> ping
            add_sub("dead", "c1", now - 86400)          # expired 1d ago -> revive
            add_sub("fine", "c1", now + 20 * 86400)     # far away -> no ping
            async with httpx.AsyncClient(transport=httpx.MockTransport(hook)) as client:
                res = await server.keepalive_once(client)
            self.assertEqual(sorted(r["subscription_id"] for r in res), ["dead", "soon"])
            self.assertTrue(all(r["ok"] for r in res))
            self.assertTrue(all(e["data"]["subject"] == server.KEEPALIVE_MARK for e in seen))
            for sid in ("soon", "dead"):
                self.assertGreater(expiry(sid), now + 29 * 86400)
            self.assertEqual(len(server.active_subscriptions("task.dispatched")), 3)

    async def test_failed_ping_does_not_renew(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server, "DB_PATH", Path(tmp) / "t.db"):
            server.init_db()
            now = time.time()
            add_sub("soon", "c1", now + 3600)
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(410))) as client:
                res = await server.keepalive_once(client)
            self.assertFalse(res[0]["ok"])
            self.assertLess(expiry("soon"), now + 7200)

    def test_activity_renews_client_subscriptions(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server, "DB_PATH", Path(tmp) / "t.db"):
            server.init_db()
            now = time.time()
            add_sub("a", "c1", now + 60)
            add_sub("b", "c2", now + 60)
            server.renew_subscriptions(client_id="c1")
            self.assertGreater(expiry("a"), now + 29 * 86400)
            self.assertLess(expiry("b"), now + 120)
