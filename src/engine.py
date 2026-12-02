#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
src/engine.py — B1 GTM Intent Radar & Enrichment Suite (Production MVP v1.0)
융합 구조:
  - [b2b_intent_radar_v1] 공식 공개 ATS API 직결 (Greenhouse / Lever / Ashby) + 429 지수 백오프 방어
  - [clearbenchlab]       Zero-LLM 100+ 기술스택 정밀 파서 + 다중포맷 급여 추출 + 투명 벤치마크 보완 + 아웃리치 브리프
  - [apify_actor_bundle]  일간 Delta 변화 추적 + Free/Pro Paywall 게이트 + Clay/n8n/Slack 웹훅 페이로드
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:
    requests = None  # type: ignore

USER_AGENT = "GTMIntentRadar/1.0 (+official-public-ats-api)"

# RT-3 대응: 기술 스택 탐지 사전 확장 (기존 8종 -> 26개 클러스터 / 100+ B2B·AI·Cloud·GTM 스택)
TECH_SIGNAL_PATTERNS: Dict[str, Tuple[str, str]] = {
    "langchain_llm": (r"\b(?:langchain|langgraph|llamaindex|llm|llms|rag|openai|anthropic|claude|gpt-?4|gemini|generative ai|gen\s?ai|ai agent|mcp)\b", "AI_ML"),
    "pytorch_ml": (r"\b(?:pytorch|tensorflow|scikit-learn|hugging\s?face|fine-?tuning|mlops|machine learning|deep learning|vector db|pinecone|weaviate)\b", "AI_ML"),
    "snowflake": (r"\bsnowflake\b", "DATA_STACK"),
    "databricks": (r"\bdatabricks\b|\bspark\b|\bpyspark\b", "DATA_STACK"),
    "dbt_airflow": (r"\bdbt\b|\bairflow\b|\bdagster\b|\bfivetran\b|\bairbyte\b|\bbigquery\b|\bredshift\b", "DATA_STACK"),
    "kafka_streaming": (r"\bkafka\b|\bflink\b|\bkinesis\b|\bconfluent\b", "DATA_STACK"),
    "sql_analytics": (r"\b(?:sql|postgresql|postgres|mysql|clickhouse|looker|tableau|power\s?bi|amplitude|mixpanel|posthog)\b", "DATA_STACK"),
    "aws": (r"\baws\b|amazon web services|\bec2\b|\bs3\b|\blambda\b|\beks\b", "CLOUD_INFRA"),
    "gcp": (r"\bgcp\b|google cloud|\bgke\b|\bvertex ai\b", "CLOUD_INFRA"),
    "azure": (r"\bazure\b|microsoft azure", "CLOUD_INFRA"),
    "kubernetes_docker": (r"\b(?:kubernetes|k8s|docker|helm|istio|envoy|container)\b", "CLOUD_INFRA"),
    "terraform_iac": (r"\b(?:terraform|pulumi|cloudformation|ansible|github actions|ci/cd|devops|sre)\b", "CLOUD_INFRA"),
    "datadog_observability": (r"\b(?:datadog|grafana|prometheus|opentelemetry|sentry|new relic|splunk|pagerduty)\b", "CLOUD_INFRA"),
    "cloudflare_edge": (r"\b(?:cloudflare|fastly|vercel|netlify|cdn|edge workers)\b", "CLOUD_INFRA"),
    "python": (r"\bpython\b|\bfastapi\b|\bdjango\b|\bflask\b", "ENGINEERING"),
    "typescript_react": (r"\b(?:typescript|javascript|react|next\.?js|vue|angular|node\.?js|graphql|tailwind)\b", "ENGINEERING"),
    "go_rust": (r"\b(?:golang|rust|c\+\+|java|kotlin|scala|ruby on rails)\b", "ENGINEERING"),
    "mobile_ios_android": (r"\b(?:swift|ios|kotlin|android|react native|flutter)\b", "ENGINEERING"),
    "soc2_compliance": (r"\b(?:soc\s?2|iso\s?27001|fedramp|hipaa|gdpr|pci[\s\-]dss|vanta|drata|zero trust|siem|iam|okta|sso|saml)\b", "SECURITY"),
    "appsec_cloudsec": (r"\b(?:appsec|devsecops|penetration testing|wiz|crowdstrike|snyk|vulnerability|infosec)\b", "SECURITY"),
    "salesforce_crm": (r"\bsalesforce\b|\bsfdc\b|\bapex\b|\bsales cloud\b", "GTM_REVOPS"),
    "hubspot_crm": (r"\bhubspot\b", "GTM_REVOPS"),
    "sales_engagement": (r"\b(?:outreach\.io|salesloft|gong|chorus|clari|6sense|demandbase|clay|apollo\.io|zoominfo|marketo|pardot|braze|klaviyo|intercom|zendesk)\b", "GTM_REVOPS"),
    "revops_gtm": (r"\b(?:revops|revenue operations|sales ops|gtm|go-to-market|outbound|enterprise sales|pipeline|quota|meddpicc|meddic|b2b saas)\b", "GTM_REVOPS"),
    "payments_fintech": (r"\b(?:stripe|adyen|plaid|billing|fintech|payments|ledger|treasury|netsuite|workday|sap)\b", "FINTECH_ERP"),
    "design_product": (r"\b(?:figma|design system|product management|a/b testing|experimentation|growth marketing|seo|sem|paid acquisition)\b", "PRODUCT_GROWTH"),
}

