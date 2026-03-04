"""Pydantic models for all Serenity configuration."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field


# --- Settings ---


class AccountConfig(BaseModel):
    initial_equity: float = 10000.0
    currency: str = "USD"


class PathsConfig(BaseModel):
    data_dir: str = "data/"
    clean_dir: str = "data/market/daily/"
    db_path: str = "data/serenity.db"

    def resolve(self, project_root: Path) -> PathsConfig:
        """Resolve relative paths against project root."""
        return PathsConfig(
            data_dir=str(project_root / self.data_dir),
            clean_dir=str(project_root / self.clean_dir),
            db_path=str(project_root / self.db_path),
        )


class LoggingConfig(BaseModel):
    level: str = "INFO"


class SettingsConfig(BaseModel):
    account: AccountConfig = AccountConfig()
    paths: PathsConfig = PathsConfig()
    logging: LoggingConfig = LoggingConfig()


# --- Risk ---


class ClusterLimits(BaseModel):
    max_per_strategy: int = 3
    max_per_sector: int = 3
    max_same_direction: int = 4


class DrawdownThrottleLevel(BaseModel):
    level: str
    dd_range: list[float]
    r_percent: float
    max_heat_r: float


class VolatilityAdjustment(BaseModel):
    enabled: bool = True
    vix_percentile_threshold: int = 80
    heat_reduction_r: float = 1.0


class NegativeExpectancySwitch(BaseModel):
    rolling_trades: int = 30
    threshold_r: float = 0.0


class MaxDrawdownSwitch(BaseModel):
    multiplier: float = 1.5


class LowProfitFactorSwitch(BaseModel):
    rolling_trades: int = 20
    threshold: float = 1.1


class KillSwitchesConfig(BaseModel):
    negative_expectancy: NegativeExpectancySwitch = NegativeExpectancySwitch()
    max_drawdown: MaxDrawdownSwitch = MaxDrawdownSwitch()
    low_profit_factor: LowProfitFactorSwitch = LowProfitFactorSwitch()


class RiskConfig(BaseModel):
    r_percent: float = 0.01
    max_heat_r: float = 5.0
    cluster_limits: ClusterLimits = ClusterLimits()
    drawdown_throttle: list[DrawdownThrottleLevel] = Field(default_factory=list)
    volatility_adjustment: VolatilityAdjustment = VolatilityAdjustment()
    kill_switches: KillSwitchesConfig = KillSwitchesConfig()


# --- Strategy ---


class TrailingConfig(BaseModel):
    method: str = "atr"
    atr_multiple: float = 1.0
    activate_after_r: float = 2.5


class StopRulesConfig(BaseModel):
    method: str = "atr_multiple"
    atr_multiple: float = 1.2


class ExitRulesConfig(BaseModel):
    primary_target_r: float = 2.5
    use_trailing_stop: bool = True
    trailing: TrailingConfig = TrailingConfig()


class EntryRulesConfig(BaseModel):
    model_config = {"extra": "allow"}


class StrategyConfig(BaseModel):
    name: str
    enabled: bool = True
    universe: str = "swing_universe"
    instrument_mode: str = "stocks_only"
    parameters: dict = Field(default_factory=dict)
    entry_rules: EntryRulesConfig = EntryRulesConfig()
    stop_rules: StopRulesConfig = StopRulesConfig()
    exit_rules: ExitRulesConfig = ExitRulesConfig()


# --- Universe ---


class UniverseFilters(BaseModel):
    market_cap_min: float = 0.0
    avg_daily_volume_min: float = 0.0
    price_min: float = 0.0


class UniverseSource(BaseModel):
    base_list: str = "sp500"


class UniverseConfig(BaseModel):
    name: str
    base: str | None = None  # Optional base universe to inherit from
    refresh_frequency: str = "monthly"
    filters: UniverseFilters = UniverseFilters()
    source: UniverseSource = UniverseSource()
    denylist: list[str] = Field(default_factory=list)  # Symbols to exclude


# --- Backtest ---


class SlippageConfig(BaseModel):
    model: str = "fixed"
    fixed_per_share: float = 0.02


class CommissionsConfig(BaseModel):
    model: str = "zero"


class BacktestDefaults(BaseModel):
    start_date: date = date(2019, 1, 1)
    end_date: date = date(2024, 12, 31)


class WalkForwardConfig(BaseModel):
    is_window_days: int = 756
    oos_window_days: int = 252
    step_days: int = 126


class BacktestConfig(BaseModel):
    slippage: SlippageConfig = SlippageConfig()
    commissions: CommissionsConfig = CommissionsConfig()
    defaults: BacktestDefaults = BacktestDefaults()
    walk_forward: WalkForwardConfig = WalkForwardConfig()


# --- Data Providers ---


class YFinanceProviderConfig(BaseModel):
    enabled: bool = True
    rate_limit_seconds: float = 1.0
    max_retries: int = 3
    timeout_seconds: int = 30


class AlpacaProviderConfig(BaseModel):
    enabled: bool = False
    api_key_env: str = "ALPACA_API_KEY"
    api_secret_env: str = "ALPACA_API_SECRET"
    base_url: str = "https://paper-api.alpaca.markets"


class DataProvidersConfig(BaseModel):
    providers: dict = Field(default_factory=dict)


# --- Restricted symbols ---


class RestrictedSymbolsConfig(BaseModel):
    """Symbols excluded from all trading due to compliance or legal restrictions."""

    symbols: list[str] = Field(default_factory=list)


# --- Top-level ---


class SerenityConfig(BaseModel):
    """Top-level config aggregating all sub-configs."""

    settings: SettingsConfig = SettingsConfig()
    risk: RiskConfig = RiskConfig()
    strategies: dict[str, StrategyConfig] = Field(default_factory=dict)
    universes: dict[str, UniverseConfig] = Field(default_factory=dict)
    backtest: BacktestConfig = BacktestConfig()
    data_providers: DataProvidersConfig = DataProvidersConfig()
    restricted: RestrictedSymbolsConfig = RestrictedSymbolsConfig()
