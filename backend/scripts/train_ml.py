"""Entraînement ML avec splits temporels et rapport versionné."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data.registry import DataRouter
from app.ml.train import train_models


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--market", default="forex")
    parser.add_argument("--symbol", default="EURUSD")
    parser.add_argument("--timeframe", default="1d")
    parser.add_argument("--limit", type=int, default=3000)
    parser.add_argument("--horizon", type=int, default=3)
    args = parser.parse_args()

    df, provider, _ = DataRouter().fetch(args.market, args.symbol, args.timeframe, args.limit)
    report = train_models(df, horizon=args.horizon)
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