# RT-3 대응: 다중 급여 포맷 추출 + 원문 미기재 시 투명 벤치마크 보완(출처 라벨 분리)
SALARY_PATTERNS = [
    re.compile(r"(?:USD|US\$|\$|£|€)\s?(\d{2,3},\d{3})(?:\s*(?:-|–|—|to)\s*(?:USD|US\$|\$|£|€)?\s?(\d{2,3},\d{3}))?", re.I),
    re.compile(r"(?:USD|US\$|\$|£|€)\s?(\d{2,3})\s?[kK](?:\s*(?:-|–|—|to)\s*(?:USD|US\$|\$|£|€)?\s?(\d{2,3})\s?[kK])?(?:\s*(?:OTE|base|annual|per year|/yr))?", re.I),
    re.compile(r"\b(\d{2,3},\d{3})\s*(?:-|–|to)\s*(\d{2,3},\d{3})\s*(?:USD|EUR|GBP)\b", re.I),
    re.compile(r"\$\s?(\d{2,3}(?:\.\d{2})?)(?:\s*(?:-|–|to)\s*\$?\s?(\d{2,3}(?:\.\d{2})?))?\s*(?:/\s?hr|per\s+hour|hourly)", re.I),
]

ROLE_BENCHMARK_BANDS: List[Tuple[re.Pattern, str, int]] = [
    (re.compile(r"\b(?:vp|vice president|chief|cxo|head of|director)\b", re.I), "$220,000 - $320,000 (US Est.)", 24),
    (re.compile(r"\b(?:staff|principal|distinguished|architect)\b", re.I), "$200,000 - $280,000 (US Est.)", 20),
    (re.compile(r"\b(?:machine learning|ai engineer|ml engineer|llm|research scientist)\b", re.I), "$180,000 - $260,000 (US Est.)", 22),
    (re.compile(r"\b(?:enterprise account executive|enterprise ae|strategic ae|account executive|sales manager)\b", re.I), "$140,000 - $240,000 OTE (US Est.)", 18),
    (re.compile(r"\b(?:senior|sr\.?|lead)\b.*\b(?:engineer|developer|security|devops|sre|data|product)\b", re.I), "$160,000 - $220,000 (US Est.)", 16),
    (re.compile(r"\b(?:revops|revenue operations|sales operations|solutions engineer|sales engineer)\b", re.I), "$130,000 - $185,000 (US Est.)", 18),
    (re.compile(r"\b(?:sdr|bdr|sales development|business development)\b", re.I), "$75,000 - $110,000 OTE (US Est.)", 14),
    (re.compile(r"\b(?:engineer|developer|designer|product manager|marketing|analyst)\b", re.I), "$120,000 - $175,000 (US Est.)", 12),
]

