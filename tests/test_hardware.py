import unittest

from personal_env.hardware import Hardware, fits, select_profile


CATALOG = {
    "selection_order": ["workstation", "balanced", "compact", "light"],
    "profiles": {
        "workstation": {"requires": {"nvidia": True, "vram_gb": 16, "ram_gb": 48, "disk_free_gb": 40}},
        "balanced": {"requires": {"nvidia": False, "vram_gb": 0, "ram_gb": 32, "disk_free_gb": 22}},
        "compact": {"requires": {"nvidia": False, "vram_gb": 0, "ram_gb": 16, "disk_free_gb": 14}},
        "light": {"requires": {"nvidia": False, "vram_gb": 0, "ram_gb": 8, "disk_free_gb": 5}},
    },
}


class HardwareTests(unittest.TestCase):
    def test_reference_workstation(self):
        hw = Hardware(64, 16, 58, True, "RTX 4080 SUPER", "Ryzen 9 7950X3D")
        name, _reason = select_profile(CATALOG, hw, "auto")
        self.assertEqual(name, "workstation")

    def test_low_disk_downgrades(self):
        hw = Hardware(64, 16, 10, True, "RTX 4080 SUPER", "cpu")
        name, reason = select_profile(CATALOG, hw, "workstation")
        self.assertEqual(name, "light")
        self.assertIn("낮췄습니다", reason)

    def test_no_gpu_balanced(self):
        hw = Hardware(32, 0, 40, False, "", "cpu")
        self.assertFalse(fits(CATALOG["profiles"]["workstation"], hw))
        name, _reason = select_profile(CATALOG, hw, "auto")
        self.assertEqual(name, "balanced")


if __name__ == "__main__":
    unittest.main()
