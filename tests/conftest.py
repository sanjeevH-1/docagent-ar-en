import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.pop("GEMINI_API_KEY", None)  # tests never call the real API
os.environ.pop("GOOGLE_API_KEY", None)


@pytest.fixture(scope="session")
def store():
    from docagent.store import DocumentStore

    s = DocumentStore()
    s.add_samples()
    return s
