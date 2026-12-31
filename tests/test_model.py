import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import numpy as np, pandas as pd, pytest
from data import CRISES, FACTORS, UNIVERSE, simulate, to_changes
from model import event_study, fit, stress, vif, window_before, zone_factors

R, F = simulate()

def test_universe():
    assert len(UNIVERSE) == 19 and UNIVERSE.europe.sum() == 10 and len(CRISES) == 10 and CRISES.date.is_monotonic_increasing

@pytest.mark.parametrize("weeks", [52, 104, 156])
def test_no_future_data(weeks):
    """Destroying everything from the crisis onward must not change the estimate."""
    for d in CRISES.date:
        r, f = R.copy(), F.copy()
        r.loc[r.index >= d] = 99.; f.loc[f.index >= d] = -99.
        a, b = fit(R, F, "NQEU60T", d, weeks).params, fit(r, f, "NQEU60T", d, weeks).params
        assert np.allclose(a, b)
        assert window_before(F, d, weeks).index.max() < d

def test_recovers_known_sensitivity():
    m = fit(R, F, "NQUSB60T", "2026-12-25", 500)
    assert abs(m.params["BRENT"] - .30) < .1

def test_zero_shock_gives_zero():
    assert np.allclose(stress(R, F, {}, CRISES.date.iloc[-1]).move, 0)

def test_zone():
    assert "RATE_EU" in zone_factors(True) and "RATE_US" in zone_factors(False)

def test_event_gap_adds_up():
    e = event_study(R, F, CRISES.date.iloc[2], 4)
    assert np.allclose(e.observed - e.expected, e.gap)

def test_vif_flags_duplicates():
    f = F.copy(); f["USD"] = f.BRENT + 1e-3 * f.USD
    assert vif(f, zone_factors(True), "2024-01-05").max() > 5 > vif(F, zone_factors(True), "2024-01-05").max()

def test_rates_in_points():
    i = pd.date_range("2020-01-03", periods=2, freq="W-FRI")
    c = to_changes(pd.DataFrame({"RATE_EU": [-.5, -.25], "BRENT": [50., 55.]}, index=i))
    assert np.isclose(c.RATE_EU.iloc[0], .25) and np.isclose(c.BRENT.iloc[0], np.log(1.1))

def test_javascript_matches_python(tmp_path):
    """engine.js, which runs on the real data, must agree with statsmodels."""
    import json, shutil, subprocess
    if not shutil.which("node"):
        pytest.skip("node not installed")
    root = pathlib.Path(__file__).parents[1]
    lv = {k: s.cumsum() if k in ("RATE_EU", "RATE_US") else 100 * np.exp(s.cumsum()) for k, s in {**F, **R}.items()}
    (tmp_path / "s.json").write_text(json.dumps({k: [[str(d.date()), v] for d, v in s.items()] for k, s in lv.items()}))
    for code, eu in (("NQEU60T", True), ("NQUSB60T", False)):
        js = f"""const E=require('{root}/engine.js'),D=E.changes(require('{tmp_path}/s.json'),'2026-12-18'),c={json.dumps(zone_factors(eu))};
        const m=E.fit(D,'{code}',c,'2022-02-24',104);console.log(JSON.stringify([...m.b,m.s,...m.V.flat(),...E.event(D,'{code}',c,'2022-02-24',4,104)]))"""
        got = json.loads(subprocess.check_output(["node", "-e", js]))
        m, e = fit(R, F, code, "2022-02-24"), event_study(R, F, "2022-02-24", 4).loc[code]
        assert np.allclose(got, [*m.params, m.mse_resid, *m.cov_params().values.ravel(), e.observed, e.expected, float(e.unusual)])

