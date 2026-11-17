"""Walk-Forward Portfolio Tearsheet, Power Greeks & Multi-Sleeve Risk Analytics."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from nodex.market_simulator import MarketHistory
from nodex.network import GridSpec
from nodex.risk_greeks import PowerGreeksSummary, compute_desk_power_greeks
from nodex.strategies.bess_tolling import BessBacktestResult, run_bess_walkforward
from nodex.strategies.dart_virtuals import DartBacktestResult, run_dart_walkforward
from nodex.strategies.ftr_portfolio import FtrBacktestResult, run_ftr_walkforward


def compute_pnl_metrics(daily_pnl: np.ndarray) -> dict:
    """Computes institutional trading desk metrics from daily OOS PnL ($)."""
    n = len(daily_pnl)
    tot = float(np.sum(daily_pnl))
    mean_d = float(np.mean(daily_pnl))
    std_d = float(np.std(daily_pnl, ddof=1)) if n > 1 else 0.0
    sharpe = (mean_d / std_d * np.sqrt(252.0)) if std_d > 1e-9 else 0.0

    downside = daily_pnl[daily_pnl < 0.0]
    down_std = float(np.sqrt(np.mean(downside ** 2))) if len(downside) > 0 else 0.0
    sortino = (mean_d / down_std * np.sqrt(252.0)) if down_std > 1e-9 else (sharpe * 1.4 if mean_d > 0 else 0.0)

    cum = np.cumsum(daily_pnl)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    drawdowns = peak - cum
    max_dd = float(np.max(drawdowns)) if n > 0 else 0.0
    calmar = (mean_d * 252.0 / max_dd) if max_dd > 1e-6 else (10.0 if mean_d > 0 else 0.0)

    wins = daily_pnl[daily_pnl > 0.0]
    losses = daily_pnl[daily_pnl < 0.0]
    win_rate = float(np.mean(daily_pnl > 0.0)) * 100.0
    gross_win = float(np.sum(wins)) if len(wins) > 0 else 0.0
    gross_loss = float(-np.sum(losses)) if len(losses) > 0 else 0.0
    profit_factor = (gross_win / gross_loss) if gross_loss > 1e-6 else (99.9 if gross_win > 0 else 0.0)

    var95_daily = float(np.percentile(daily_pnl, 5.0))
    skew = float(np.mean(((daily_pnl - mean_d) / max(std_d, 1e-6)) ** 3))

    return {
        "days": n,
        "total_pnl": round(tot, 2),
        "mean_daily_pnl": round(mean_d, 2),
        "daily_vol": round(std_d, 2),
        "sharpe": round(sharpe, 2),
        "sortino": round(sortino, 2),
        "max_drawdown": round(max_dd, 2),
        "calmar": round(calmar, 2),
        "win_rate_pct": round(win_rate, 1),
        "profit_factor": round(min(profit_factor, 99.9), 2),
        "worst_day": round(float(np.min(daily_pnl)), 2),
        "best_day": round(float(np.max(daily_pnl)), 2),
        "var95_daily": round(var95_daily, 2),
        "skewness": round(skew, 2),
    }


@dataclass
class DeskBacktestBundle:
    ftr: FtrBacktestResult
    dart: DartBacktestResult
    bess: BessBacktestResult
    greeks: PowerGreeksSummary
    combined_daily_pnl: np.ndarray
    metrics: dict
    sleeve_corr: list[list[float]]


def run_full_desk_backtest(
    grid: GridSpec,
    hist: MarketHistory,
    oos_start_day: int = 60,
) -> DeskBacktestBundle:
    ftr = run_ftr_walkforward(grid, hist, oos_start_day=oos_start_day)
    active_ftr_buses = {
        int(p["src_bus"]) for p in ftr.path_summary if abs(p["final_mw"]) > 0.5
    } | {int(p["sink_bus"]) for p in ftr.path_summary if abs(p["final_mw"]) > 0.5}

    dart = run_dart_walkforward(
        grid, hist, oos_start_day=oos_start_day, active_ftr_buses=active_ftr_buses
    )
    bess = run_bess_walkforward(hist, oos_start_day=oos_start_day)

    # Combined Desk Trading Book uses Net-of-Toll BESS Merchant Alpha + FTR + DART Virtuals
    combined = ftr.structural_daily_pnl + dart.daily_pnl + bess.bellman_net_daily_pnl
    corr_mat = np.corrcoef(
        np.vstack([ftr.structural_daily_pnl, dart.daily_pnl, bess.bellman_net_daily_pnl])
    )
    corr_mat = np.nan_to_num(corr_mat, nan=0.0)

    if ftr.monthly_records:
        ftr_weights = np.mean([m["struct_weights_mw"] for m in ftr.monthly_records], axis=0)
    else:
        ftr_weights = np.array([p["final_mw"] for p in ftr.path_summary], dtype=np.float64)
    greeks = compute_desk_power_greeks(
        grid, hist, ftr_weights, combined, oos_start_day=oos_start_day
    )

    metrics = {
        "combined": compute_pnl_metrics(combined),
        "ftr_structural": compute_pnl_metrics(ftr.structural_daily_pnl),
        "ftr_naive": compute_pnl_metrics(ftr.naive_daily_pnl),
        "dart_virtuals": compute_pnl_metrics(dart.daily_pnl),
        "bess_bellman_net": compute_pnl_metrics(bess.bellman_net_daily_pnl),
        "bess_bellman_gross": compute_pnl_metrics(bess.bellman_daily_pnl),
        "bess_det_lp_net": compute_pnl_metrics(bess.det_lp_net_daily_pnl),
        "bess_det_lp_gross": compute_pnl_metrics(bess.det_lp_daily_pnl),
        "bess_heuristic": compute_pnl_metrics(bess.heuristic_daily_pnl),
        "bess_oracle": compute_pnl_metrics(bess.oracle_daily_pnl),
    }

    return DeskBacktestBundle(
        ftr=ftr,
        dart=dart,
        bess=bess,
        greeks=greeks,
        combined_daily_pnl=combined,
        metrics=metrics,
        sleeve_corr=[[round(float(v), 3) for v in row] for row in corr_mat],
    )
