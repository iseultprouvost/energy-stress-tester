"""Universe, geopolitical events and a simulator used only to test the code."""
import numpy as np
import pandas as pd

RATES = ["RATE_EU", "RATE_US"]
FACTORS = ["MARKET", "BRENT", "GAS_US", "RATE_EU", "RATE_US", "USD"]
O, C, U, N = "Oil and gas", "Clean energy", "Utilities", "Power grids"
# Nasdaq total or gross return indices. FRED series id = "NASDAQ" + code.
# "listed": companies of the first 21-stock list with the same country and activity.
UNIVERSE = pd.DataFrame([
    ("NQEU60T", "European oil and gas", O, True, ""),
    ("NQFR60T", "French oil and gas", O, True, "TotalEnergies"),
    ("NQGB60T", "UK oil and gas", O, True, "Shell"),
    ("NQNO60T", "Norwegian oil and gas", O, True, "Equinor"),
    ("NQEU65T", "European utilities", U, True, ""),
    ("NQFR65T", "French utilities", U, True, "Engie"),
    ("NQIT65T", "Italian utilities", U, True, "Enel, Terna, Snam"),
    ("NQES65T", "Spanish utilities", U, True, "Iberdrola"),
    ("CX65GI", "Danish utilities", U, True, "Ørsted"),
    ("CX601020GI", "Danish alternative energy", C, True, "Vestas"),
    ("NQUSB60T", "US oil and gas", O, False, "ExxonMobil, Cheniere, Valero"),
    ("NQUSB60101030T", "US oil services", O, False, "SLB"),
    ("NQASPA60T", "Asia-Pacific oil and gas", O, False, ""),
    ("NQMEA60T", "Middle East and Africa oil and gas", O, False, ""),
    ("NQUSB65T", "US utilities", U, False, ""),
    ("NQUSB601020T", "US alternative energy", C, False, "First Solar"),
    ("GWETR", "Global wind", C, False, "EDP Renováveis, RWE"),
    ("CEXX", "US-listed clean energy", C, False, ""),
    ("QGDX", "Smart power grids", N, False, "Prysmian"),
], columns=["code", "name", "segment", "europe", "listed"]).set_index("code")

# Brent moves: spot price, 5 and 20 trading days after the last price before the event (FRED, DCOILBRENTEU)
CRISES = pd.DataFrame([
    ("Abqaiq attack", "2019-09-16", "Oil", 6.5, -1.1),
    ("OPEC+ collapse, then Covid", "2020-03-09", "Oil", -29.3, -46.6),
    ("Invasion of Ukraine", "2022-02-24", "Gas and oil", 19.8, 28.4),
    ("Inflation Reduction Act deal", "2022-07-28", "Renewables policy", -7.1, -8.9),
    ("Nord Stream 1 shutdown", "2022-09-05", "European gas", -1.5, -2.6),
    ("Trump election", "2024-11-06", "Renewables policy", -5.7, -2.8),
    ("Israeli strikes on Iran", "2025-06-13", "Oil", 13.5, -0.6),
    ("US raid on Venezuela", "2026-01-05", "Oil", 5.1, 16.6),
    ("Iran war and Hormuz blockade", "2026-03-02", "Oil and LNG", 34.2, 70.3),
    ("US-Iran truce", "2026-04-08", "Easing: oil and LNG", -14.1, -25.0),
], columns=["crisis", "date", "type", "brent_1w", "brent_4w"])
CRISES["date"] = pd.to_datetime(CRISES["date"])


def to_changes(levels: pd.DataFrame) -> pd.DataFrame:
    """Weekly log returns; changes in percentage points for the two rates."""
    levels = levels.sort_index().resample("W-FRI").last()
    out = pd.DataFrame(index=levels.index)
    for c in levels:
        out[c] = levels[c].diff() if c in RATES else np.log(levels[c]).diff()
    return out.iloc[1:]


def simulate(seed: int = 7):
    """Invented data with known sensitivities, for the tests only."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2016-08-05", "2026-12-18", freq="W-FRI")
    f = pd.DataFrame({k: rng.normal(0, s, len(idx)) for k, s in zip(FACTORS, [.02, .045, .08, .09, .09, .009])}, index=idx)
    oil = {O: .30, C: 0., U: 0., N: 0.}
    return pd.DataFrame({t: .9 * f.MARKET + oil[u.segment] * f.BRENT + rng.normal(0, .03, len(idx))
                         for t, u in UNIVERSE.iterrows()}), f
