# Feuille de route

## Fait et testé

- Phase 1 : structure, configuration, secrets chiffrés
- Phase 2 : connecteurs (7 fournisseurs) + routeur avec repli explicite
- Phase 3 : cache local + contrôle qualité (trous, doublons, NaN)
- Phase 4 : 8 stratégies à règles explicites et causales
- Phase 5 : backtest (coûts, SL/TP, trailing, sizing), métriques, Monte Carlo, walk-forward
- Phase 6 : Machine Learning (RF, Gradient Boosting, Logistic), splits temporels
- Phase 10 : Strategy Approval Engine
- Phase 11 : Risk Management Engine
- Phase 13 (partiel) : dashboard React branché sur l'API

## À faire

- Phase 7 : Deep Learning (LSTM, GRU, CNN 1D, Transformer) avec PyTorch
- Phase 8 : Reinforcement Learning (PPO, A2C, SAC) + environnement de simulation
- Phase 9 : optimisation Optuna (installée, non branchée à l'API)
- Phase 12 : moteur d'exécution (paper trading d'abord, réel ensuite)
- Phase 13 : dashboard complet (16 vues demandées)
- Phase 14 : tests d'intégration et de sécurité
- Phase 15 : paper trading continu
- Phase 16 : production (CI, monitoring, sauvegardes)

## Blocages connus

- Binance : HTTP 451 depuis les IP européennes/US (contourné par Kraken/Coinbase)
- Deriv : WebSocket bloqué depuis les IP de datacenter
- MetaTrader 5 : nécessite un pont local Windows (non inclus)
- Stooq : renvoie une page HTML depuis ce serveur, inutilisable en l'état
