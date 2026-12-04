import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

mission_root = Path(__file__).resolve().parents[2]
mission_005 = mission_root / "mission-005-pipecat-voice"
sys.path.insert(0, str(mission_005))

import bot


class AinexFrontendRoutesTest(unittest.TestCase):
    def test_ui_and_bundled_assets_are_served_without_starting_a_session(self):
        with TestClient(bot.app) as client:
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
        with TestClient(bot.app) as client:
            response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
