"""Root entry point for Streamlit Community Cloud.

The full Help Desk Streamlit interface lives in direct_agent/app.py.
This wrapper lets Streamlit Cloud use the simple root path: app.py.
"""
from pathlib import Path
import runpy
import sys

PROJECT_DIR = Path(__file__).resolve().parent
AGENT_DIR = PROJECT_DIR / "direct_agent"

sys.path.insert(0, str(AGENT_DIR))
runpy.run_path(str(AGENT_DIR / "app.py"), run_name="__main__")
