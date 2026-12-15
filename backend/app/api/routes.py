"""API interne documentée (FastAPI)."""
from __future__ import annotations

import json

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..approval.engine import ApprovalCriteria, ApprovalEngine
from ..backtest.engine import BacktestConfig, run_backtest
from ..backtest.walkforward import walk_forward
from ..data.registry import DataRouter
from ..data.storage import quality_report, save as save_cache
from ..db.models import BacktestRun
from ..db.session import get_session
from ..ml.train import train_models
from ..risk.engine import RiskLimits, RiskManager
from ..strategies.library import catalog as strategy_catalog
from ..strategies.library import get_strategy

router = APIRouter()
data_router = DataRouter()


class OHLCVRequest(BaseModel):
    market: str = Field(examples=["crypto", "forex", "indices", "synthetics"])
    symbol: str = Field(examples=["BTC", "EURUSD", "VOL75"])
    timeframe: str = "1h"
    limit: int = 500


class BacktestRequest(BaseModel):
    market: str
    symbol: str
    timeframe: str = "1h"
    limit: int = 1500
    strategy: str = "ema_cross"
    params: dict = {}
    initial_capital: float = 10_000.0
    risk_per_trade_pct: float = 0.75
    sl_atr_mult: float = 2.0
    tp_atr_mult: float = 3.0
    trailing_atr_mult: float = 0.0
    allow_short: bool = True
    spread_bps: float = 1.0
    commission_bps: float = 5.0
    slippage_bps: float = 2.0


class WalkForwardRequest(BacktestRequest):
    folds: int = 4
    train_ratio: float = 0.7
    objective: str = "profit_factor"


class ApprovalRequest(BaseModel):
    backtest_metrics: dict
    walkforward: dict | None = None
    min_profit_factor: float = 1.30
    min_sharpe: float = 1.0
    max_drawdown_pct: float = 15.0
    min_trades: int = 300


class MLTrainRequest(BaseModel):
    market: str = "crypto"
    symbol: str = "BTC"
    timeframe: str = "1h"
    limit: int = 3000
    horizon: int = 3
    threshold: float = 0.0


def _load(request: OHLCVRequest) -> tuple[pd.DataFrame, str, list[str]]:
    try:
        df, provider, errors = data_router.fetch(request.market, request.symbol, request.timeframe, request.limit)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    save_cache(df, provider, request.symbol, request.timeframe)
    return df, provider, errors


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/providers")
def providers() -> dict:
    return data_router.catalog()


@router.get("/strategies")
def strategies() -> list[dict]:
    return strategy_catalog()


@router.post("/data/ohlcv")
def ohlcv(request: OHLCVRequest) -> dict:
    df, provider, errors = _load(request)
    return {
        "provider": provider,
        "fallback_errors": errors,
        "quality": quality_report(df, request.timeframe),
        "last_bars": df.tail(5).reset_index().astype(str).to_dict(orient="records"),
    }


@router.post("/backtest")
def backtest(request: BacktestRequest, session: Session = Depends(get_session)) -> dict:
    df, provider, errors = _load(OHLCVRequest(**request.model_dump()))
    config = BacktestConfig(
        initial_capital=request.initial_capital,
        risk_per_trade_pct=request.risk_per_trade_pct,
        sl_atr_mult=request.sl_atr_mult,
        tp_atr_mult=request.tp_atr_mult,
        trailing_atr_mult=request.trailing_atr_mult,
        allow_short=request.allow_short,
        spread_bps=request.spread_bps,
        commission_bps=request.commission_bps,
        slippage_bps=request.slippage_bps,
        timeframe=request.timeframe,
    )
    try:
        result = run_backtest(df, get_strategy(request.strategy, **request.params), config)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    run = BacktestRun(
        strategy=request.strategy, market=request.market, symbol=request.symbol,
        timeframe=request.timeframe, provider=provider,
        params_json=json.dumps(request.params),
        metrics_json=json.dumps(result.metrics, default=str),
    )
    session.add(run)
    session.commit()

    return {
        "provider": provider,
        "fallback_errors": errors,
        "metrics": result.metrics,
        "diagnostics": result.diagnostics,
        "trades_preview": result.trades[:10],
        "equity_tail": [round(v, 2) for v in result.equity.tail(10).tolist()],
    }


@router.post("/walkforward")
def walkforward(request: WalkForwardRequest) -> dict:
    df, provider, errors = _load(OHLCVRequest(**request.model_dump()))
    config = BacktestConfig(
        initial_capital=request.initial_capital,
        risk_per_trade_pct=request.risk_per_trade_pct,
        sl_atr_mult=request.sl_atr_mult,
        tp_atr_mult=request.tp_atr_mult,
        timeframe=request.timeframe,
    )
    try:
        report = walk_forward(df, request.strategy, folds=request.folds,
                              train_ratio=request.train_ratio, config=config,
                              objective=request.objective)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"provider": provider, "fallback_errors": errors, "walkforward": report}


@router.post("/approval/evaluate")
def approval(request: ApprovalRequest) -> dict:
    engine = ApprovalEngine(ApprovalCriteria(
        min_profit_factor=request.min_profit_factor,
        min_sharpe=request.min_sharpe,
        max_drawdown_pct=request.max_drawdown_pct,
        min_trades=request.min_trades,
    ))
    return engine.evaluate(request.backtest_metrics, request.walkforward).as_dict()


@router.post("/ml/train")
def ml_train(request: MLTrainRequest) -> dict:
    df, provider, errors = _load(OHLCVRequest(
        market=request.market, symbol=request.symbol,
        timeframe=request.timeframe, limit=request.limit,
    ))
    try:
        report = train_models(df, horizon=request.horizon, threshold=request.threshold)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"provider": provider, "fallback_errors": errors, "report": report}


@router.get("/risk/limits")
def risk_limits() -> dict:
    return RiskLimits().__dict__


@router.post("/risk/check")
def risk_check(state: dict, intent: dict | None = None) -> dict:
    from ..risk.engine import OrderIntent, RiskState
    risk_state = RiskState(**state)
    order = OrderIntent(**intent) if intent else None
    return RiskManager().evaluate(risk_state, order)
