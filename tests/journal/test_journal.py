"""Tests for TradeJournal."""

import pytest
from datetime import date
from unittest.mock import Mock, MagicMock

from serenity.platform.journal.journal import TradeJournal
from serenity.core.models import Trade, Position
from serenity.core.enums import Direction, PositionStatus, ExitReason


def create_sample_trade(
    trade_id: str = "trade1",
    symbol: str = "AAPL",
    pnl: float = 500.0,
    r_multiple: float = 2.0,
) -> Trade:
    """Create sample trade for testing."""
    position = Position(
        position_id=f"pos_{trade_id}",
        strategy="SwingTrend",
        symbol=symbol,
        direction=Direction.LONG,
        entry_date=date(2023, 1, 3),
        entry_price=100.0,
        shares=100,
        stop_price=95.0,
        target_price=110.0,
        risk_amount=500.0,
        status=PositionStatus.CLOSED,
    )

    trade = Trade(
        trade_id=trade_id,
        position=position,
        exit_date=date(2023, 1, 5),
        exit_price=105.0,
        exit_reason=ExitReason.TARGET_HIT,
        pnl=pnl,
        r_multiple=r_multiple,
        holding_days=2,
    )

    return trade


@pytest.fixture
def mock_store():
    """Mock DataStore."""
    store = Mock()
    store.save_trades = MagicMock()
    return store


@pytest.fixture
def journal(mock_store):
    """Create TradeJournal with mock store."""
    return TradeJournal(store=mock_store)


# ============================================================================
# Initialization Tests
# ============================================================================


class TestInitialization:
    """Test TradeJournal initialization."""

    def test_initialization(self, mock_store):
        """TradeJournal initializes correctly."""
        journal = TradeJournal(store=mock_store)

        assert journal._store is mock_store
        assert journal.trade_count == 0

    def test_initial_buffer_empty(self, journal):
        """Initial buffer is empty."""
        assert journal.trade_count == 0


# ============================================================================
# Record Tests
# ============================================================================


class TestRecord:
    """Test trade recording."""

    def test_record_adds_to_buffer(self, journal):
        """record() adds trade to buffer."""
        trade = create_sample_trade()

        journal.record(trade)

        assert journal.trade_count == 1

    def test_record_multiple_trades(self, journal):
        """record() handles multiple trades."""
        trade1 = create_sample_trade(trade_id="t1", symbol="AAPL")
        trade2 = create_sample_trade(trade_id="t2", symbol="MSFT")
        trade3 = create_sample_trade(trade_id="t3", symbol="GOOGL")

        journal.record(trade1)
        journal.record(trade2)
        journal.record(trade3)

        assert journal.trade_count == 3

    def test_record_does_not_write_immediately(self, journal, mock_store):
        """record() does not write to store immediately."""
        trade = create_sample_trade()

        journal.record(trade)

        # Should NOT have written yet
        mock_store.save_trades.assert_not_called()

    def test_record_different_trades(self, journal):
        """record() handles trades with different characteristics."""
        winner = create_sample_trade(trade_id="win", pnl=800.0, r_multiple=1.6)
        loser = create_sample_trade(trade_id="lose", pnl=-500.0, r_multiple=-1.0)

        journal.record(winner)
        journal.record(loser)

        assert journal.trade_count == 2


# ============================================================================
# Flush Tests
# ============================================================================


