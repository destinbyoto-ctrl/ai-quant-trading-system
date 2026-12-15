import { useEffect, useState } from "react";
import { api, BacktestResponse, Strategy } from "./api";

const METRIC_LABELS: Record<string, string> = {
  trades: "Trades",
  win_rate_pct: "Taux de réussite (%)",
  profit_factor: "Profit factor",
  expectancy: "Espérance / trade",
  net_profit: "Profit net",
  total_return_pct: "Rendement (%)",
  max_drawdown_pct: "Drawdown max (%)",
  sharpe: "Sharpe",
  sortino: "Sortino",
};

export default function App() {
  const [status, setStatus] = useState("connexion…");
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [strategy, setStrategy] = useState("ema_cross");
  const [market, setMarket] = useState("crypto");
  const [symbol, setSymbol] = useState("BTC");
  const [timeframe, setTimeframe] = useState("1h");
  const [result, setResult] = useState<BacktestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.health().then((h) => setStatus(h.status)).catch(() => setStatus("API injoignable"));
    api.strategies().then(setStrategies).catch(() => undefined);
  }, []);

  async function runBacktest() {
    setBusy(true);
    setError(null);
    try {
      const data = await api.backtest({
        market, symbol, timeframe, limit: 1500, strategy,
        params: {}, initial_capital: 10000,
        risk_per_trade_pct: 0.75, sl_atr_mult: 2, tp_atr_mult: 3,
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setResult(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="shell">
      <header>
        <h1>AI Quant Trading System</h1>
        <span className={`pill ${status === "ok" ? "ok" : "ko"}`}>API : {status}</span>
      </header>

      <section className="panel controls">
        <label>
          Marché
          <select value={market} onChange={(e) => setMarket(e.target.value)}>
            <option value="crypto">Crypto</option>
            <option value="forex">Forex</option>
            <option value="indices">Indices</option>
            <option value="synthetics">Synthétiques (Deriv)</option>
          </select>
        </label>
        <label>
          Symbole
          <input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} />
        </label>
        <label>
          Timeframe
          <select value={timeframe} onChange={(e) => setTimeframe(e.target.value)}>
            {["5m", "15m", "1h", "4h", "1d"].map((tf) => (
              <option key={tf} value={tf}>{tf}</option>
            ))}
          </select>
        </label>
        <label>
          Stratégie
          <select value={strategy} onChange={(e) => setStrategy(e.target.value)}>
            {strategies.map((s) => (
              <option key={s.key} value={s.key}>{s.name}</option>
            ))}
          </select>
        </label>
        <button onClick={runBacktest} disabled={busy}>
          {busy ? "Calcul…" : "Lancer le backtest"}
        </button>
      </section>

      {error && <p className="error">{error}</p>}

      {result && (
        <>
          <section className="panel">
            <h2>Résultats <small>source : {result.provider}</small></h2>
            <div className="grid">
              {Object.entries(METRIC_LABELS).map(([key, label]) => (
                <div className="metric" key={key}>
                  <span>{label}</span>
                  <strong>{String(result.metrics[key] ?? "—")}</strong>
                </div>
              ))}
            </div>
            {result.fallback_errors.length > 0 && (
              <p className="note">Replis utilisés : {result.fallback_errors.join(" | ")}</p>
            )}
          </section>

          <section className="panel">
            <h2>Derniers trades</h2>
            <table>
              <thead>
                <tr><th>Entrée</th><th>Sortie</th><th>Sens</th><th>P&amp;L</th><th>Motif</th></tr>
              </thead>
              <tbody>
                {result.trades_preview.map((t, i) => (
                  <tr key={i}>
                    <td>{String(t.entry_time).slice(0, 16)}</td>
                    <td>{String(t.exit_time).slice(0, 16)}</td>
                    <td>{String(t.side)}</td>
                    <td className={Number(t.pnl) >= 0 ? "up" : "down"}>{String(t.pnl)}</td>
                    <td>{String(t.exit_reason)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  );
}