BUYING_TRIGGER_RULES: List[Tuple[str, re.Pattern, str]] = [
    ("AI_BUDGET_EXPANSION", re.compile(r"\b(?:ai|llm|rag|langchain|machine learning|generative ai|mlops)\b", re.I), "AI/LLM 인프라·도구 신규 예산 집행 징후"),
    ("OUTBOUND_SCALE_UP", re.compile(r"\b(?:account executive|sdr|bdr|revops|sales ops|enterprise sales|outbound|gtm)\b", re.I), "영업 조직 확장 및 GTM/리드젠 툴 도입 수요"),
    ("SECURITY_COMPLIANCE_PUSH", re.compile(r"\b(?:soc\s?2|iso\s?27001|fedramp|hipaa|security engineer|appsec|compliance)\b", re.I), "보안 인증·컴플라이언스 자동화 솔루션 필요"),
    ("CLOUD_DATA_MIGRATION", re.compile(r"\b(?:snowflake|databricks|dbt|kubernetes|terraform|aws|gcp|data platform)\b", re.I), "클라우드·데이터 파이프라인 현대화 투자"),
    ("EXEC_LEADERSHIP_HIRE", re.compile(r"\b(?:vp of|head of|director of|chief |cro|cmo|cto|ciso)\b", re.I), "신규 임원 선임(취임 90일 내 벤더 교체 골든타임)"),
]

DEFAULT_GOLDEN_COMPANIES = [
    {"company_name": "Stripe", "company_domain": "stripe.com", "ats": "greenhouse", "slug": "stripe"},
    {"company_name": "Figma", "company_domain": "figma.com", "ats": "greenhouse", "slug": "figma"},
    {"company_name": "Vercel", "company_domain": "vercel.com", "ats": "greenhouse", "slug": "vercel"},
    {"company_name": "Linear", "company_domain": "linear.app", "ats": "ashby", "slug": "linear"},
    {"company_name": "Notion", "company_domain": "notion.so", "ats": "ashby", "slug": "notion"},
]


