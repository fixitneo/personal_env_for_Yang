import unittest

from whisper.settings import resolve_whisper


class WhisperSettingsTests(unittest.TestCase):
    def test_reference_large_v3(self):
        resolved = resolve_whisper(
            {
                "model": "large-v3",
                "device": "cuda",
                "compute_type": "float16",
                "language": "en",
                "beam_size": 5,
                "vad_filter": True,
            },
            nvidia=True,
        )
        self.assertEqual(resolved["model"], "large-v3")
        self.assertEqual(resolved["device"], "cuda")
        self.assertEqual(resolved["compute_type"], "float16")
        self.assertEqual(resolved["language"], "en")

    def test_auto_without_gpu_uses_cpu(self):
        resolved = resolve_whisper({"model": "medium", "device": "auto", "compute_type": "float16", "language": "en"}, nvidia=False)
        self.assertEqual(resolved["device"], "cpu")
        self.assertEqual(resolved["compute_type"], "int8")

    def test_auto_language_is_empty(self):
        resolved = resolve_whisper({"model": "base", "device": "cpu", "language": "auto"}, nvidia=False)
        self.assertEqual(resolved["language"], "")


if __name__ == "__main__":
    unittest.main()
