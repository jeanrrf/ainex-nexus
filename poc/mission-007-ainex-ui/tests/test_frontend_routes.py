import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pipecat.utils.security.allowed_origins import is_origin_allowed

mission_root = Path(__file__).resolve().parents[2]
mission_005 = mission_root / "mission-005-pipecat-voice"
sys.path.insert(0, str(mission_005))

import bot


class AinexFrontendRoutesTest(unittest.TestCase):
    def test_allowed_browser_origins_are_loopback_only(self):
        allowed = list(bot.LOCAL_ALLOWED_ORIGINS)

        self.assertEqual(
            allowed,
            ["http://127.0.0.1:7860", "http://localhost:7860"],
        )
        self.assertTrue(is_origin_allowed(allowed[0], allowed))
        self.assertTrue(is_origin_allowed(allowed[1], allowed))
        self.assertFalse(is_origin_allowed("https://attacker.example", allowed))

    def test_ui_and_bundled_assets_are_served_without_starting_a_session(self):
        with TestClient(
            bot.app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 50000),
        ) as client:
            page = client.get("/ainex/")
            script = client.get("/ainex/app.js")
            stylesheet = client.get("/ainex/app.css")

        self.assertEqual(page.status_code, 200)
        self.assertIn('AINEX NEXUS', page.text)
        self.assertIn('href="/ainex/app.css"', page.text)
        self.assertEqual(script.status_code, 200)
        self.assertNotIn("NVIDIA_API_KEY", script.text)
        self.assertEqual(stylesheet.status_code, 200)

    def test_existing_health_endpoint_remains_registered(self):
        with TestClient(
            bot.app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 50000),
        ) as client:
            response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_untrusted_host_is_rejected(self):
        with TestClient(
            bot.app,
            base_url="http://rebind.attacker.example",
            client=("127.0.0.1", 50000),
        ) as client:
            response = client.get("/health")

        self.assertEqual(response.status_code, 400)

    def test_non_loopback_client_is_rejected(self):
        with TestClient(
            bot.app,
            base_url="http://127.0.0.1",
            client=("192.0.2.10", 50000),
        ) as client:
            response = client.get("/health")

        self.assertEqual(response.status_code, 403)

    def test_cross_origin_mutation_is_rejected(self):
        with TestClient(
            bot.app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 50000),
        ) as client:
            response = client.post(
                "/chat/text",
                headers={"Origin": "https://attacker.example"},
                json={"text": "hello"},
            )

        self.assertEqual(response.status_code, 403)
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_missing_provider_returns_an_effective_http_status(self):
        with patch.dict(os.environ, {"NVIDIA_API_KEY": ""}):
            with TestClient(
                bot.app,
                base_url="http://127.0.0.1",
                client=("127.0.0.1", 50000),
            ) as client:
                response = client.post("/chat/text", json={"text": "hello"})

        self.assertEqual(response.status_code, 503)
        self.assertIn("detail", response.json())

    def test_same_origin_chat_reaches_provider_configuration_check(self):
        with patch.dict(os.environ, {"NVIDIA_API_KEY": ""}):
            with TestClient(
                bot.app,
                base_url="http://127.0.0.1",
                client=("127.0.0.1", 50000),
            ) as client:
                response = client.post(
                    "/chat/text",
                    headers={"Origin": "http://127.0.0.1"},
                    json={"text": "hello"},
                )

        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
