#!/usr/bin/env python3
"""Diagnose why a strategy isn't generating signals.

This script analyzes how often each entry condition is met individually
to help understand why the strategy might not be generating signals.
"""

import sys
from pathlib import Path
from datetime import date
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from serenity.data.storage import DataStore
from serenity.data.serving import DataService
from serenity.config.loader import load_config
from serenity.strategy.swing_trend import SwingTrend

def main():
    # Load config
    config = load_config(Path("config"))
    strategy_config = config.strategies["swing_trend"]

    # Load data
    store = DataStore("data/parquet", "data/serenity.db")
    service = DataService(store=store, provider=None)

    symbols = ["AAPL", "MSFT", "GOOGL", "NVDA", "TSLA"]
    start_date = date(2023, 1, 1)
    end_date = date(2024, 12, 31)

    data = service.get_multi_bars(symbols, start_date, end_date)

    # Initialize strategy
    strategy = SwingTrend(strategy_config)

    print("=" * 80)
    print("SWING TREND STRATEGY DIAGNOSTIC")
    print("=" * 80)
    print(f"Date Range: {start_date} to {end_date}")
    print(f"Symbols: {', '.join(symbols)}")
    print()
    print("Parameters:")
    print(f"  Trend MA: {strategy._trend_ma_period}")
    print(f"  Entry MA: {strategy._entry_ma_period}")
    print(f"  RSI Range: {strategy._rsi_lower}-{strategy._rsi_upper}")
    print(f"  Required Lookback: {strategy.required_lookback_days} days")
    print()

    # Check each symbol
    total_days = 0
    total_with_data = 0

    condition_counts = {
        "above_trend_ma": 0,
        "pullback_to_ma": 0,
        "rsi_in_range": 0,
        "bullish_reversal": 0,
        "all_conditions": 0,
    }

    for symbol in symbols:
        if symbol not in data:
            print(f"\n{symbol}: NO DATA")
            continue

        df = data[symbol]
        print(f"\n{symbol}: {len(df)} bars")

        # Prepare and compute indicators
        df = strategy._prepare_dataframe(df, end_date)
        if df is None:
            print(f"  ✗ Not enough lookback data")
            continue

        df = strategy._compute_indicators(df)
        if df is None or len(df) < 2:
            print(f"  ✗ Failed to compute indicators")
            continue

        symbol_days = 0
        symbol_conditions = {k: 0 for k in condition_counts.keys()}

        # Analyze each day
        for i in range(1, len(df)):
            current = df.iloc[i]
            previous = df.iloc[i-1]

            # Check each condition
            above_trend = current["close"] > current["trend_ma"]

            entry_ma = current["entry_ma"]
            pullback_tolerance = entry_ma * 0.02
            pullback = current["low"] <= entry_ma + pullback_tolerance

            rsi_val = current["rsi"]
            rsi_ok = strategy._rsi_lower <= rsi_val <= strategy._rsi_upper

            bullish = strategy._is_bullish_reversal(current, previous)

            # Count
            symbol_days += 1
            if above_trend:
                symbol_conditions["above_trend_ma"] += 1
            if pullback:
                symbol_conditions["pullback_to_ma"] += 1
            if rsi_ok:
                symbol_conditions["rsi_in_range"] += 1
            if bullish:
                symbol_conditions["bullish_reversal"] += 1
            if above_trend and pullback and rsi_ok and bullish:
                symbol_conditions["all_conditions"] += 1

        # Print symbol summary
        print(f"  Analyzed: {symbol_days} days")
        if symbol_days > 0:
            print(f"  Above Trend MA:     {symbol_conditions['above_trend_ma']:4d} ({100*symbol_conditions['above_trend_ma']/symbol_days:5.1f}%)")
            print(f"  Pullback to MA:     {symbol_conditions['pullback_to_ma']:4d} ({100*symbol_conditions['pullback_to_ma']/symbol_days:5.1f}%)")
            print(f"  RSI in Range:       {symbol_conditions['rsi_in_range']:4d} ({100*symbol_conditions['rsi_in_range']/symbol_days:5.1f}%)")
            print(f"  Bullish Reversal:   {symbol_conditions['bullish_reversal']:4d} ({100*symbol_conditions['bullish_reversal']/symbol_days:5.1f}%)")
            print(f"  ALL Conditions:     {symbol_conditions['all_conditions']:4d} ({100*symbol_conditions['all_conditions']/symbol_days:5.1f}%)")

        # Add to totals
        total_days += symbol_days
        total_with_data += 1
        for k in condition_counts.keys():
            condition_counts[k] += symbol_conditions[k]

    # Overall summary
    print()
    print("=" * 80)
    print("OVERALL SUMMARY")
    print("=" * 80)
    print(f"Total symbols analyzed: {total_with_data}/{len(symbols)}")
    print(f"Total trading days: {total_days}")
    print()

    if total_days > 0:
        print("Condition Hit Rates:")
        print(f"  Above Trend MA:     {condition_counts['above_trend_ma']:5d} ({100*condition_counts['above_trend_ma']/total_days:5.1f}%)")
        print(f"  Pullback to MA:     {condition_counts['pullback_to_ma']:5d} ({100*condition_counts['pullback_to_ma']/total_days:5.1f}%)")
        print(f"  RSI in Range:       {condition_counts['rsi_in_range']:5d} ({100*condition_counts['rsi_in_range']/total_days:5.1f}%)")
        print(f"  Bullish Reversal:   {condition_counts['bullish_reversal']:5d} ({100*condition_counts['bullish_reversal']/total_days:5.1f}%)")
        print(f"  ALL Conditions:     {condition_counts['all_conditions']:5d} ({100*condition_counts['all_conditions']/total_days:5.1f}%)")
        print()

        if condition_counts['all_conditions'] == 0:
            print("❌ NO SIGNALS GENERATED")
            print()
            print("Recommendations:")
            print("  1. Relax RSI range (e.g., 30-60 instead of 40-50)")
            print("  2. Increase pullback tolerance (e.g., 5% instead of 2%)")
            print("  3. Remove bullish reversal requirement (too restrictive)")
            print("  4. Test with different symbols or time periods")
        else:
            print(f"✓ {condition_counts['all_conditions']} potential signals found!")

    print()

if __name__ == "__main__":
    main()
