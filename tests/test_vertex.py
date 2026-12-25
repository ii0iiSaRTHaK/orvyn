"""Offline tests for tuned Guide Mode and the existing multimodal route."""

import importlib.util
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

import llm
from tune_gemini_vertex import _validate_example_shape
from tuning.build_dataset import TRAIN, VALIDATION, build_dialogues, build_rows


ROOT = Path(__file__).resolve().parents[1]
INPUT = [{"role": "user", "content": "My speakers are quiet."}]
SCHEMA = {"type": "object"}
RESULT = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"reply":"Check output."}'}]}}]}
ENDPOINT = "projects/demo-project/locations/us-central1/endpoints/123456"


class VertexTests(unittest.TestCase):
    def test_default_provider_remains_compatible(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "example"}, clear=True):
            self.assertEqual(llm.configuration()["provider"], "gemini")
            self.assertTrue(llm.configuration()["enabled"])
            self.assertNotIn("backend", llm.configuration())

    def test_text_uses_vertex_when_selected(self):
        with patch.dict(os.environ, {"ORVYN_AI_PROVIDER": "vertex", "ORVYN_VERTEX_ENDPOINT": ENDPOINT}, clear=True), \
             patch.object(llm, "vertex_generate", return_value=RESULT) as vertex:
            self.assertEqual(llm.generate(INPUT, "instructions", SCHEMA), {"reply": "Check output."})
            vertex.assert_called_once_with(INPUT, "instructions", SCHEMA)

    def test_images_and_control_use_existing_provider(self):
        env = {"ORVYN_AI_PROVIDER": "vertex", "ORVYN_VERTEX_ENDPOINT": ENDPOINT, "GEMINI_API_KEY": "example"}
        image_input = [{"role": "user", "content": [{"text": "look"}, {"image_url": "data:image/jpeg;base64,AAAA"}]}]
        with patch.dict(os.environ, env, clear=True), patch.object(llm, "vertex_generate") as vertex, \
             patch.object(llm, "urlopen") as upstream:
            upstream.return_value.__enter__.return_value.read.return_value = json.dumps(RESULT).encode()
            self.assertEqual(llm.generate(image_input, "instructions", SCHEMA)["reply"], "Check output.")
            self.assertEqual(llm.generate(INPUT, "instructions", SCHEMA, use_vertex=False)["reply"], "Check output.")
            vertex.assert_not_called()
            self.assertEqual(upstream.call_count, 2)
            self.assertIn("generativelanguage.googleapis.com", upstream.call_args.args[0].full_url)

    def test_payload_preserves_schema_and_roles(self):
        payload = llm.vertex_payload(INPUT + [{"role": "assistant", "content": "Which device?"}], "instructions", SCHEMA)
        self.assertEqual(payload["contents"][1]["role"], "model")
        self.assertEqual(payload["generationConfig"]["responseJsonSchema"], SCHEMA)
        self.assertEqual(payload["generationConfig"]["thinkingConfig"]["thinkingBudget"], 0)

    def test_invalid_endpoint_fails_before_network(self):
        with patch.dict(os.environ, {"ORVYN_VERTEX_ENDPOINT": "invalid"}, clear=True):
            with self.assertRaises(llm.ChatError) as caught:
                llm.vertex_generate(INPUT, "instructions", SCHEMA)
            self.assertEqual(caught.exception.status, 503)

    @unittest.skipUnless(importlib.util.find_spec("google.auth") if importlib.util.find_spec("google") else False,
                         "google-auth is an optional runtime dependency")
    def test_vertex_endpoint_locations_and_errors(self):
        locations = {"us-central1": "us-central1-aiplatform.googleapis.com",
                     "global": "aiplatform.googleapis.com",
                     "us": "aiplatform.us.rep.googleapis.com",
                     "eu": "aiplatform.eu.rep.googleapis.com"}
        with patch("google.auth.default", return_value=(object(), "demo-project")), \
             patch("google.auth.transport.requests.AuthorizedSession") as session_type:
            session = session_type.return_value.__enter__.return_value
            response = MagicMock(status_code=200, ok=True)
            response.json.return_value = RESULT
            session.post.return_value = response
            for location, host in locations.items():
                endpoint = f"projects/demo-project/locations/{location}/endpoints/123"
                with self.subTest(location=location), patch.dict(os.environ, {"ORVYN_VERTEX_ENDPOINT": endpoint}, clear=True):
                    self.assertEqual(llm.vertex_generate(INPUT, "instructions", SCHEMA), RESULT)
                    self.assertEqual(session.post.call_args.args[0], f"https://{host}/v1/{endpoint}:generateContent")
            response.status_code = 429
            with patch.dict(os.environ, {"ORVYN_VERTEX_ENDPOINT": ENDPOINT}, clear=True):
                with self.assertRaises(llm.ChatError) as caught:
                    llm.vertex_generate(INPUT, "instructions", SCHEMA)
                self.assertEqual(caught.exception.status, 429)


class DatasetTests(unittest.TestCase):
    def test_dataset_matches_source_and_contract(self):
        train = build_rows(TRAIN) + build_dialogues()
        val = build_rows(VALIDATION)
        self.assertEqual(len(train), 100)
        self.assertEqual(len(val), 13)
        prompts = []
        for name, rows in (("train", train), ("val", val)):
            disk = [json.loads(line) for line in (ROOT / "tuning" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(disk, rows)
            for index, row in enumerate(rows, start=1):
                _validate_example_shape(row, ROOT / "tuning" / f"{name}.jsonl", index)
                contents = row["contents"]
                prompts.append(contents[0]["parts"][0]["text"].casefold())
                answer = json.loads(contents[-1]["parts"][0]["text"])
                self.assertEqual(set(answer), {"reply", "playbook", "control_task"})
                self.assertTrue(answer["reply"])
                self.assertIn(answer["playbook"], [None, *llm.PLAYBOOK_IDS])
        self.assertEqual(len(prompts), len(set(prompts)))

    def test_hosted_copies_match_source(self):
        for name in ("llm.py", "control_planner.py", "api/chat.py", "api/control.py", "api/speech.py"):
            self.assertEqual((ROOT / name).read_text(encoding="utf-8"),
                             (ROOT / "hosted" / name).read_text(encoding="utf-8"))

    def test_vercel_entrypoints_are_direct_http_handlers(self):
        for name in ("chat", "control", "speech"):
            spec = importlib.util.spec_from_file_location(f"vercel_{name}", ROOT / "api" / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertEqual(module.handler.__bases__, (BaseHTTPRequestHandler,))
            for method in ("do_GET", "do_POST", "reply", "process"):
                self.assertTrue(callable(getattr(module.handler, method)))


if __name__ == "__main__":
    unittest.main()
