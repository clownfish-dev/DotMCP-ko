import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import server
from runtime_spec import ASTRA


class Flow(unittest.IsolatedAsyncioTestCase):
    async def test_event_and_result(self):
        events = []

        def webhook(req):
            body = json.loads(req.content)
            self.assertIn("webhook-signature", req.headers)
            if "challenge" in body:
                return httpx.Response(200, json={"challenge": body["challenge"]})
            events.append(body)
            return httpx.Response(200, json={})

        with tempfile.TemporaryDirectory() as tmp, patch.object(server, "DB_PATH", Path(tmp)/"test.db"), \
                patch.object(server, "validate_webhook_url", return_value=(True, "")):
            server.init_db()
            async with httpx.AsyncClient(transport=httpx.MockTransport(webhook)) as client:
                sub = await server.handle_events_subscribe(client, "test", 1, {
                    "name": "task.dispatched", "delivery": {"url": "https://example.invalid/events",
                    "secret": "whsec_" + base64.b64encode(bytes(32)).decode()}})
                self.assertIn("result", sub, sub)
                spec = dict(model=ASTRA, effort="high", prompt="test")
                run = await server.spawn_native_run(client, dict(run_title="test", agents=[spec, spec]))
                import asyncio
                await asyncio.gather(*server._DELIVERY_TASKS)
                self.assertEqual(events[0]["name"], "task.dispatched")
                self.assertIn(run["run_id"], str(server.runtime.pending({})))
                for aid in run["agent_ids"]:
                    server.runtime.report("agent_complete", dict(agent_id=aid, status="completed",
                        actual_model=ASTRA, actual_effort="high", full_output="test-answer"))
                result = await server.wait_native_runs(dict(run_id=run["run_id"], wait_mode="poll"))
                self.assertIn("test-answer", str(result))
