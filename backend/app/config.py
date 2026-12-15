"""Configuration centralisée. Aucune clé n'est jamais écrite en dur dans le code."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "AI Quant Trading System"
    env: str = "dev"

    # Base de données
    database_url: str = "sqlite:///./ai_quant.db"
    redis_url: str = "redis://localhost:6379/0"

    # Secrets brokers / fournisseurs (chargés depuis l'environnement, jamais exposés)
    binance_api_key: str | None = None
    binance_api_secret: str | None = None
    deriv_app_id: str | None = None
    deriv_api_token: str | None = None
    twelvedata_api_key: str | None = None
    oanda_api_key: str | None = None
    mt5_login: str | None = None
    mt5_password: str | None = None
    mt5_server: str | None = None

    # Coûts de transaction par défaut (en points de base)
    default_spread_bps: float = 1.0
    default_commission_bps: float = 5.0
    default_slippage_bps: float = 2.0

    # Risque
    risk_per_trade_pct: float = 0.75
    max_daily_loss_pct: float = 2.0
    max_drawdown_pct: float = 10.0
    max_open_positions: int = 3
    max_exposure_pct: float = 30.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
