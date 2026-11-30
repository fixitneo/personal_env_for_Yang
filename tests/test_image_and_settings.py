import tempfile
import unittest
from pathlib import Path

from personal_env.image_router import provider_order
from personal_env.image_workflows import build_workflow
from personal_env.llm import vision_payload
from personal_env.settings_store import load_bundle, profile_defaults, save_bundle


class ImagePayloadTests(unittest.TestCase):
    def test_vision_payload_contains_image_bytes(self):
        payload = vision_payload("qwen2.5vl:7b", "읽어 주세요", "QUJD")
        self.assertEqual(payload["messages"][0]["images"], ["QUJD"])
        self.assertNotIn("data:", payload["messages"][0]["images"][0])

    def test_provider_order_filters_unknown(self):
        order = provider_order({"describe_order": ["ollama", "nope", "gemini", "ollama"]}, "describe_order", ("ollama", "gemini", "openrouter"))
        self.assertEqual(order, ["ollama", "gemini"])

    def test_checkpoint_and_flux_graphs(self):
        checkpoint = build_workflow({"workflow": "checkpoint", "checkpoint": "demo.safetensors", "width": 512, "height": 512}, "a cat", 7)
        self.assertEqual(checkpoint["4"]["inputs"]["ckpt_name"], "demo.safetensors")
        self.assertEqual(checkpoint["6"]["inputs"]["text"], "a cat")
        flux = build_workflow({"workflow": "flux", "flux_unet": "flux1-schnell.safetensors", "steps": 4, "cfg": 1}, "a cat", 3)
        self.assertEqual(flux["10"]["class_type"], "UNETLoader")
        self.assertEqual(flux["3"]["inputs"]["steps"], 4)
        with self.assertRaises(ValueError):
            build_workflow({"workflow": "checkpoint", "checkpoint": ""}, "a cat", 1)


class DashboardTests(unittest.TestCase):
    def test_page_and_apply_roundtrip(self):
        try:
            from fastapi.testclient import TestClient
            import personal_env.dashboard as dashboard
        except ImportError:
            self.skipTest("fastapi is not installed")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / "config"
            config.mkdir()
            (config / "env.example").write_text("OLLAMA_HOST=http://127.0.0.1:11434\n", encoding="utf-8")
            (config / "image.example.json").write_text('{"describe_order":["ollama"],"width":1024,"height":1024}\n', encoding="utf-8")
            dashboard.ROOT = root
            client = TestClient(dashboard.app)
            page = client.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertIn("저장하고 적용", page.text)
            loaded = client.get("/api/settings")
            self.assertEqual(loaded.status_code, 200)
            body = loaded.json()
            body["files"]["image"]["width"] = 768
            saved = client.post("/api/settings?apply=1", json=body)
            self.assertEqual(saved.status_code, 200)
            self.assertEqual((root / "data" / "applied.json").exists(), True)
            self.assertIn('"width": 768', (root / "config" / "image.json").read_text(encoding="utf-8"))


class SettingsStoreTests(unittest.TestCase):
    def test_save_keeps_secret_when_blank(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / "config"
            config.mkdir()
            (config / "env.example").write_text("DISCORD_TOKEN=\nOLLAMA_HOST=http://127.0.0.1:11434\n", encoding="utf-8")
            (config / "hardware-profiles.json").write_text(
                '{"profiles":{"compact":{"label":"소형","models":{"vision":"qwen2.5vl:3b"},"pull":[],"features":{"image_generate":false},"whisper":{"model":"small"}}}}',
                encoding="utf-8",
            )
            (root / ".env").write_text("DISCORD_TOKEN=secret-value\nOLLAMA_HOST=http://127.0.0.1:11434\n", encoding="utf-8")
            bundle = load_bundle(root)
            self.assertTrue(bundle["env"]["DISCORD_TOKEN"]["set"])
            self.assertEqual(bundle["env"]["DISCORD_TOKEN"]["value"], "")
            bundle["files"]["image"] = {"describe_order": ["ollama"], "ollama_vision_model": "qwen2.5vl:7b"}
            bundle["env"]["DISCORD_TOKEN"] = {"secret": True, "value": ""}
            bundle["env"]["OLLAMA_HOST"] = {"secret": False, "value": "http://127.0.0.1:11434"}
            save_bundle(root, bundle, apply=True)
            text = (root / ".env").read_text(encoding="utf-8")
            self.assertIn("DISCORD_TOKEN=secret-value", text)
            self.assertTrue((root / "config" / "image.json").exists())
            self.assertTrue((root / "data" / "applied.json").exists())
            loaded = profile_defaults(root, "compact")
            self.assertEqual(loaded["files"]["active"]["models"]["vision"], "qwen2.5vl:3b")
            self.assertEqual(loaded["files"]["image"]["generate_order"], [])


if __name__ == "__main__":
    unittest.main()
