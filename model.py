"""Sensitivities, stress test and event study."""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from data import UNIVERSE


def zone_factors(europe: bool) -> list:
    """Europe uses the euro-area rate and no gas factor: free European gas prices are monthly."""
    return ["MARKET", "BRENT", "RATE_EU", "USD"] if europe else ["MARKET", "BRENT", "GAS_US", "RATE_US", "USD"]


def window_before(df, date, weeks):
    """The last `weeks` full weeks ending strictly before `date`."""
    past = df.loc[df.index < pd.Timestamp(date)]
    if len(past) < weeks:
        raise ValueError(f"Only {len(past)} weeks available before {date}, {weeks} needed")
    return past.iloc[-weeks:]


def fit(returns, factors, ticker, date, weeks=104):
    """OLS with Newey-West standard errors (4 lags), on pre-event data only."""
    cols = zone_factors(UNIVERSE.loc[ticker, "europe"])
    d = window_before(factors[cols].join(returns[ticker].rename("y")), date, weeks).dropna()
    if len(d) < .9 * weeks:
        raise ValueError(f"{ticker}: too many missing weeks before {date}")
    return sm.OLS(d["y"], sm.add_constant(d[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 4})


def stress(returns, factors, shock, date, weeks=104):
    """Estimated move of each index (%) for a one-week shock, with a 95% range."""
    rows = []
    for t, u in UNIVERSE.iterrows():
        m = fit(returns, factors, t, date, weeks)
        x = pd.Series({k: shock.get(k, 0.) for k in m.params.index})
        x["const"] = 0.
        mu = float(x @ m.params)
        se = np.sqrt(float(x @ m.cov_params() @ x) + m.mse_resid)
        lo, mid, hi = (100 * np.expm1(mu + k * se) for k in (-1.96, 0, 1.96))
        rows.append((t, u["name"], u.segment, u.europe, mid, lo, hi, m.rsquared))
    return pd.DataFrame(rows, columns=["ticker", "name", "segment", "europe",
                                       "move", "low", "high", "r2"]).set_index("ticker")


def event_study(returns, factors, date, horizon=1, weeks=104):
    """Observed move, move implied by the factors, and the gap (abnormal return), in %."""
    rows = []
    for t, u in UNIVERSE.iterrows():
        m = fit(returns, factors, t, date, weeks)
        cols = zone_factors(u.europe)
        after = factors.index[factors.index >= pd.Timestamp(date)][:horizon]
        if len(after) < horizon:
            raise ValueError("Not enough data after the crisis")
        obs = float(returns.loc[after, t].sum(min_count=horizon))
        exp = float((factors.loc[after, cols] @ m.params[cols]).sum() + horizon * m.params["const"])
        if returns.loc[after, t].isna().any() or factors.loc[after, cols].isna().any().any():
            raise ValueError(f"{t}: missing week after {date}")
        z = (obs - exp) / np.sqrt(horizon * m.mse_resid)
        rows.append((t, u["name"], u.segment, u.europe, 100 * np.expm1(obs),
                     100 * np.expm1(exp), 100 * (np.expm1(obs) - np.expm1(exp)), abs(z) > 1.96))
    return pd.DataFrame(rows, columns=["ticker", "name", "segment", "europe", "observed",
                                       "expected", "gap", "unusual"]).set_index("ticker")


def vif(factors, cols, date, weeks=104):
    """Redundancy between factors: 1 = none, above 5 = worrying."""
    c = window_before(factors[cols], date, weeks).dropna().corr().values
    return pd.Series(np.diag(np.linalg.inv(c)), index=cols)
