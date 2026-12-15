# Architecture

```
                ┌──────────────────────────────┐
                │        Frontend (React)      │
                │  dashboard, backtests, états │
                └──────────────┬───────────────┘
                               │ HTTP /api
                ┌──────────────▼───────────────┐
                │        API Gateway           │
                │          FastAPI             │
                └───┬───────┬───────┬──────────┘
                    │       │       │
      ┌─────────────▼─┐ ┌───▼────┐ ┌▼──────────────┐
      │  Data Router  │ │Backtest│ │ Approval +    │
      │  7 providers  │ │ Engine │ │ Risk engines  │
      └───────┬───────┘ └───┬────┘ └───────────────┘
              │             │
      ┌───────▼───────┐ ┌───▼─────────┐
      │ Cache + QC    │ │ Feature eng.│
      │ trous/doublons│ │  causal     │
      └───────────────┘ └─────────────┘
```

## Découplage

- **Data Engine** : ne connaît ni les stratégies ni le risque.
- **Strategy Engine** : produit uniquement des positions cibles, sans coûts.
- **Backtest Engine** : applique les coûts, les stops et le sizing.
- **Risk Engine** : indépendant de l'IA, peut bloquer n'importe quel signal.
- **Approval Engine** : juge les résultats, jamais les intentions.

## Garanties anti-biais

1. Les features sont causales (test dédié).
2. Les stratégies sont causales (test dédié).
3. L'exécution se fait à l'ouverture suivante.
4. Les coûts réduisent toujours le profit (test dédié).
5. Le walk-forward optimise sur le train et évalue sur le test.
6. Aucun modèle n'est promu automatiquement.
