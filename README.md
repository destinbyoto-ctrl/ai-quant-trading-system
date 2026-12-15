# AI Quant Trading System

Plateforme de recherche quantitative et de trading algorithmique multi-marchés :
données réelles, backtesting conservateur, validation statistique, gestion du
risque indépendante et moteur d'approbation des stratégies.

> Principe fondateur : le système est construit pour **rejeter** les stratégies
> fragiles. Sur les données réelles testées, la majorité des stratégies classiques
> sont rejetées, et c'est le comportement attendu.

---

## 1. État réel du projet

| Bloc | État | Détail |
|---|---|---|
| Connecteurs de données | **Fonctionnel** | Binance, Kraken, Coinbase, Yahoo, Stooq, Twelve Data, Deriv (WS) |
| Feature engineering | **Fonctionnel** | 12 features causales, testées anti-look-ahead |
| Bibliothèque de stratégies | **Fonctionnel** | 8 stratégies à règles explicites |
| Moteur de backtest | **Fonctionnel** | Coûts, SL/TP, trailing, sizing par risque |
| Métriques | **Fonctionnel** | PF, Sharpe, Sortino, DD, expectancy, Monte Carlo |
| Walk-forward | **Fonctionnel** | Optimisation train / évaluation test par folds |
| Strategy Approval Engine | **Fonctionnel** | APPROVED / UNDER REVIEW / REJECTED |
| Risk Management Engine | **Fonctionnel** | Limites journalières, hebdo, DD, exposition, corrélation |
| Machine Learning | **Fonctionnel** | Random Forest, Gradient Boosting, Logistic Regression |
| Deep Learning (LSTM, GRU, CNN, Transformer) | **Non implémenté** | Emplacement réservé, aucune promesse tenue à ce jour |
| Reinforcement Learning (PPO, A2C, SAC) | **Non implémenté** | Emplacement réservé |
| Exécution d'ordres réels | **Non implémenté** | Aucun ordre n'est envoyé à un broker par ce code aujourd'hui |
| Frontend | **Squelette fonctionnel** | Dashboard React/TS branché sur l'API (backtest + métriques) |
| Tests | **24 tests** | `pytest` vert |

---

## 2. Démarrage rapide

### Local

```bash
pip install -r requirements.txt
cd backend
uvicorn app.main:app --reload
# docs interactives : http://localhost:8000/docs
```

### Docker

```bash
cp .env.example .env      # remplir SECRETS_ENCRYPTION_KEY
docker compose up --build
```

### Frontend

```bash
cd frontend
npm install
npm run dev               # http://localhost:5173
```

### Ligne de commande

```bash
cd backend
python scripts/fetch_data.py --market forex --symbol EURUSD --timeframe 1d --limit 2600
python scripts/run_backtest.py --market crypto --symbol BTC --timeframe 1h --strategy ema_cross --walkforward
python scripts/train_ml.py --market forex --symbol EURUSD --timeframe 1d
```

---

## 3. Fournisseurs de données

| Fournisseur | Marchés | Clé | État constaté |
|---|---|---|---|
| Binance | crypto | non (public) | HTTP 451 depuis les IP européennes/US ; fonctionne depuis une IP autorisée |
| Kraken | crypto | non | OK (testé, 721 bougies 1h) |
| Coinbase | crypto | non | OK (300 bougies max par requête) |
| Yahoo Finance | forex, indices, crypto | non | OK (EURUSD 2601 bougies 1d, NAS100 2000 bougies 1d) |
| Stooq | forex, indices | non | Bloqué par page HTML depuis ce serveur ; conservé en dernier recours |
| Twelve Data | forex, indices, crypto | oui | Nécessite `TWELVEDATA_API_KEY` |
| Deriv | synthétiques | non | WebSocket bloqué depuis les IP de datacenter ; à exécuter depuis une IP autorisée |

Le routeur essaie les fournisseurs dans l'ordre et **journalise chaque repli**
(`fallback_errors`). Aucune donnée n'est inventée : un échec est un échec.

---

## 4. Stratégies (règles explicites)

| Clé | Règle |
|---|---|
| `ema_cross` | Long si EMA9 > EMA21 et prix > EMA9, short sinon |
| `rsi_reversal` | Achat sous 30, vente au-dessus de 70, sortie à 50 |
| `macd_momentum` | Long si histogramme MACD > 0, short sinon |
| `bollinger_reversion` | Achat sous la bande basse, vente au-dessus de la haute, sortie à la moyenne |
| `donchian_breakout` | Cassure du plus haut/bas de N bougies, sortie sur canal court |
| `atr_breakout` | Cassure de la veille ± k×ATR, sortie sur EMA9 |
| `mean_reversion_z` | Achat z ≤ -2, vente z ≥ +2, sortie |z| ≤ 0.3 |
| `vwap_reversion` | Achat sous VWAP - seuil, vente au-dessus, sortie au VWAP |

