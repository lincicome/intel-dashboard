# Intel Political Premium Tracker

A live dashboard tracking the gap between Intel's actual market capitalization
and a counterfactual "what if it had just tracked the semiconductor sector"
baseline — i.e., the estimated dollar value of politically-driven capital
misallocation since the U.S. government took a 10% equity stake in August 2025.

Built for Cato Institute / Capitolism newsletter.

---

## Methodology

**Baseline date:** August 6, 2025 — the last trading day before Sen. Tom
Cotton's letter to Intel's board and Trump's resignation demand for CEO Lip-Bu
Tan. INTC closed at ~$19.25 that day, before any political event chain was
priced in.

**Counterfactual:** What INTC would trade at today if it had merely matched
the return of the SOX ex-Intel index (the PHLX Semiconductor Index with
Intel's contribution stripped out). Approximated by taking the SOXX ETF daily
return and backing out Intel's daily contribution using an interpolated weight
(~3% at baseline when INTC was depressed → ~6.1% today).

**Political premium** = (actual price − counterfactual price) × ~4.88B
diluted shares, expressed in $B of market cap.

---

## Deployment (Vercel — free tier)

### Prerequisites
- [Node.js](https://nodejs.org/) (for the Vercel CLI)
- A free [Vercel account](https://vercel.com/signup)
- A free [GitHub account](https://github.com)

### Steps

1. **Push to GitHub**
   ```bash
   git init
   git add .
   git commit -m "initial"
   gh repo create intel-dashboard --public --push
   ```
   (or create a repo manually at github.com and push)

2. **Install Vercel CLI**
   ```bash
   npm i -g vercel
   ```

3. **Deploy**
   ```bash
   vercel
   ```
   Follow the prompts. Select "No" to overriding settings (vercel.json handles it).
   Vercel will give you a URL like `https://intel-dashboard-xyz.vercel.app`.

4. **Auto-deploy on push**
   After the first deploy, every `git push` to `main` auto-redeploys.

### Environment
No API keys required. Data comes from Yahoo Finance via `yfinance` (free,
unofficial API). The serverless function runs on Vercel's Python runtime.

---

## Local development

```bash
# Install Python deps
pip install yfinance pandas

# Run the API function directly (for testing)
python -c "
import api.data as d
import json
# The handler class is for Vercel; to test the logic:
import yfinance as yf, pandas as pd
tickers = yf.download(['INTC','SOXX'], start='2025-08-04', auto_adjust=True, progress=False)
intc = tickers['Close'][['INTC']].rename(columns={'INTC':'Close'})
soxx = tickers['Close'][['SOXX']].rename(columns={'SOXX':'Close'})
series = d.compute_series(intc, soxx)
print(json.dumps(series[-3:], indent=2))
"

# Serve the frontend
cd public && python -m http.server 3000
# Then visit http://localhost:3000
# Note: /api/data won't work locally without Vercel CLI running.
# Use: vercel dev  (to run the full stack locally)
```

---

## Updating the event log

Edit `api/data.py` → the `EVENTS` list near the top.
Edit `public/index.html` → the `eventDefs` array in the `<script>` block.
Both need updating when a new political event occurs.

## Updating baseline constants

If Intel does a stock split or share count changes materially, update:
- `SHARES_OUT` in `api/data.py`
- `BASELINE_INTC` if you ever want to shift the baseline date

---

## Files

```
intel-dashboard/
├── vercel.json          # Routing + cache headers
├── requirements.txt     # Python deps for serverless function
├── api/
│   └── data.py          # Serverless function: fetches INTC+SOXX, computes series
└── public/
    └── index.html       # Single-page dashboard (Chart.js)
```
