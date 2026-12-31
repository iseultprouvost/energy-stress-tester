"""Builds docs/index.html from results.txt (estimates only, no index values) and gas_eu.txt (monthly IMF gas price)."""
import json
import math
from datetime import date
from pathlib import Path
from data import CRISES, FACTORS, UNIVERSE
from model import zone_factors

ROOT = Path(__file__).parent


def read_results():
    """Format is described at the end of collect.js."""
    lines = (ROOT / "results.txt").read_text().splitlines()
    out, i, n = dict(sd={}, fit={}, ev={}), 0, len(UNIVERSE)
    for w in (52, 104, 156):
        out["sd"][w] = {k: int(v) / 1e4 for k, v in zip(FACTORS, lines[i].split()[1].split(","))}
        out["fit"][w] = []
        for x in lines[i + 1:i + 1 + n]:
            b, s, r2, v = x.split(";")
            b, v = [int(y) / 1e3 for y in b.split(",")], iter(v.split(","))
            V = [[0.] * len(b) for _ in b]
            for p in range(len(b)):
                for q in range(p, len(b)):
                    V[p][q] = V[q][p] = int(next(v)) / 1e6
            out["fit"][w].append(dict(b=b, s=int(s) / 1e7, r2=int(r2) / 100, v=V))
        i += 1 + n
    for w in (52, 104, 156):
        out["ev"][w] = {}
    for h in (1, 4):
        for w in (52, 104, 156):
            out["ev"][w][h] = [[[int(y.strip("*")) / 10 for y in c.split(",")] + [int("*" in c)] for c in x.split()]
                               for x in lines[i:i + len(CRISES)]]
            i += len(CRISES)
    assert i == len(lines)
    return out


def gas_section():
    """Monthly European gas price around the events. Shown apart: it does not enter the weekly model."""
    v = [float(x) for x in (ROOT / "gas_eu.txt").read_text().splitlines()[1].split()]
    n, top = len(v) - 1, 20 * math.ceil(max(v) * 1.1 / 20)
    X, Y = lambda i: 100 * i / n, lambda p: 100 * (1 - p / top)
    marks, rows = "", ""
    for k, c in enumerate(CRISES.itertuples(), 1):
        i = (c.date.year - 2019) * 12 + c.date.month - 1
        up = {5: 44, 9: 44, 10: 64}.get(k, 24)  # close neighbours sit on higher lines
        marks += f'<i style="left:{X(i):.1f}%"></i><b style="left:{X(i):.1f}%;top:-{up}px">{k}</b>'
        pc = lambda p: f"{p:.1f} ({(p / v[i - 1] - 1) * 100:+.0f}%)".replace("-", "−")
        rows += (f'<tr><td data-l="Event">{k}. {c.crisis}, {c.date.day} {c.date:%B %Y}</td><td data-l="Month before">{v[i - 1]:.1f}</td>'
                 f'<td data-l="Event month">{pc(v[i])}</td><td data-l="Month after">{pc(v[i + 1])}</td></tr>')
    grid = "".join(f'<u style="top:{Y(p):.0f}%"><span>{p}</span></u>' for p in range(0, top + 1, 20))
    years = "".join(f'<span style="left:{X(12 * y):.1f}%">{2019 + y}</span>' for y in range(n // 12 + 1))
    pts = " ".join(f"{X(i):.2f},{Y(p):.2f}" for i, p in enumerate(v))
    return (f'<div class="gas" role="img" aria-label="Monthly European gas price since 2019. It peaks at 70 dollars in August 2022.">{grid}'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none"><polyline points="{pts}"/></svg>{marks}<div>{years}</div></div>'
            f'<table class="dp"><thead><tr><th>Event</th><th>Month before</th><th>Event month</th><th>Month after</th></tr></thead><tbody>{rows}</tbody></table>')


if __name__ == "__main__":
    out = read_results() | dict(
        cols=[zone_factors(False), zone_factors(True)],
        stocks=[dict(name=u["name"], seg=u.segment, eu=bool(u.europe), id="NASDAQ" + t, co=u.listed) for t, u in UNIVERSE.iterrows()],
        crises=[dict(name=c.crisis, year=c.date.year, b1=c.brent_1w, b4=c.brent_4w) for c in CRISES.itertuples()])
    asof = json.loads((ROOT / "asof.json").read_text())
    day = lambda s: f"{date.fromisoformat(s).day} {date.fromisoformat(s):%B %Y}"
    brent = lambda t: f"{100 * (1.1 ** out['fit'][104][list(UNIVERSE.index).index(t)]['b'][1] - 1):+.1f}%".replace("-", "−")
    html = (ROOT / "template.html").read_text(encoding="utf-8").replace("<!--GAS-->", gas_section()).replace("/*DATA*/", json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    for token, text in {"DATA": day(asof["data"]), "RETRIEVED": day(asof["retrieved"]), "BEU": brent("NQEU60T"), "BUS": brent("NQUSB60T")}.items():
        html = html.replace(f"<!--{token}-->", text)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(html, encoding="utf-8")
    print("docs/index.html", len(html) // 1024, "KB")
