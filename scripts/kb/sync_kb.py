"""Workspace wrapper for python -m app.kb_cli, including the combined --source all."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / "backend"))
from app.kb_cli import main
if __name__ == "__main__":
    main()
