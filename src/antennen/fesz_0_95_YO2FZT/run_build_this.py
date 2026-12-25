"""Build this antenna and the comparison page. Start it directly (VSCode: ▶)."""

from pathlib import Path

from antennenvergleich.run_build_one import build_one

if __name__ == "__main__":
    build_one(Path(__file__).parent)
