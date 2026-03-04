"""Config-driven universe filtering with inheritance support."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import yaml

from serenity.config.models import UniverseConfig, UniverseFilters, UniverseSource
from serenity.platform import DataService

logger = logging.getLogger(__name__)

# Hardcoded S&P 500 sample for bootstrapping. In production, this would be fetched.
# Using a representative subset for Phase 1.
SP500_SAMPLE = [
    "AAPL", "ABBV", "ABT", "ACN", "ADBE", "ADI", "ADM", "ADP", "ADSK", "AEE",
    "AEP", "AES", "AFL", "AIG", "AIZ", "AJG", "AKAM", "ALB", "ALGN", "ALK",
    "ALL", "ALLE", "AMAT", "AMCR", "AMD", "AME", "AMGN", "AMP", "AMT", "AMZN",
    "ANET", "ANSS", "AON", "AOS", "APA", "APD", "APH", "APTV", "ARE", "ATO",
    "ATVI", "AVB", "AVGO", "AVY", "AWK", "AXP", "AZO", "BA", "BAC", "BAX",
    "BBWI", "BBY", "BDX", "BEN", "BF.B", "BIIB", "BIO", "BK", "BKNG", "BKR",
    "BLK", "BMY", "BR", "BRK.B", "BRO", "BSX", "BWA", "BXP", "C", "CAG",
    "CAH", "CARR", "CAT", "CB", "CBOE", "CBRE", "CCI", "CCL", "CDAY", "CDNS",
    "CDW", "CE", "CEG", "CF", "CFG", "CHD", "CHRW", "CHTR", "CI", "CINF",
    "CL", "CLX", "CMA", "CMCSA", "CME", "CMG", "CMI", "CMS", "CNC", "CNP",
    "COF", "COO", "COP", "COST", "CPB", "CPRT", "CPT", "CRL", "CRM", "CSCO",
    "CSGP", "CSX", "CTAS", "CTLT", "CTRA", "CTSH", "CTVA", "CVS", "CVX", "CZR",
    "D", "DAL", "DD", "DE", "DFS", "DG", "DGX", "DHI", "DHR", "DIS",
    "DISH", "DLR", "DLTR", "DOV", "DOW", "DPZ", "DRI", "DTE", "DUK", "DVA",
    "DVN", "DXC", "DXCM", "EA", "EBAY", "ECL", "ED", "EFX", "EIX", "EL",
    "EMN", "EMR", "ENPH", "EOG", "EPAM", "EQIX", "EQR", "EQT", "ES", "ESS",
    "ETN", "ETR", "ETSY", "EVRG", "EW", "EXC", "EXPD", "EXPE", "EXR", "F",
    "FANG", "FAST", "FBHS", "FCX", "FDS", "FDX", "FE", "FFIV", "FIS", "FISV",
    "FITB", "FLT", "FMC", "FOX", "FOXA", "FRC", "FRT", "FTNT", "FTV", "GD",
    "GE", "GILD", "GIS", "GL", "GLW", "GM", "GNRC", "GOOG", "GOOGL", "GPC",
    "GPN", "GRMN", "GS", "GWW", "HAL", "HAS", "HBAN", "HCA", "HD", "HOLX",
    "HON", "HPE", "HPQ", "HRL", "HSIC", "HST", "HSY", "HUM", "HWM", "IBM",
    "ICE", "IDXX", "IEX", "IFF", "ILMN", "INCY", "INTC", "INTU", "INVH", "IP",
    "IPG", "IQV", "IR", "IRM", "ISRG", "IT", "ITW", "IVZ", "J", "JBHT",
    "JCI", "JKHY", "JNJ", "JNPR", "JPM", "K", "KDP", "KEY", "KEYS", "KHC",
    "KIM", "KLAC", "KMB", "KMI", "KMX", "KO", "KR", "L", "LDOS", "LEN",
    "LH", "LHX", "LIN", "LKQ", "LLY", "LMT", "LNC", "LNT", "LOW", "LRCX",
    "LUMN", "LUV", "LVS", "LW", "LYB", "LYV", "MA", "MAA", "MAR", "MAS",
    "MCD", "MCHP", "MCK", "MCO", "MDLZ", "MDT", "MET", "META", "MGM", "MHK",
    "MKC", "MKTX", "MLM", "MMC", "MMM", "MNST", "MO", "MOH", "MOS", "MPC",
    "MPWR", "MRK", "MRNA", "MRO", "MS", "MSCI", "MSFT", "MSI", "MTB", "MTCH",
    "MTD", "MU", "NCLH", "NDAQ", "NDSN", "NEE", "NEM", "NFLX", "NI", "NKE",
    "NOC", "NOW", "NRG", "NSC", "NTAP", "NTRS", "NUE", "NVDA", "NVR", "NWL",
    "NWS", "NWSA", "NXPI", "O", "ODFL", "OGN", "OKE", "OMC", "ON", "ORCL",
    "ORLY", "OTIS", "OXY", "PARA", "PAYC", "PAYX", "PCAR", "PCG", "PEAK", "PEG",
    "PEP", "PFE", "PFG", "PG", "PGR", "PH", "PHM", "PKG", "PKI", "PLD",
    "PM", "PNC", "PNR", "PNW", "POOL", "PPG", "PPL", "PRU", "PSA", "PSX",
    "PTC", "PVH", "PWR", "PXD", "PYPL", "QCOM", "QRVO", "RCL", "RE", "REG",
    "REGN", "RF", "RHI", "RJF", "RL", "RMD", "ROK", "ROL", "ROP", "ROST",
    "RSG", "RTX", "SBAC", "SBNY", "SBUX", "SCHW", "SEE", "SHW", "SIVB", "SJM",
    "SLB", "SNA", "SNPS", "SO", "SPG", "SPGI", "SRE", "STE", "STT", "STX",
    "STZ", "SWK", "SWKS", "SYF", "SYK", "SYY", "T", "TAP", "TDG", "TDY",
    "TECH", "TEL", "TER", "TFC", "TFX", "TGT", "TJX", "TMO", "TMUS", "TPR",
    "TRGP", "TRMB", "TROW", "TRV", "TSCO", "TSLA", "TSN", "TT", "TTWO", "TXN",
    "TXT", "TYL", "UAL", "UDR", "UHS", "ULTA", "UNH", "UNP", "UPS", "URI",
    "USB", "V", "VFC", "VICI", "VLO", "VMC", "VNO", "VRSK", "VRSN", "VRTX",
    "VTR", "VTRS", "VZ", "WAB", "WAT", "WBA", "WBD", "WDC", "WEC", "WELL",
    "WFC", "WHR", "WM", "WMB", "WMT", "WRB", "WRK", "WST", "WTW", "WY",
    "WYNN", "XEL", "XOM", "XRAY", "XYL", "YUM", "ZBH", "ZBRA", "ZION", "ZTS",
]


def get_base_list(name: str) -> list[str]:
    """Get a base symbol list by name."""
    if name == "sp500":
        return SP500_SAMPLE.copy()
    raise ValueError(f"Unknown base list: {name}")


def load_universe_config(name: str, config_dir: str = "config") -> UniverseConfig:
    """Load universe config from YAML with base inheritance support.

    Args:
        name: Universe name (without .yaml extension)
        config_dir: Path to config directory

    Returns:
        UniverseConfig with base configs merged if applicable
    """
    config_path = Path(config_dir) / "universes" / f"{name}.yaml"

    if not config_path.exists():
        raise FileNotFoundError(f"Universe config not found: {config_path}")

    with open(config_path) as f:
        data = yaml.safe_load(f)

    # If has base, load and merge it first
    if data.get("base"):
        base_name = data["base"]
        base_config = load_universe_config(base_name, config_dir)
        data = merge_universe_configs(base_config.model_dump(), data)

    return UniverseConfig(**data)


def merge_universe_configs(base: dict, override: dict) -> dict:
    """Merge base and override universe configs.

    Override values take precedence. Filters are merged (override wins).
    Denylists are concatenated.

    Args:
        base: Base config dict
        override: Override config dict

    Returns:
        Merged config dict
    """
    merged = base.copy()

    # Override scalar fields
    for key in ["name", "refresh_frequency"]:
        if key in override:
            merged[key] = override[key]

    # Merge filters (override wins on conflicts)
    if "filters" in override:
        merged_filters = merged.get("filters", {}).copy()
        merged_filters.update(override["filters"])
        merged["filters"] = merged_filters

    # Merge denylists (concatenate, remove duplicates)
    base_denylist = set(merged.get("denylist", []))
    override_denylist = set(override.get("denylist", []))
    merged["denylist"] = list(base_denylist | override_denylist)

    # Override source if present
    if "source" in override:
        merged["source"] = override["source"]

    # Remove base field from result (already merged)
    merged.pop("base", None)

    return merged


class UniverseBuilder:
    """Builds filtered universes from config definitions."""

    def __init__(
        self,
        data_service: DataService,
        restricted_symbols: list[str] | None = None,
        ethical_symbols: list[str] | None = None,
    ):
        self._data_service = data_service
        self._restricted = set(restricted_symbols or [])
        self._ethical = set(ethical_symbols or [])

    def build(self, config: UniverseConfig, symbols: list[str] | None = None) -> list[str]:
        """Build a filtered universe from config. Returns list of symbols.

        Args:
            config: Universe configuration with filters and denylist.
            symbols: Pre-filtered symbol list to use instead of expanding from
                     config.source. Used by build_from_available() to avoid
                     re-expanding to the full base list.
        """
        if symbols is None:
            symbols = get_base_list(config.source.base_list)
        logger.info(f"Building universe '{config.name}' from {len(symbols)} base symbols")

        # Apply system-wide restrictions first (compliance/legal)
        if self._restricted:
            symbols = [s for s in symbols if s not in self._restricted]
            logger.info(f"After restricted list: {len(symbols)} symbols")

        # Apply ethical deny list (ESG/values-based exclusions)
        if self._ethical:
            before = len(symbols)
            symbols = [s for s in symbols if s not in self._ethical]
            removed = before - len(symbols)
            if removed > 0:
                logger.info(f"After ethical denylist: {len(symbols)} symbols (-{removed} excluded)")

        # Apply universe denylist (quality/strategic exclusions)
        if config.denylist:
            symbols = [s for s in symbols if s not in config.denylist]
            logger.info(f"After denylist: {len(symbols)} symbols")

        filtered = []
        for symbol in symbols:
            df = self._data_service.get_bars(symbol)
            if df.empty:
                continue

            # Apply filters on the most recent data
            latest = df.iloc[-1]

            # Price filter
            if config.filters.price_min > 0:
                if latest.get("close", 0) < config.filters.price_min:
                    continue

            # Volume filter (average daily volume)
            if config.filters.avg_daily_volume_min > 0:
                avg_vol = df["volume"].tail(20).mean() if len(df) >= 20 else df["volume"].mean()
                if avg_vol < config.filters.avg_daily_volume_min:
                    continue

            filtered.append(symbol)

        logger.info(
            f"Universe '{config.name}': {len(filtered)}/{len(symbols)} symbols passed filters"
        )
        return filtered

    def build_from_available(self, config: UniverseConfig) -> list[str]:
        """Build universe using only locally available data.

        Filters the base list to symbols with local data before applying
        universe filters. Use this for backtesting after ingestion.
        """
        available = set(self._data_service.available_symbols())
        base = get_base_list(config.source.base_list)
        symbols = [s for s in base if s in available]

        if not symbols:
            logger.warning(f"No local data available for universe '{config.name}'")
            return []

        logger.info(f"build_from_available: {len(symbols)}/{len(base)} symbols have local data")
        return self.build(config, symbols=symbols)
