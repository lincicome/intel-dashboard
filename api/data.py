from http.server import BaseHTTPRequestHandler
import json
import yfinance as yf
from datetime import datetime, date
import pandas as pd

# ── Baseline constants (Aug 6 2025, pre-rumor) ──────────────────────────────
BASELINE_DATE      = "2025-08-06"
BASELINE_INTC      = 19.25          # INTC close Aug 6, pre-Cotton/Trump event
BASELINE_SOXX      = 5550.0         # SOX ex-Intel baseline (estimated)
SHARES_OUT         = 4_880_000_000  # ~4.88B diluted shares (roughly constant)

# SOXX is the iShares ETF that tracks SOX; Intel weight in SOXX today ~6.09%
# At baseline (Aug 2025) Intel was much smaller; we use ~3% as baseline weight
INTC_WEIGHT_SOXX_NOW      = 0.0609
INTC_WEIGHT_SOXX_BASELINE = 0.0300

# Key political events to annotate on the chart
EVENTS = [
    {"date": "2025-08-06", "label": "Cotton letter\n+ Trump resignation\ndemand", "side": "below"},
    {"date": "2025-08-11", "label": "Tan–Trump\nWhite House\nmeeting", "side": "above"},
    {"date": "2025-08-14", "label": "Equity stake\nrumors (Bloomberg)", "side": "below"},
    {"date": "2025-08-22", "label": "Govt 10% stake\nannounced\n@ $20.47", "side": "above"},
    {"date": "2025-08-19", "label": "SoftBank\n$2B investment", "side": "below"},
    {"date": "2025-10-01", "label": "Nvidia\n$5B investment", "side": "above"},
    {"date": "2026-06-18", "label": "Trump announces\nApple–Intel\nchip deal", "side": "above"},
]


def compute_series(intc_hist: pd.DataFrame, soxx_hist: pd.DataFrame) -> list:
    """
    For each trading day since baseline:
      - actual_price: INTC close
      - actual_mktcap_B: actual market cap in $B
      - counterfactual_price: what INTC would trade at if it had merely
        tracked SOX ex-Intel from the baseline
      - counterfactual_mktcap_B: counterfactual market cap in $B
      - political_premium_B: the gap, in $B
    """
    # Align on common dates
    intc = intc_hist[["Close"]].rename(columns={"Close": "intc"})
    soxx = soxx_hist[["Close"]].rename(columns={"Close": "soxx"})
    df = intc.join(soxx, how="inner").dropna()

    # Filter from baseline onwards
    df = df[df.index >= pd.Timestamp(BASELINE_DATE)]
    if df.empty:
        return []

    # SOX ex-Intel daily return series
    # SOXX_t = w_intc * INTC_t + (1-w_intc) * SOX_ex_Intel_t  (simplified)
    # We interpolate weight linearly from baseline to today
    n = len(df)
    weights = [
        INTC_WEIGHT_SOXX_BASELINE + i * (INTC_WEIGHT_SOXX_NOW - INTC_WEIGHT_SOXX_BASELINE) / max(n - 1, 1)
        for i in range(n)
    ]

    rows = []
    for i, (ts, row) in enumerate(df.iterrows()):
        w = weights[i]
        # Estimate SOX ex-Intel index level:
        # SOXX close ≈ w*INTC + (1-w)*SOX_ex_Intel  → SOX_ex_Intel ≈ (SOXX - w*INTC) / (1-w)
        # But SOXX is an ETF in dollars, not the raw SOX index. We use it as a
        # proportional proxy: track its % return from baseline.
        soxx_return = row["soxx"] / soxx_hist.loc[df.index[0], "Close"]
        # Back out Intel's contribution to SOXX return
        intc_return_vs_baseline = row["intc"] / BASELINE_INTC
        # SOX ex-Intel return = (total_soxx_return - w*intc_return) / (1-w)
        sox_ex_intel_return = (soxx_return - w * intc_return_vs_baseline) / (1 - w)

        counterfactual_price = round(BASELINE_INTC * sox_ex_intel_return, 2)
        actual_price         = round(float(row["intc"]), 2)
        actual_mktcap        = round(actual_price * SHARES_OUT / 1e9, 1)
        cf_mktcap            = round(counterfactual_price * SHARES_OUT / 1e9, 1)
        political_premium    = round(actual_mktcap - cf_mktcap, 1)

        rows.append({
            "date":                   ts.strftime("%Y-%m-%d"),
            "actual_price":           float(actual_price),
            "counterfactual_price":   float(counterfactual_price),
            "actual_mktcap_B":        float(actual_mktcap),
            "counterfactual_mktcap_B": float(cf_mktcap),
            "political_premium_B":    float(political_premium),
        })

    return rows


class handler(BaseHTTPRequestHandler):

    def do_GET(self):
        try:
            # Download ~11 months of data (Aug 2025 → today)
            tickers = yf.download(
                ["INTC", "SOXX"],
                start="2025-08-04",
                end=datetime.today().strftime("%Y-%m-%d"),
                auto_adjust=True,
                progress=False,
            )

            intc_hist = tickers["Close"][["INTC"]].rename(columns={"INTC": "Close"})
            soxx_hist = tickers["Close"][["SOXX"]].rename(columns={"SOXX": "Close"})

            series = compute_series(intc_hist, soxx_hist)

            latest = series[-1] if series else {}
            payload = {
                "series":     series,
                "events":     EVENTS,
                "latest":     latest,
                "baseline":   {
                    "date":       BASELINE_DATE,
                    "intc_price": BASELINE_INTC,
                    "shares_out": SHARES_OUT,
                },
                "updated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            }

            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        except Exception as e:
            err = json.dumps({"error": str(e)}).encode()
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(err)

    def log_message(self, *args):
        pass  # suppress access logs
