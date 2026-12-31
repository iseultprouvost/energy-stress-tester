# Energy Geopolitics Stress Tester

Estimates how oil, gas, rate and dollar shocks reach 19 energy sector indices, then compares
those estimates with ten geopolitical events from 2019 to 2026.

**All market data is real**: Nasdaq sector indices, Brent, US gas, the US rate and the dollar from FRED,
and the euro-area rate from the ECB. Import dependency from Eurostat; UK gas price, used as a check, from the ONS. Weekly, since August 2016. Monthly EU gas price from the IMF via FRED (`gas_eu.txt`), shown for context only.

    pip install -r requirements.txt
    pytest
    FRED_API_KEY=... python update.py
    python build_site.py

| File | Role |
|---|---|
| `data.py` | 19 indices, 10 events, simulator for the tests |
| `model.py` | Reference model in Python: regression, stress test, event study |
| `engine.js`, `collect.js` | The same model in JavaScript, run inside the FRED page |
| `results.txt` | Estimates only, no prices |
| `template.html`, `build_site.py` | Static web page |
| `update.py`, `.github/workflows/update.yml` | Weekly update: new data, new estimates, new page. Past events do not change |
| `tests/` | Checks that no future data enters an estimate and that both versions of the model agree |

Nasdaq indices are copyrighted. FRED allows personal, educational and non-commercial use; anything else
needs permission from Nasdaq.

The code was written by Claude, supervised by Iseult Prouvost, and criticised by ChatGPT, Gemini, Mistral and Perplexity.
This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.