Les concepts SMC (order blocks, FVG, liquidity sweep) **ne sont pas implémentés**
volontairement : sans définition calculable et testable, ils produiraient des
signaux non reproductibles. C'est documenté, pas simulé.

---

## 5. Méthodologie de backtest

Hypothèses conservatrices, écrites dans le code :

1. Le signal calculé sur la bougie `t` est exécuté à l'**ouverture de t+1**.
2. Si le stop et le take profit sont touchés dans la même bougie, le **stop est
   supposé touché en premier**.
3. Chaque exécution paie **spread + commission + slippage** (8 bps par défaut).
4. Taille de position = `(equity × risque%) / distance au stop`, plafonnée par
   l'exposition maximale.
5. Monte Carlo : 500 rééchantillonnages de l'ordre des trades.

Tests anti-biais présents dans la suite : `test_features_have_no_lookahead`,
`test_strategies_are_causal`, `test_costs_reduce_profit`.

---

## 6. Seuils d'approbation (par défaut)

| Critère | Seuil |
|---|---|
| Profit factor | ≥ 1,30 |
| Sharpe | ≥ 1,0 |
| Drawdown max | ≤ 15 % |
| Espérance | > 0 |
| Nombre de trades | ≥ 300 |
| Folds OOS positifs | ≥ 3 |
| Drawdown Monte Carlo médian | ≤ 25 % |

Statuts : `APPROVED`, `UNDER REVIEW` (un critère critique manquant), `REJECTED`.
Une stratégie approuvée doit encore passer par du paper trading avant le réel.

---

## 7. Résultats observés sur données réelles

EURUSD quotidien, 2016-2026 (2600 bougies), coûts 8 bps :

| Stratégie | Trades | PF | Sharpe | DD max | Rendement |
|---|---|---|---|---|---|
| ema_cross | 342 | 0,54 | -1,07 | -35,7 % | -33,2 % |
| donchian_breakout | 109 | 0,68 | -0,47 | -18,7 % | -13,4 % |
| bollinger_reversion | 162 | 0,64 | -0,72 | -18,4 % | -18,3 % |
| rsi_reversal | 65 | 0,72 | -0,31 | -7,4 % | -6,5 % |

Toutes **rejetées** par l'Approval Engine. C'est le résultat honnête : ces règles
brutes ne survivent pas aux coûts sur cette période. La valeur du système est de
le montrer avant tout capital engagé.

Machine Learning (EURUSD 1d, horizon 3 bougies) :

| Modèle | AUC validation | AUC test |
|---|---|---|
| Gradient Boosting | 0,556 | 0,491 |
| Random Forest | 0,520 | 0,489 |
| Logistic Regression | 0,507 | 0,552 |

AUC proche de 0,5 : **aucun edge exploitable démontré** à ce stade. Aucun modèle
n'est promu automatiquement.

---

## 8. Sécurité

- Aucune clé dans le code source ; tout passe par l'environnement.
- Secrets chiffrés côté serveur (Fernet), clé fournie par `SECRETS_ENCRYPTION_KEY`.
- CORS limité à l'origine de développement.
- Aucun endpoint d'exécution d'ordres n'est exposé à ce jour.

---

## 9. Structure

```
backend/app/
  data/        connecteurs + routeur + cache + contrôle qualité
  features/    indicateurs causaux
  strategies/  bibliothèque à règles explicites
  backtest/    moteur, métriques, walk-forward
  risk/        Risk Manager (dernier mot)
  approval/    Strategy Approval Engine
  ml/          dataset, modèles, entraînement
  api/         routes FastAPI
  db/          SQLAlchemy (backtests, versions de modèles, secrets chiffrés)
frontend/      React + TypeScript + Vite
docs/          architecture et feuille de route
```

## 10. Feuille de route

Voir `docs/ROADMAP.md`. Les modules Deep Learning, Reinforcement Learning et
l'exécution réelle sont annoncés comme **non implémentés** tant qu'ils ne sont
pas testés de bout en bout.

## 11. Avertissement

Aucune rentabilité n'est promise. Le trading comporte un risque de perte totale
du capital. Ce logiciel est un outil de recherche et de contrôle du risque, pas
une garantie de gain.
