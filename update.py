"""Weekly update: downloads the data, re-estimates the sensitivities, writes estimates only.

The index values are used in memory and never written. The ten past events in results.txt are not touched.
Needs a free FRED API key in the environment variable FRED_API_KEY.
This product uses the FRED API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.
"""
import csv, io, json, os, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
import pandas as pd
from data import FACTORS, UNIVERSE, to_changes
from model import fit, zone_factors

ROOT = Path(__file__).parent
FRED = {"MARKET": "NASDAQNQGIT", "BRENT": "DCOILBRENTEU", "GAS_US": "DHHNGSP", "RATE_US": "DGS10", "USD": "DTWEXBGS",
        **{t: "NASDAQ" + t for t in UNIVERSE.index}}
ECB = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y?format=csvdata&startPeriod=2016-08-01"
WINDOWS, N_FIT = (52, 104, 156), 3 * (1 + len(UNIVERSE))


def download(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read().decode()
        except (urllib.error.URLError, TimeoutError) as e:
            code = getattr(e, "code", type(e).__name__)
            if attempt == 2:  # the address contains the key, so it is never printed
                raise SystemExit(f"Download failed ({code}). If the code is 400, check the FRED key.") from None
            time.sleep(10)


def fred(series, start):
    q = urllib.parse.urlencode(dict(series_id=series, api_key=os.environ["FRED_API_KEY"], file_type="json", observation_start=start))
    obs = json.loads(download(f"https://api.stlouisfed.org/fred/series/observations?{q}"))["observations"]
    time.sleep(.6)
    return pd.Series({pd.Timestamp(o["date"]): float(o["value"]) for o in obs if o["value"] not in (".", "")})


def ecb():
    return pd.Series({pd.Timestamp(r["TIME_PERIOD"]): float(r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(download(ECB)))})


def last_full_week(levels):
    """Last Friday for which every series is already published."""
    end = min(levels[c].last_valid_index() for c in levels)
    return end - pd.Timedelta(days=(end.weekday() - 4) % 7)


def rnd(x):
    return int(np.floor(x + .5))  # same rounding as JavaScript


def estimates(levels, last):
    """The first 60 lines of results.txt, in the format of collect.js."""
    c = to_changes(levels.loc[:last])
    out, after = [], last + pd.Timedelta(days=7)
    for w in WINDOWS:
        out.append(f"S{w} " + ",".join(str(rnd(1e4 * c[k].iloc[-w:].std())) for k in FACTORS))
        for t, u in UNIVERSE.iterrows():
            m, k = fit(c, c, t, after, w), zone_factors(u.europe)
            v = m.cov_params().loc[k, k].values
            out.append(";".join([",".join(str(rnd(1e3 * b)) for b in m.params[k]), str(rnd(1e7 * m.mse_resid)), str(rnd(100 * m.rsquared)),
                                 ",".join(str(rnd(1e6 * v[i, j])) for i in range(len(k)) for j in range(i, len(k)))]))
    return out


def main():
    levels = pd.DataFrame({**{k: fred(s, "2016-08-01") for k, s in FRED.items()}, "RATE_EU": ecb()}).sort_index()
    last, today = last_full_week(levels), pd.Timestamp.today().normalize()
    if (today - last).days > 35:
        raise SystemExit(f"Data stops on {last:%d %B %Y}: a series may have been discontinued. The site keeps its last version.")
    path = ROOT / "results.txt"
    new = estimates(levels, last) + path.read_text().splitlines()[N_FIT:]
    path.write_text("\n".join(new) + "\n")
    gas = fred("PNGASEUUSDM", "2019-01-01")
    if gas.index[0] != pd.Timestamp("2019-01-01") or len(gas) != len(pd.period_range(gas.index[0], gas.index[-1], freq="M")):
        raise SystemExit("The gas series has a missing month. The site keeps its last version.")
    (ROOT / "gas_eu.txt").write_text("# IMF, Global price of Natural gas, EU (PNGASEUUSDM), via FRED\n" + " ".join(f"{x:.2f}" for x in gas) + "\n")
    (ROOT / "asof.json").write_text(json.dumps(dict(data=f"{last:%Y-%m-%d}", retrieved=f"{today:%Y-%m-%d}")))
    print(f"Estimates updated with data to {last:%d %B %Y}")


if __name__ == "__main__":
    main()
