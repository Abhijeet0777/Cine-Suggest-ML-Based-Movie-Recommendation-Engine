"""Run a real Streamlit AppTest smoke check when Streamlit is installed."""
import importlib.util
from pathlib import Path
import unittest

@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Streamlit not installed")
class AppSmokeTest(unittest.TestCase):
    def test_default_demo_renders(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertGreater(len(app.title), 0)
        app.multiselect[0].set_value(["1"]).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any(item.value == "Recommended for you" for item in app.subheader))
