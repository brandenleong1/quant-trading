# Experiment 001: Market Baselines

**Question:** what did simply holding these funds earn, and how bad did it get? Every later strategy is compared with this.

There's no hypothesis to reject: this experiment measures, and chooses nothing.

| | |
|---|---|
| Universe | SPY, QQQ, IWM, TLT, and GLD. They were picked in 2026, knowing that all five survived. |
| Data | Tiingo daily prices, with splits and dividends. The snapshot is pinned in `config.yaml`. |
| Baseline 1 | Hold SPY. |
| Baseline 2 | Hold all five in equal shares, put back to 20% each at every month's last close. |
| Period | 2004-11-18, when all five exist, to the end of the snapshot. SPY's own history from 1993 is shown too. |
| Costs | None. SPY never trades, but the monthly rebalancing would cost something, so baseline 2 is slightly flattered. |
| Cash rate | The 3-month US Treasury yield (FRED `DGS3MO`), averaged over the period, for the Sharpe ratio. |
| Measures | Total and annual return, volatility, Sharpe ratio, drawdown, and correlations of daily returns. |

```sh
python scripts/run_baselines.py    # writes reports/001/
```

## Conclusion

Not run yet.