class TestFlush:
    """Test flushing trades to storage."""

    def test_flush_writes_to_store(self, journal, mock_store):
        """flush() writes all trades to store."""
        trade1 = create_sample_trade(trade_id="t1")
        trade2 = create_sample_trade(trade_id="t2")

        journal.record(trade1)
        journal.record(trade2)
        journal.flush()

        # Should have called save_trades once with a DataFrame
        assert mock_store.save_trades.call_count == 1

        # Check that a DataFrame was passed with both trades
        call_args = mock_store.save_trades.call_args[0]
        df = call_args[0]
        assert len(df) == 2  # Two trades in DataFrame

    def test_flush_clears_buffer(self, journal):
        """flush() clears the buffer."""
        trade = create_sample_trade()

        journal.record(trade)
        assert journal.trade_count == 1

        journal.flush()

        # Buffer should be empty
        assert journal.trade_count == 0

    def test_flush_empty_buffer(self, journal, mock_store):
        """flush() handles empty buffer gracefully."""
        journal.flush()

        # Should not have written anything
        mock_store.save_trades.assert_not_called()

    def test_flush_multiple_times(self, journal, mock_store):
        """flush() can be called multiple times."""
        trade1 = create_sample_trade(trade_id="t1")
        trade2 = create_sample_trade(trade_id="t2")

        # First batch
        journal.record(trade1)
        journal.flush()

        # Should have flushed first batch
        assert mock_store.save_trades.call_count == 1
        first_call_df = mock_store.save_trades.call_args_list[0][0][0]
        assert len(first_call_df) == 1

        # Second batch
        journal.record(trade2)
        journal.flush()

        # Should have flushed second batch
        assert mock_store.save_trades.call_count == 2
        second_call_df = mock_store.save_trades.call_args_list[1][0][0]
        assert len(second_call_df) == 1

    def test_flush_writes_in_order(self, journal, mock_store):
        """flush() writes trades in recording order."""
        trades = [
            create_sample_trade(trade_id=f"t{i}")
            for i in range(5)
        ]

        for trade in trades:
            journal.record(trade)

        journal.flush()

        # Should have called save_trades once with all trades
        assert mock_store.save_trades.call_count == 1

        # Check DataFrame has all trades in order
        df = mock_store.save_trades.call_args[0][0]
        assert len(df) == 5
        # Check that trade_ids are in order
        assert list(df["trade_id"]) == ["t0", "t1", "t2", "t3", "t4"]


# ============================================================================
# Trade Count Tests
# ============================================================================


class TestTradeCount:
    """Test trade_count property."""

    def test_trade_count_starts_zero(self, journal):
        """trade_count starts at zero."""
        assert journal.trade_count == 0

    def test_trade_count_increments(self, journal):
        """trade_count increments with each record."""
        assert journal.trade_count == 0

        journal.record(create_sample_trade(trade_id="t1"))
        assert journal.trade_count == 1

        journal.record(create_sample_trade(trade_id="t2"))
        assert journal.trade_count == 2

        journal.record(create_sample_trade(trade_id="t3"))
        assert journal.trade_count == 3

    def test_trade_count_resets_after_flush(self, journal):
        """trade_count resets to zero after flush."""
        journal.record(create_sample_trade(trade_id="t1"))
        journal.record(create_sample_trade(trade_id="t2"))

        assert journal.trade_count == 2

        journal.flush()

        assert journal.trade_count == 0


# ============================================================================
# Integration Tests
# ============================================================================


class TestIntegration:
    """Test complete record-flush workflow."""

    def test_record_flush_cycle(self, journal, mock_store):
        """Complete record-flush cycle works correctly."""
        # Record some trades
        trades = [create_sample_trade(trade_id=f"t{i}") for i in range(3)]

        for trade in trades:
            journal.record(trade)

        assert journal.trade_count == 3
        mock_store.save_trades.assert_not_called()

        # Flush
        journal.flush()

        assert journal.trade_count == 0
        assert mock_store.save_trades.call_count == 1
        # Check DataFrame has 3 trades
        df = mock_store.save_trades.call_args[0][0]
        assert len(df) == 3

    def test_multiple_record_flush_cycles(self, journal, mock_store):
        """Multiple record-flush cycles work correctly."""
        # First cycle
        journal.record(create_sample_trade(trade_id="t1"))
        journal.record(create_sample_trade(trade_id="t2"))
        journal.flush()

        # First flush should have 2 trades
        assert mock_store.save_trades.call_count == 1
        df1 = mock_store.save_trades.call_args_list[0][0][0]
        assert len(df1) == 2
        assert journal.trade_count == 0

        # Second cycle
        journal.record(create_sample_trade(trade_id="t3"))
        journal.flush()

        # Second flush should have 1 trade
        assert mock_store.save_trades.call_count == 2
        df2 = mock_store.save_trades.call_args_list[1][0][0]
        assert len(df2) == 1
        assert journal.trade_count == 0

    def test_flush_without_record(self, journal, mock_store):
        """Can flush even without recording anything."""
        journal.flush()
        journal.flush()

        mock_store.save_trades.assert_not_called()
        assert journal.trade_count == 0


