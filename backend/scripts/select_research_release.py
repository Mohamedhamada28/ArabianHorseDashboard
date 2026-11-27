"""Select local research data on the next API start; authentication stays on its original DB."""
import argparse
import os
from pathlib import Path

from dotenv import set_key
from app.config import get_settings
from app.research.dataset import _load


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release",choices=("P5","P10"))
    args=parser.parse_args()
    if get_settings().environment != "development":
        raise SystemExit("Local development only")
    source=Path(__file__).resolve().parents[1]/".env"
    if Path.cwd()!=source.parent or not source.is_file() or "RESEARCH_RELEASE" in os.environ:
        raise SystemExit("Run in backend with local .env and without a release override")
    candidate=_load(args.release)
    if len(candidate.horses)!=1639:
        raise SystemExit("Release preflight failed")
    set_key(source,"RESEARCH_RELEASE",args.release,quote_mode="never")
    print(args.release,"selected for next local API start")


if __name__=="__main__":
    main()
