"""Analyse quotidienne : backtest robuste, puis signal du jour avec plan complet.

Méthode reprise du pack trader-skill (MIT) : cassure confirmée en clôture,
stop structurel/ATR, cible 2R, garde-fou de risque, sizing par budget.
Aucun signal n'est publié si la stratégie n'a pas passé le contrôle de robustesse.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.backtest.engine import BacktestConfig, run_backtest
from app.data.registry import DataRouter
from app.features import engine as f
from app.strategies.library import get_strategy

UNIVERSE = [
    ("crypto", "BTC"), ("crypto", "ETH"), ("crypto", "SOL"),
    ("forex", "EURUSD"), ("indices", "NAS100"),
]
STYLES = [
    ("scalping", "15m", 1000),
    ("day trading", "1h", 2000),
    ("swing", "1d", 1500),
]
GATES = {"min_trades": 20, "min_pf": 1.15, "min_expectancy": 0.0, "max_dd": 25.0}


def robustness(df: pd.DataFrame, timeframe: str) -> tuple[dict, bool, list[str]]:
    cfg = BacktestConfig(timeframe=timeframe)
    strategy = get_strategy("trend_breakout")
    full = run_backtest(df, strategy, cfg)
    split = int(len(df) * 0.7)
    oos = run_backtest(df.iloc[split:], strategy, cfg) if len(df) - split > 80 else None
    m = full.metrics
    reasons: list[str] = []
    if m["trades"] < GATES["min_trades"]:
        reasons.append(f"{m['trades']} trades < {GATES['min_trades']}")
    pf = m["profit_factor"]
    pf_val = 999.0 if pf == float("inf") else (pf or 0.0)
    if pf_val < GATES["min_pf"]:
        reasons.append(f"PF {pf_val:.2f} < {GATES['min_pf']}")
    if (m["expectancy"] or 0) <= GATES["min_expectancy"]:
        reasons.append(f"espérance {m['expectancy']} <= 0")
    if abs(m["max_drawdown_pct"] or 0) > GATES["max_dd"]:
        reasons.append(f"DD {m['max_drawdown_pct']}% > {GATES['max_dd']}%")
    if oos is not None:
        opf = oos.metrics["profit_factor"]
        opf_val = 999.0 if opf == float("inf") else (opf or 0.0)
        if opf_val < 1.0:
            reasons.append(f"hors échantillon PF {opf_val:.2f} < 1.00")
    summary = {
        "trades": m["trades"], "win_rate": m["win_rate_pct"], "pf": pf_val,
        "expectancy": m["expectancy"], "sharpe": m["sharpe"],
        "dd": m["max_drawdown_pct"], "return_pct": m["total_return_pct"],
        "oos_pf": round(opf_val, 2) if oos is not None else None,
        "oos_return": oos.metrics["total_return_pct"] if oos is not None else None,
    }
    return summary, len(reasons) == 0, reasons


def plan(df: pd.DataFrame, symbol: str, style: str, timeframe: str, equity: float, risk_pct: float) -> dict | None:
    strategy = get_strategy("trend_breakout")
    signals = strategy.generate_signals(df)
    last = int(signals.iloc[-1])
    if last == 0:
        return None
    atr = float(f.atr(df, 14).iloc[-1])
    price = float(df["close"].iloc[-1])
    if not np.isfinite(atr) or atr <= 0:
        return None
    stop_dist = 1.5 * atr
    entry = price
    if last == 1:
        stop, target, side = entry - stop_dist, entry + 2 * stop_dist, "ACHAT"
    else:
        stop, target, side = entry + stop_dist, entry - 2 * stop_dist, "VENTE"
    risk_amount = equity * risk_pct / 100.0
    qty = risk_amount / stop_dist
    lots = qty / 100_000 if symbol.isalpha() and len(symbol) == 6 else None
    return {
        "marche": symbol, "style": style, "timeframe": timeframe, "sens": side,
        "entree": round(entry, 5), "stop": round(stop, 5), "cible": round(target, 5),
        "rr": 2.0, "atr": round(atr, 6), "quantite": round(qty, 6),
        "lots": round(lots, 4) if lots else None,
        "risque_usdt": round(risk_amount, 2),
        "barre": str(df.index[-1]),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--equity", type=float, default=500.0)
    ap.add_argument("--risk", type=float, default=1.0)
    ap.add_argument("--json-out", default="reports/daily_signals.json")
    args = ap.parse_args()

    router = DataRouter()
    rows, trades, rejected = [], [], []
    for market, symbol in UNIVERSE:
        for style, tf, limit in STYLES:
            try:
                df, provider, _ = router.fetch(market, symbol, tf, limit)
            except Exception as exc:  # noqa: BLE001
                rejected.append(f"{symbol} {tf}: données indisponibles ({str(exc)[:60]})")
                continue
            if len(df) < 200:
                rejected.append(f"{symbol} {tf}: historique trop court ({len(df)})")
                continue
            summary, ok, reasons = robustness(df, tf)
            row = {"symbole": symbol, "style": style, "tf": tf, "provider": provider, "backtest": summary}
            p = plan(df, symbol, style, tf, args.equity, args.risk) if ok else None
            if p:
                trades.append(p)
                row["signal"] = p
            else:
                row["signal"] = None
                if ok:
                    reasons = ["aucun signal sur la dernière bougie close"]
                row["raisons"] = reasons
                rejected.append(f"{symbol} {tf}: " + "; ".join(reasons))
            rows.append(row)

    out = {
        "genere_le": datetime.now(timezone.utc).isoformat(),
        "equity_usdt": args.equity, "risque_pct": args.risk,
        "gates": GATES, "signaux": trades, "details": rows,
    }
    path = Path(args.json_out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))

    print(f"ANALYSE {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC | capital {args.equity:.0f} USDT | risque {args.risk}%/trade")
    print(f"signaux valides : {len(trades)}\n")
    for t in trades:
        lot = f" | {t['lots']} lot" if t["lots"] else ""
        print(f"[{t['style']} {t['tf']}] {t['marche']} {t['sens']} entrée {t['entree']} stop {t['stop']} cible {t['cible']} "
              f"| qté {t['quantite']}{lot} | risque {t['risque_usdt']} USDT")
    print("\n--- contrôle de robustesse par couple symbole/timeframe ---")
    for r in rows:
        b = r["backtest"]
        flag = "SIGNAL" if r["signal"] else ("OK sans signal" if "aucun signal" in " ".join(r.get("raisons", [])) else "REJETÉ")
        print(f"{r['symbole']:7s} {r['tf']:4s} {flag:14s} trades={b['trades']:4d} PF={b['pf']:5.2f} "
              f"esp={b['expectancy']:8.2f} DD={b['dd']:7.2f}% OOS_PF={b['oos_pf']}")
    print(f"\nrapport JSON: {path}")


if __name__ == "__main__":
    main()
