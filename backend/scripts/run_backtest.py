"""Backtest en ligne de commande avec rapport lisible."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.approval.engine import ApprovalEngine
from app.backtest.engine import BacktestConfig, run_backtest
from app.backtest.walkforward import walk_forward
from app.data.registry import DataRouter
from app.strategies.library import get_strategy


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--market", default="crypto")
    parser.add_argument("--symbol", default="BTC")
    parser.add_argument("--timeframe", default="1h")
    parser.add_argument("--limit", type=int, default=1500)
    parser.add_argument("--strategy", default="ema_cross")
    parser.add_argument("--walkforward", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    df, provider, errors = DataRouter().fetch(args.market, args.symbol, args.timeframe, args.limit)
    config = BacktestConfig(timeframe=args.timeframe)
    result = run_backtest(df, get_strategy(args.strategy), config)

    wf = None
    if args.walkforward:
        wf = walk_forward(df, args.strategy, folds=3, config=config)

    decision = ApprovalEngine().evaluate(result.metrics, wf)
    payload = {
        "provider": provider,
        "fallback_errors": errors,
        "metrics": result.metrics,
        "walkforward": wf,
        "approval": decision.as_dict(),
    }
    if args.json:
        print(json.dumps(payload, indent=2, default=str))
        return

    print(f"{provider} | {args.symbol} {args.timeframe} | {len(df)} bougies")
    for key, value in result.metrics.items():
        if key != "monte_carlo":
            print(f"  {key:22s} {value}")
    print("  monte_carlo:", result.metrics["monte_carlo"])
    print(f"\nSTATUT: {decision.status} (score {decision.score}/100)")


if __name__ == "__main__":
    main()