def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    text = re.sub(r"<(script|style|noscript).*?>.*?</\1>", " ", html_text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    for k, v in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&#39;", "'"), ("&quot;", '"')):
        text = text.replace(k, v)
    return re.sub(r"\s+", " ", text).strip()


def extract_tech_signals(title: str, desc: str) -> Tuple[List[str], List[str]]:
    blob = f"{title} {desc}"
    signals: List[str] = []
    categories: List[str] = []
    for key, (pattern, cat) in TECH_SIGNAL_PATTERNS.items():
        if re.search(pattern, blob, flags=re.I):
            signals.append(key)
            if cat not in categories:
                categories.append(cat)
    return signals, categories


def extract_salary_with_fallback(title: str, desc: str, enable_benchmark_fallback: bool = True) -> Tuple[str, str, int]:
    for rx in SALARY_PATTERNS:
        m = rx.search(desc) or rx.search(title)
        if m:
            raw = re.sub(r"\s+", " ", m.group(0)).strip()
            if not re.search(r"\b(?:401k|500k\s+users)\b", raw, re.I):
                return raw, "POSTING_EXACT", 18
    if enable_benchmark_fallback:
        for rx, band, bonus in ROLE_BENCHMARK_BANDS:
            if rx.search(title):
                return band, "ROLE_BENCHMARK_EST", min(10, bonus // 2)
    return "", "UNAVAILABLE", 0


def detect_buying_triggers(title: str, desc: str) -> List[Dict[str, str]]:
    blob = f"{title} {desc[:2000]}"
    return [
        {"trigger_code": code, "meaning": summary_ko}
        for code, rx, summary_ko in BUYING_TRIGGER_RULES
        if rx.search(blob)
    ]


def compute_intent_and_brief(
    company_name: str,
    company_domain: str,
    job_title: str,
    desc: str,
    location: str,
    ats_source: str,
    posted_at: str,
    source_url: str,
    enable_salary_fallback: bool = True,
) -> Dict[str, Any]:
    techs, tech_cats = extract_tech_signals(job_title, desc)
    salary_range, salary_source, sal_bonus = extract_salary_with_fallback(
        job_title, desc, enable_benchmark_fallback=enable_salary_fallback
    )
    triggers = detect_buying_triggers(job_title, desc)

    score = 30 + min(30, len(techs) * 8) + min(22, len(triggers) * 9) + sal_bonus
    intent_score = max(0, min(100, score))
    intent_tier = "HOT" if intent_score >= 75 else ("WARM" if intent_score >= 55 else "MONITOR")
    trigger_codes = [t["trigger_code"] for t in triggers]
    top_tech_str = ", ".join(techs[:4]) if techs else "general_b2b"

    outreach_brief = (
        f"{company_name} ({company_domain}) is actively hiring '{job_title}' via {ats_source.title()} "
        f"(Intent {intent_score}/100 [{intent_tier}]). "
        f"Detected stack: [{top_tech_str}]. "
        f"Triggers: {trigger_codes or ['ACTIVE_HIRING']}. "
        f"Pitch angle: Reference this live role ({source_url}) and align value prop to {top_tech_str}."
    )
    job_uid = hashlib.sha256(f"{company_domain}|{ats_source}|{source_url or job_title}".encode("utf-8")).hexdigest()[:16]

    return {
        "job_uid": job_uid,
        "company_name": company_name,
        "company_domain": company_domain,
        "ats_source": ats_source,
        "job_title": job_title.strip(),
        "location": location.strip() or "Unspecified",
        "posted_at": posted_at[:10] if posted_at else "",
        "source_url": source_url,
        "tech_signals": techs,
        "tech_categories": tech_cats,
        "salary_range": salary_range,
        "salary_source": salary_source,
        "active_buying_triggers": trigger_codes,
        "account_intent_score": intent_score,
        "intent_tier": intent_tier,
        "account_outreach_brief": outreach_brief,
    }


def _http_get_with_backoff(url: str, timeout: int = 12, max_retries: int = 3) -> Optional[Any]:
    if requests is None:
        raise RuntimeError("requests 패키지가 필요합니다: pip install requests")
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    for attempt in range(max_retries):
        try:
            r = requests.get(url, headers=headers, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                wait = float(r.headers.get("Retry-After") or (2 ** attempt))
                time.sleep(min(wait, 10.0))
                continue
            if r.status_code in (404, 410):
                return None
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return None


def fetch_greenhouse(company: Dict[str, str], max_jobs: int = 15, enable_salary_fallback: bool = True) -> List[Dict[str, Any]]:
    data = _http_get_with_backoff(f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(company['slug'])}/jobs?content=true")
    if not isinstance(data, dict):
        return []
    out: List[Dict[str, Any]] = []
    for j in (data.get("jobs") or [])[:max_jobs]:
        desc = strip_html(j.get("content") or "")
        loc = ((j.get("location") or {}).get("name") or "") if isinstance(j.get("location"), dict) else ""
        out.append(compute_intent_and_brief(
            company["company_name"], company["company_domain"], str(j.get("title") or ""),
            desc, str(loc), "greenhouse", str(j.get("updated_at") or ""), str(j.get("absolute_url") or ""),
            enable_salary_fallback=enable_salary_fallback,
        ))
    return out


def fetch_ashby(company: Dict[str, str], max_jobs: int = 15, enable_salary_fallback: bool = True) -> List[Dict[str, Any]]:
    data = _http_get_with_backoff(f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(company['slug'])}")
    if not isinstance(data, dict):
        return []
    out: List[Dict[str, Any]] = []
    for j in (data.get("jobs") or [])[:max_jobs]:
        desc = strip_html(j.get("descriptionHtml") or j.get("descriptionPlain") or "")
        out.append(compute_intent_and_brief(
            company["company_name"], company["company_domain"], str(j.get("title") or ""),
            desc, str(j.get("location") or ""), "ashby", str(j.get("publishedAt") or ""), str(j.get("jobUrl") or ""),
            enable_salary_fallback=enable_salary_fallback,
        ))
    return out


def fetch_lever(company: Dict[str, str], max_jobs: int = 15, enable_salary_fallback: bool = True) -> List[Dict[str, Any]]:
    data = _http_get_with_backoff(f"https://api.lever.co/v0/postings/{urllib.parse.quote(company['slug'])}?mode=json")
    if not isinstance(data, list):
        return []
    out: List[Dict[str, Any]] = []
    for j in data[:max_jobs]:
        if not isinstance(j, dict):
            continue
        desc = strip_html(j.get("descriptionPlain") or j.get("description") or "")
        cats = j.get("categories") if isinstance(j.get("categories"), dict) else {}
        ts_ms = j.get("createdAt")
        posted = datetime.datetime.fromtimestamp(ts_ms / 1000.0, tz=datetime.timezone.utc).strftime("%Y-%m-%d") if isinstance(ts_ms, (int, float)) and ts_ms > 0 else ""
        out.append(compute_intent_and_brief(
            company["company_name"], company["company_domain"], str(j.get("text") or ""),
            desc, str(cats.get("location") or ""), "lever", posted, str(j.get("hostedUrl") or ""),
            enable_salary_fallback=enable_salary_fallback,
        ))
    return out


def auto_detect_and_fetch(company: Dict[str, str], max_jobs: int = 15, enable_salary_fallback: bool = True) -> List[Dict[str, Any]]:
    ats = (company.get("ats") or "auto").lower().strip()
    if ats == "greenhouse":
        return fetch_greenhouse(company, max_jobs, enable_salary_fallback)
    if ats == "ashby":
        return fetch_ashby(company, max_jobs, enable_salary_fallback)
    if ats == "lever":
        return fetch_lever(company, max_jobs, enable_salary_fallback)
    for fn in (fetch_greenhouse, fetch_ashby, fetch_lever):
        res = fn(company, max_jobs, enable_salary_fallback)
        if res:
            return res
    return []


def apply_daily_delta(records: List[Dict[str, Any]], snapshot_path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    prev_ids = set()
    if snapshot_path.exists():
        try:
            prev_ids = set(json.loads(snapshot_path.read_text(encoding="utf-8")).get("seen_job_uids") or [])
        except Exception:
            prev_ids = set()

    new_count = 0
    curr_ids = set(prev_ids)
    for rec in records:
        uid = rec["job_uid"]
        is_new = uid not in prev_ids
        rec["is_new_posting"] = is_new
        if is_new:
            new_count += 1
        curr_ids.add(uid)

    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(
        json.dumps(
            {
                "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "seen_job_uids": sorted(curr_ids)[-10000:],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return records, {
        "total_scanned": len(records),
        "new_postings_detected": new_count,
        "previously_seen": len(records) - new_count,
    }


def build_clay_n8n_webhook_payload(records: List[Dict[str, Any]], plan_tier: str = "PRO") -> Dict[str, Any]:
    hot_leads = [r for r in records if r.get("account_intent_score", 0) >= 65]
    return {
        "schema_version": "gtm_intent_radar.v1",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "plan_tier": plan_tier,
        "summary": {
            "total_records": len(records),
            "hot_intent_records": len(hot_leads),
            "new_delta_records": sum(1 for r in records if r.get("is_new_posting")),
        },
        "leads": records,
    }


def push_webhook(webhook_url: str, payload: Dict[str, Any], dry_run: bool = False) -> Dict[str, Any]:
    if not webhook_url:
        return {"sent": False, "reason": "NO_WEBHOOK_URL"}
    if dry_run:
        return {"sent": False, "dry_run": True, "payload_records": len(payload.get("leads") or [])}
    if requests is None:
        return {"sent": False, "reason": "NO_REQUESTS_LIB"}
    try:
        r = requests.post(webhook_url, json=payload, timeout=10, headers={"User-Agent": USER_AGENT})
        return {"sent": r.status_code < 300, "http_status": r.status_code}
    except Exception as exc:
        return {"sent": False, "error": type(exc).__name__}


def run_radar_pipeline(
    companies: List[Dict[str, str]],
    plan_tier: str = "FREE",
    max_jobs_per_company: int = 15,
    min_intent_score: int = 0,
    keyword_filter: Optional[List[str]] = None,
    enable_salary_fallback: bool = True,
    snapshot_path: Optional[Path] = None,
    webhook_url: str = "",
    dry_run_webhook: bool = True,
) -> Dict[str, Any]:
    tier = (plan_tier or "FREE").upper().strip()
    is_paid = tier in ("PRO", "APIFY_PPE", "ENTERPRISE")

    effective_max = max_jobs_per_company if is_paid else min(5, max_jobs_per_company)
    all_records: List[Dict[str, Any]] = []
    per_company_stats: List[Dict[str, Any]] = []
    kw_list = [k.lower().strip() for k in (keyword_filter or []) if k and k.strip()]

    for comp in companies:
        t0 = time.time()
        rows = auto_detect_and_fetch(comp, max_jobs=effective_max, enable_salary_fallback=enable_salary_fallback)
        filtered = []
        for r in rows:
            if r["account_intent_score"] < min_intent_score:
                continue
            if kw_list:
                blob = f"{r['job_title']} {' '.join(r['tech_signals'])} {r['account_outreach_brief']}".lower()
                if not any(k in blob for k in kw_list):
                    continue
            filtered.append(r)
        all_records.extend(filtered)
        per_company_stats.append({
            "company": comp.get("company_name", comp.get("slug", "")),
            "ats": comp.get("ats", "auto"),
            "fetched": len(filtered),
            "latency_ms": int((time.time() - t0) * 1000),
        })

    paywall_truncated = False
    if not is_paid and len(all_records) > 15:
        all_records = all_records[:15]
        paywall_truncated = True

    delta_stats: Dict[str, Any] = {"locked_in_free_tier": not is_paid}
    if is_paid and snapshot_path is not None:
        all_records, delta_stats = apply_daily_delta(all_records, snapshot_path)

    webhook_result: Dict[str, Any] = {"locked_in_free_tier": not is_paid}
    if is_paid and webhook_url:
        payload = build_clay_n8n_webhook_payload(all_records, plan_tier=tier)
        webhook_result = push_webhook(webhook_url, payload, dry_run=dry_run_webhook)

    n = max(1, len(all_records))
    fill_rates = {
        "tech_signals_pct": round(sum(1 for r in all_records if r["tech_signals"]) / n * 100.0, 1) if all_records else 0.0,
        "salary_exact_pct": round(sum(1 for r in all_records if r["salary_source"] == "POSTING_EXACT") / n * 100.0, 1) if all_records else 0.0,
        "salary_total_pct": round(sum(1 for r in all_records if r["salary_range"]) / n * 100.0, 1) if all_records else 0.0,
        "intent_score_pct": round(sum(1 for r in all_records if r["account_intent_score"] > 0) / n * 100.0, 1) if all_records else 0.0,
    }

    return {
        "plan_tier": tier,
        "paywall_truncated": paywall_truncated,
        "total_records": len(all_records),
        "fill_rates": fill_rates,
        "delta_stats": delta_stats,
        "webhook_result": webhook_result,
        "per_company_stats": per_company_stats,
        "records": all_records,
    }
