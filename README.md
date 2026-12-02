# GTM Intent Radar & Enrichment Suite (B1 Production MVP)

Official public ATS buying-signal engine (`Greenhouse` + `Lever` + `Ashby`) running on `$0` serverless infrastructure (Apify Store PPE + GitHub Actions + Cloudflare Pages).

## Quick Start (Windows CMD)
```bat
pip install requests
python tests\smoke_test.py
python src\main.py --tier PRO --dry-run
```

## Deploy to Apify Store (Pay-Per-Event)
```bat
npm install -g apify-cli
apify login
apify push
```

## Deploy Static Frontend ($0 Cloudflare Pages)
Upload the `web/` folder directly to Cloudflare Pages (`index.html`).
