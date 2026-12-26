"""Streamlit integration test with an isolated local library."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Streamlit not installed")
class AppSmokeTest(unittest.TestCase):
    def test_search_and_rate(self):
        from streamlit.testing.v1 import AppTest
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CINE_LIBRARY":str(Path(tmp)/"test.db"), "CINE_DATA_DIR":str(Path(tmp)/"missing")}):
            app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run(timeout=30)
            app.radio[1].set_value("Offline test catalog").run(timeout=30)
            self.assertEqual(len(app.exception),0)
            app.text_input[0].set_value("Arrival").run(timeout=30)
            self.assertEqual(len(app.exception),0)
            next(b for b in app.button if b.label=="Save rating").click().run(timeout=30)
            app.radio[0].set_value("My library").run(timeout=30)
            self.assertEqual(len(app.exception),0)
            self.assertTrue(any("Arrival" in x.value for x in app.markdown))
