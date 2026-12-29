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

From 2004-2026, holding just SPY earned a yearly return of 10.7%, and equal weight earned 10.0% but for less volatility (12.6% < 18.9%), lower worst drawdown (-31.9% > -55.2%), and better Sharpe ratio (0.67 > 0.53). The mix is less risky because TLT and GLD are relatively uncorrelated with individual funds, so they hold up when stocks fall. The three stock funds correlate at 0.82-0.92, so they add little protection when one of them falls.

This does not prove that spreading across multiple funds is generally better. We picked these funds in 2026 knowing that they did well after the fact. The Sharpe ratio also contains some uncertainty, about ±0.2, which is more than the gap we saw experimentally. It also costs money to move funds around frequently, and also is taxed higher.

We should aim to beat both the yearly return of holding SPY (10.7%) and the Sharpe ratio from balancing (0.67) for the next metric.
