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


class VolatilityAdjustment(BaseModel):
    enabled: bool = True
    vix_percentile_threshold: int = 80
    heat_reduction_r: float = 1.0


class RiskLadderStateConfig(BaseModel):
    """Config for a single risk ladder state (Normal, Caution, or Defensive)."""

    dd_threshold: float  # Portfolio DD % that triggers entry into this state
    loss_streak: int = 0  # Per-strategy consecutive losses that trigger this state
    r_scale: float = 1.0  # Multiplier on base r_percent
    heat_cap_r: float = 5.0  # Absolute max portfolio heat in R units


class RiskLadderKillSwitchConfig(BaseModel):
    """Config for the Kill Switch state (halt all new entries)."""

    dd_threshold: float = 0.20  # Portfolio DD % that triggers Kill Switch
    loss_streak: int = 10  # Per-strategy consecutive losses that trigger Kill Switch


class RiskLadderRecoveryConfig(BaseModel):
    """Recovery thresholds for climbing back up the ladder."""

    kill_switch_cooldown_days: int = 10  # Trading days before exiting Kill Switch
    defensive_to_caution_dd: float = 0.14  # DD must fall below this to leave Defensive
    caution_to_normal_dd: float = 0.05  # DD must fall below this to leave Caution


class RiskLadderConfig(BaseModel):
    """Four-state risk ladder replacing binary kill switch + drawdown throttle.

    States (ordered by severity): Normal → Caution → Defensive → Kill Switch.
    Triggers are OR conditions: either DD threshold OR loss streak.
    Recovery is slower than descent (hysteresis).
    """

    normal: RiskLadderStateConfig = Field(
        default_factory=lambda: RiskLadderStateConfig(
            dd_threshold=0.08, loss_streak=0, r_scale=1.0, heat_cap_r=5.0
        )
    )
    caution: RiskLadderStateConfig = Field(
        default_factory=lambda: RiskLadderStateConfig(
            dd_threshold=0.08, loss_streak=6, r_scale=0.75, heat_cap_r=4.0
        )
    )
    defensive: RiskLadderStateConfig = Field(
        default_factory=lambda: RiskLadderStateConfig(
            dd_threshold=0.14, loss_streak=8, r_scale=0.5, heat_cap_r=3.0
        )
    )
    kill_switch: RiskLadderKillSwitchConfig = Field(
        default_factory=RiskLadderKillSwitchConfig
    )
    recovery: RiskLadderRecoveryConfig = Field(
        default_factory=RiskLadderRecoveryConfig
    )


class RegimeAdjustmentEntry(BaseModel):
    """Risk scaling applied for a single market regime state."""

    r_scale: float = 1.0  # Multiplier on effective R after ladder scaling
    heat_cap_scale: float = 1.0  # Multiplier on effective heat cap after ladder
    max_new_entries: int | None = None  # Max new entry approvals per day (None = unlimited)


class RegimeAdjustmentConfig(BaseModel):
    """Per-regime risk adjustment factors.

    Applied multiplicatively after the risk ladder:
        effective_r        = r_percent × ladder_r_scale × regime_r_scale
        effective_heat_cap = ladder_heat_cap_r × regime_heat_cap_scale

    When absent from risk.yaml, regime adjustment is inactive (BULL defaults apply).
    """

    bull: RegimeAdjustmentEntry = Field(default_factory=RegimeAdjustmentEntry)
    choppy_bull: RegimeAdjustmentEntry | None = None  # None = falls back to neutral scaling
    weak_bull: RegimeAdjustmentEntry | None = None    # None = falls back to neutral scaling
    neutral: RegimeAdjustmentEntry = Field(
        default_factory=lambda: RegimeAdjustmentEntry(
            r_scale=0.5, heat_cap_scale=0.5, max_new_entries=2
        )
    )
    bear: RegimeAdjustmentEntry = Field(
        default_factory=lambda: RegimeAdjustmentEntry(
            r_scale=0.25, heat_cap_scale=0.25, max_new_entries=1
        )
    )


class RiskConfig(BaseModel):
    r_percent: float = 0.01
    cluster_limits: ClusterLimits = ClusterLimits()
    volatility_adjustment: VolatilityAdjustment = VolatilityAdjustment()
    risk_ladder: RiskLadderConfig = Field(default_factory=RiskLadderConfig)
    regime_adjustment: RegimeAdjustmentConfig | None = None  # None = regime inactive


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
    track_wash_sales: bool = True  # Log wash sale warnings (non-blocking)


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


# --- Restricted and ethical symbols ---


class RestrictedSymbolsConfig(BaseModel):
    """Symbols excluded from all trading due to compliance or legal restrictions."""

    symbols: list[str] = Field(default_factory=list)


class EthicalDenylistConfig(BaseModel):
    """Symbols excluded on ethical/ESG grounds, organized by named category.

    Each key is a category name (e.g. 'tobacco', 'weapons'); each value is a
    list of ticker symbols to exclude. All categories are applied by default.
    """

    categories: dict[str, list[str]] = Field(default_factory=dict)

    def all_symbols(self) -> set[str]:
        """Flat set of all denied symbols across all categories."""
        result: set[str] = set()
        for symbols in self.categories.values():
            result.update(symbols)
        return result

    def summary(self) -> str:
        """Human-readable summary of denied categories and counts."""
        parts = [f"{cat}({len(syms)})" for cat, syms in self.categories.items() if syms]
        return ", ".join(parts) if parts else "none"


# --- Grid ---


class GridConfig(BaseModel):
    """Config for a parameter sweep grid experiment.

    base_strategy: name of a strategy in SerenityConfig.strategies that
    provides the starting config. Each combo applies axis overrides on top.
    axes: dict of dotted key paths → list of values to sweep.
    The grid generates the full cross-product of all axes.
    """

    base_strategy: str
    description: str = ""
    axes: dict[str, list] = Field(default_factory=dict)

    @property
    def combo_count(self) -> int:
        """Total number of parameter combinations."""
        if not self.axes:
            return 1
        count = 1
        for values in self.axes.values():
            count *= len(values)
        return count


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
    ethical_denylist: EthicalDenylistConfig = Field(default_factory=EthicalDenylistConfig)
