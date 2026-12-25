"""Exercise the Vercel Flask adapter without contacting an AI provider."""

import importlib.util
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("flask"), "Flask is an optional hosting dependency")
class VercelAppTests(unittest.TestCase):
    def test_routes_and_static_page(self):
        import app as web

        with web.app.test_client() as client:
            response = client.get("/api/chat")
            self.assertEqual(response.status_code, 200)
            self.assertIn("enabled", response.get_json())
            self.assertEqual(client.get("/api/control").status_code, 200)
            self.assertEqual(client.get("/api/speech").status_code, 200)
            self.assertEqual(client.get("/").status_code, 200)

    def test_post_uses_existing_handler(self):
        import app as web

        with patch.object(web.ChatBridge, "process", staticmethod(lambda body: {"reply": body["message"]})):
            with web.app.test_client() as client:
                response = client.post("/api/chat", json={"message": "Hello"},
                                       headers={"Origin": "https://example.test"},
                                       base_url="https://example.test")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), {"reply": "Hello"})


if __name__ == "__main__":
    unittest.main()
