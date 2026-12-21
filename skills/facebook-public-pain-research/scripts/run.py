"""Launch an adaptive campaign with Facebook as the default source."""
from pathlib import Path
import sys

engine=Path(__file__).resolve().parents[2]/"public-source-opportunity-scan"/"scripts"
if not (engine/"adaptive_scan.py").is_file():
    raise SystemExit("Install both sibling skills from the collection to run the shared adaptive engine.")
sys.path.insert(0,str(engine))
from adaptive_scan import main

if __name__=="__main__":
    raise SystemExit(main(default_source="facebook"))
