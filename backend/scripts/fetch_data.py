"""Télécharge et met en cache un historique réel, avec rapport qualité."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data.registry import DataRouter
from app.data.storage import quality_report, save


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--market", required=True, choices=["crypto", "forex", "indices", "synthetics"])
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--timeframe", default="1h")
    parser.add_argument("--limit", type=int, default=2000)
    args = parser.parse_args()

    df, provider, errors = DataRouter().fetch(args.market, args.symbol, args.timeframe, args.limit)
    path = save(df, provider, args.symbol, args.timeframe)
    print(f"fournisseur={provider} fichier={path}")
    if errors:
        print("replis utilisés:")
        for err in errors:
            print("  -", err)
    print("qualité:", quality_report(df, args.timeframe))


if __name__ == "__main__":
    main()
