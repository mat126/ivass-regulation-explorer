"""Rewrites web/assets/data/novita.js from the web data already there (no download, no pipeline run).

    python scripts/write_news.py

Every update writes the file by itself: this is only needed after changing ivass_reg/news.py.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from ivass_reg.news import write_news  # noqa: E402

if __name__ == "__main__":
    print("Written:", write_news(REPO / "web" / "assets" / "data" / "catalog_data.js"))
