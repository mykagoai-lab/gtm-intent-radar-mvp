# GTM Intent Radar — Live ATS Buying Signals (Greenhouse, Lever & Ashby)

Turn live **Greenhouse, Lever, and Ashby** job boards into structured **B2B buying intent signals**, **100+ tech stack triggers**, **salary bands**, **daily posting deltas**, and **Clay / n8n / Slack-ready outreach briefs** — with zero sales calls, zero monthly lock-ins, and 100% official public ATS APIs.

> **Try the free live browser demo (no signup required):** [https://gtm-intent-radar-mvp.mykagoai.workers.dev](https://gtm-intent-radar-mvp.mykagoai.workers.dev)

---

## Why B2B Sales, RevOps & GTM Teams Use This Actor

Most hiring-intent platforms lock pricing behind $49–$799/mo subscriptions, credit burn traps, or enterprise sales calls. **GTM Intent Radar** queries official public ATS APIs directly in real time and enriches every role into an actionable outbound signal.

| Feature | GTM Intent Radar (This Actor) | TheirStack / PredictLeads | Enterprise DBs (ZoomInfo) |
| :--- | :--- | :--- | :--- |
| **Data Source** | Official public Greenhouse, Lever & Ashby APIs | Aggregated crawlers (rate-limited) | Sales-gated contact DB |
| **Pricing Model** | **Pay-Per-Event (`$0.01` / signal, $10 / 1k)** | $19–$799/mo subscriptions & credits | $3,000–$15,000+/yr annual lock-in |
| **Tech Stack Detection** | **100+ B2B / AI / Cloud / GTM / Security keywords** | Credit-gated filters | Limited hiring context |
| **Daily Delta Tracking** | Built-in (`is_new_posting: true/false`) | Higher-tier plan required | Enterprise add-on |
| **Outreach Briefs** | **Auto-generated per role** (`account_outreach_brief`) | Raw job records only | Manual SDR research |
| **Clay / n8n / MCP Ready** | Native JSON, Webhook & Apify MCP compatible | Complex API pagination | Heavy CRM setup |

---

## Key Capabilities

* **Multi-ATS Coverage (Auto-Detect):** Supports **Greenhouse**, **Lever**, and **Ashby** public job boards. Just pass company domains (`stripe.com`, `figma.com`, `linear.app`, `notion.so`) or ATS slugs.
* **100+ Tech Stack & Buying Trigger Extraction:** Automatically flags high-budget signals across `AI_ML` (LangChain, LLM, RAG, OpenAI, PyTorch), `DATA_STACK` (Snowflake, Databricks, dbt, Kafka), `CLOUD_INFRA` (AWS, GCP, Kubernetes, Terraform, Datadog), `SECURITY` (SOC 2, ISO 27001, FedRAMP, Vanta), and `GTM_REVOPS` (Salesforce, HubSpot, Gong, Clay, RevOps).
* **Transparent Salary Extraction:** Extracts exact compensation from job postings (`salary_source: "POSTING_EXACT"`) and optionally supplements missing postings with clearly labeled US role benchmarks (`salary_source: "ROLE_BENCHMARK_EST"`).
* **Account Intent Score (0–100) & Outreach Brief:** Ranks every role into `HOT`, `WARM`, or `MONITOR` tiers and writes a concise pitch angle referencing the verified `source_url`.
* **Daily Delta & Webhook Push:** Tracks previously seen job UIDs so scheduled runs flag brand-new openings (`is_new_posting: true`) and can push directly to **Clay**, **n8n**, **Make**, or **Slack**.

---

## Input Example

```json
{
  "companies": [
    "stripe.com",
    "figma.com",
    "vercel.com",
    "linear.app",
    "notion.so"
  ],
  "planTier": "APIFY_PPE",
  "maxJobsPerCompany": 15,
  "minIntentScore": 50,
  "keywordFilter": [],
  "enableSalaryBenchmark": true,
  "webhookUrl": ""
}
```

---

## Output Example (Dataset Item)

```json
{
  "job_uid": "9a7f3c1e8b4d201a",
  "company_name": "Stripe",
  "company_domain": "stripe.com",
  "ats_source": "greenhouse",
  "job_title": "Account Executive, AI Sales",
  "location": "San Francisco, CA",
  "posted_at": "2026-12-01",
  "source_url": "https://stripe.com/jobs/search?gh_jid=6110844",
  "tech_signals": ["langchain_llm", "revops_gtm", "payments_fintech"],
  "tech_categories": ["AI_ML", "GTM_REVOPS", "FINTECH_ERP"],
  "salary_range": "$140,000 - $240,000 OTE (US Est.)",
  "salary_source": "ROLE_BENCHMARK_EST",
  "active_buying_triggers": ["AI_BUDGET_EXPANSION", "OUTBOUND_SCALE_UP"],
  "account_intent_score": 81,
  "intent_tier": "HOT",
  "is_new_posting": true,
  "account_outreach_brief": "Stripe (stripe.com) is actively hiring 'Account Executive, AI Sales' via Greenhouse (Intent 81/100 [HOT]). Detected stack: [langchain_llm, revops_gtm, payments_fintech]. Triggers: ['AI_BUDGET_EXPANSION', 'OUTBOUND_SCALE_UP']."
}
```

---

## Connect to Clay, n8n, Make & AI Agents (MCP)

1. **Clay Table Enrichment:** Use Clay's built-in **Apify Integration** -> select `clearbenchlab/gtm-intent-radar-ats-signals` -> map your `Company Domain` column to `companies` -> pull `account_intent_score`, `tech_signals`, and `account_outreach_brief` straight into your outbound sequence.
2. **n8n / Make / Slack Automation:** Paste your incoming webhook URL into the `webhookUrl` input field and schedule this Actor daily on Apify to receive fresh `HOT` hiring alerts automatically.
3. **AI Agents & MCP:** Call this Actor directly from Claude, Cursor, or custom AI agents via the **Apify MCP Server** to research target accounts before every sales call.

---

## Pricing (Pay-Per-Event)

* **Actor Start:** `$0.005` per run (first 5 seconds of platform compute waived)
* **GTM Intent Signal (`apify-default-dataset-item`):** `$0.01` per enriched job signal (**$10 per 1,000 signals**)
* No monthly commitment. You can cap maximum spend per run directly in Apify Console.

---

## Legal & Data Compliance

This Actor exclusively queries **publicly accessible official ATS endpoints** (`boards-api.greenhouse.io`, `api.lever.co`, `api.ashbyhq.com`) with built-in exponential backoff. It collects **only public corporate B2B hiring metadata** (company, role title, tech stack, public job URL) and **zero personal applicant or recruiter PII**.