# ============================================================================
# Edge Cases Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases."""

    def test_record_same_trade_twice(self, journal):
        """Can record same trade object twice (unusual but allowed)."""
        trade = create_sample_trade()

        journal.record(trade)
        journal.record(trade)

        assert journal.trade_count == 2

    def test_flush_after_store_error(self, journal, mock_store):
        """flush() raises error if store fails."""
        mock_store.save_trades.side_effect = Exception("Database error")

        trade = create_sample_trade()
        journal.record(trade)

        # Should raise the exception
        with pytest.raises(Exception, match="Database error"):
            journal.flush()

    def test_large_batch(self, journal, mock_store):
        """Can handle large batch of trades."""
        trades = [create_sample_trade(trade_id=f"t{i}") for i in range(100)]

        for trade in trades:
            journal.record(trade)

        assert journal.trade_count == 100

        journal.flush()

        # Should flush all 100 trades in one DataFrame
        assert mock_store.save_trades.call_count == 1
        df = mock_store.save_trades.call_args[0][0]
        assert len(df) == 100
        assert journal.trade_count == 0

    def test_journal_with_different_trade_types(self, journal):
        """Journal handles different exit reasons and directions."""
        # Long winner (target hit)
        pos1 = Position(
            position_id="pos1",
            strategy="SwingTrend",
            symbol="AAPL",
            direction=Direction.LONG,
            entry_date=date(2023, 1, 3),
            entry_price=100.0,
            shares=100,
            stop_price=95.0,
            target_price=110.0,
            risk_amount=500.0,
            status=PositionStatus.CLOSED,
        )
        trade1 = Trade(
            trade_id="t1",
            position=pos1,
            exit_date=date(2023, 1, 5),
            exit_price=110.0,
            exit_reason=ExitReason.TARGET_HIT,
            pnl=1000.0,
            r_multiple=2.0,
            holding_days=2,
        )

        # Long loser (stop hit)
        pos2 = Position(
            position_id="pos2",
            strategy="SwingTrend",
            symbol="MSFT",
            direction=Direction.LONG,
            entry_date=date(2023, 1, 3),
            entry_price=100.0,
            shares=100,
            stop_price=95.0,
            target_price=110.0,
            risk_amount=500.0,
            status=PositionStatus.CLOSED,
        )
        trade2 = Trade(
            trade_id="t2",
            position=pos2,
            exit_date=date(2023, 1, 4),
            exit_price=95.0,
            exit_reason=ExitReason.STOP_HIT,
            pnl=-500.0,
            r_multiple=-1.0,
            holding_days=1,
        )

        # Short winner
        pos3 = Position(
            position_id="pos3",
            strategy="SwingTrend",
            symbol="TSLA",
            direction=Direction.SHORT,
            entry_date=date(2023, 1, 3),
            entry_price=200.0,
            shares=50,
            stop_price=210.0,
            target_price=180.0,
            risk_amount=500.0,
            status=PositionStatus.CLOSED,
        )
        trade3 = Trade(
            trade_id="t3",
            position=pos3,
            exit_date=date(2023, 1, 6),
            exit_price=180.0,
            exit_reason=ExitReason.TARGET_HIT,
            pnl=1000.0,
            r_multiple=2.0,
            holding_days=3,
        )

        journal.record(trade1)
        journal.record(trade2)
        journal.record(trade3)

        assert journal.trade_count == 3