def test_javascript_matches_python_on_messy_daily_data(tmp_path):
    """Weekends, holidays, empty values and a whole missing market week: both versions must agree."""
    import json, shutil, subprocess
    if not shutil.which("node"):
        pytest.skip("node not installed")
    root, rng = pathlib.Path(__file__).parents[1], np.random.default_rng(3)
    days = pd.bdate_range("2019-01-01", "2022-06-30")
    cols = ["NQEU60T", *zone_factors(True)]
    lv = pd.DataFrame({k: rng.normal(0, .01, len(days)).cumsum() for k in cols}, index=days)
    lv = lv.where(rng.random(lv.shape) > .08)
    lv.loc["2021-03-08":"2021-03-12", "MARKET"] = np.nan
    lv.loc["2020-12-28":"2021-01-01", "BRENT"] = np.nan
    for k in cols:
        if k != "RATE_EU":
            lv[k] = 100 * np.exp(lv[k])
    c = to_changes(lv)
    (tmp_path / "s.json").write_text(json.dumps({k: [[str(d.date()), None if pd.isna(v) else v] for d, v in s.items()] for k, s in lv.items()}))
    js = f"""const E=require('{root}/engine.js'),D=E.changes(require('{tmp_path}/s.json'),'2022-07-01'),c={json.dumps(zone_factors(True))};
    const m=E.fit(D,'NQEU60T',c,'2022-02-24',104);console.log(JSON.stringify([...m.b,m.s,...m.V.flat()]))"""
    got = json.loads(subprocess.check_output(["node", "-e", js]))
    m = fit(c[["NQEU60T"]], c[zone_factors(True)], "NQEU60T", "2022-02-24")
    assert np.allclose(got, [*m.params, m.mse_resid, *m.cov_params().values.ravel()])

def test_missing_week_after_event_is_refused():
    f = F.copy(); f.loc[f.index[f.index >= "2022-02-24"][0], "BRENT"] = np.nan
    with pytest.raises(ValueError, match="missing week"):
        event_study(R, f, "2022-02-24")

def test_results_file():
    from build_site import read_results
    r = read_results()
    assert all(len(r["fit"][w]) == 19 and len(r["ev"][w][h]) == 10 for w in (52, 104, 156) for h in (1, 4))


def test_weekly_update_matches_javascript(tmp_path):
    """update.py must write the same lines as the JavaScript version did."""
    import json, shutil, subprocess
    from update import estimates, last_full_week
    if not shutil.which("node"):
        pytest.skip("node not installed")
    root = pathlib.Path(__file__).parents[1]
    lv = pd.DataFrame({k: s.cumsum() if k in ("RATE_EU", "RATE_US") else 100 * np.exp(s.cumsum()) for k, s in {**F, **R}.items()})
    assert last_full_week(lv) == pd.Timestamp("2026-12-18")
    short = lv.copy(); short.loc["2026-12-18", "BRENT"] = np.nan
    assert last_full_week(short) == pd.Timestamp("2026-12-11")
    (tmp_path / "s.json").write_text(json.dumps({k: [[str(d.date()), v] for d, v in s.items()] for k, s in lv.items()}))
    eu = {t: bool(u.europe) for t, u in UNIVERSE.iterrows()}
    js = f"""const E=require('{root}/engine.js'),D=E.changes(require('{tmp_path}/s.json'),'2026-12-18'),U={json.dumps(eu)},K=Object.keys(U),L=[];
    const FC=e=>e?{json.dumps(zone_factors(True))}:{json.dumps(zone_factors(False))};
    for(const w of [52,104,156]){{L.push('S'+w+' '+{json.dumps(FACTORS)}.map(k=>{{const v=D.wk.slice(-w).map(t=>D.C[k][t]),m=v.reduce((x,y)=>x+y)/v.length;return Math.round(1e4*Math.sqrt(v.reduce((s,x)=>s+(x-m)**2,0)/(v.length-1)))}}).join(','));
    for(const k of K){{const m=E.fit(D,k,FC(U[k]),'2026-12-25',w),V=m.V.slice(1).map(r=>r.slice(1));L.push([m.b.slice(1).map(x=>Math.round(x*1e3)).join(','),Math.round(m.s*1e7),Math.round(m.r2*100),V.flatMap((r,i)=>r.slice(i)).map(x=>Math.round(x*1e6)).join(',')].join(';'))}}}}
    console.log(L.join('\\n'))"""
    assert subprocess.check_output(["node", "-e", js], text=True).replace("-0", "0").split() == "\n".join(estimates(lv, pd.Timestamp("2026-12-18"))).split()
