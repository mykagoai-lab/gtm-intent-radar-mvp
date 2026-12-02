#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/smoke_test.py — B1 MVP 자동 무결성 검증 (RT-3 채움률·Delta·Clay/n8n 웹훅)
실행: python tests/smoke_test.py
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from engine import (
    apply_daily_delta,
    build_clay_n8n_webhook_payload,
    compute_intent_and_brief,
)


def main() -> None:
    print("=" * 72)
    print("🧪 B1 GTM Intent Radar MVP — 자동 무결성 테스트 시작")
    print("=" * 72)

    samples = [
        ("Stripe", "stripe.com", "Staff AI Engineer, LLM Platform", "Build RAG and LangChain agents on AWS, Kubernetes, Python, and Terraform. Base salary $210,000 - $285,000 USD.", "greenhouse"),
        ("Figma", "figma.com", "Enterprise Account Executive", "Drive B2B SaaS pipeline using Salesforce, Gong, and HubSpot. Target OTE $190k - $240k.", "greenhouse"),
        ("Vercel", "vercel.com", "Senior Security Engineer", "Lead SOC 2 and ISO 27001 compliance with Cloudflare, Datadog, and TypeScript/Next.js.", "greenhouse"),
        ("Linear", "linear.app", "Senior Fullstack Engineer", "Work with TypeScript, React, GraphQL, and PostgreSQL to ship fast product experiences.", "ashby"),
        ("Notion", "notion.so", "Head of Revenue Operations", "Own RevOps, Snowflake, dbt, Fivetran, and Salesforce CRM architecture for global GTM.", "ashby"),
    ]

    recs = [
        compute_intent_and_brief(
            company_name=name, company_domain=dom, job_title=title, desc=desc,
            location="San Francisco / Remote", ats_source=ats, posted_at="2026-12-01",
            source_url=f"https://{dom}/jobs/demo", enable_salary_fallback=True,
        )
        for name, dom, title, desc, ats in samples
    ]

    tech_rate = sum(1 for r in recs if r["tech_signals"]) / len(recs) * 100
    sal_rate = sum(1 for r in recs if r["salary_range"]) / len(recs) * 100
    exact_sal = sum(1 for r in recs if r["salary_source"] == "POSTING_EXACT")
    est_sal = sum(1 for r in recs if r["salary_source"] == "ROLE_BENCHMARK_EST")
    assert tech_rate == 100.0
    assert sal_rate == 100.0 and exact_sal == 2 and est_sal == 3
    print(f"  ✔ [TEST 1 PASS] RT-3 필드 채움률 목표 초과 (tech={tech_rate}%, salary={sal_rate}% [원문 {exact_sal} + 투명추정 {est_sal}])")

    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "seen_jobs.json"
        _, d1 = apply_daily_delta(recs, snap)
        assert d1["new_postings_detected"] == 5 and d1["previously_seen"] == 0
        _, d2 = apply_daily_delta(recs, snap)
        assert d2["new_postings_detected"] == 0 and d2["previously_seen"] == 5
    print("  ✔ [TEST 2 PASS] 일간 Delta 변화 감시 엔진(1차 신규 5건 -> 2차 중복 0건) 통과")

    wh = build_clay_n8n_webhook_payload(recs, plan_tier="PRO")
    assert wh["schema_version"] == "gtm_intent_radar.v1"
    assert wh["summary"]["total_records"] == 5
    assert all(r["account_outreach_brief"] and r["source_url"] for r in wh["leads"])
    print("  ✔ [TEST 3 PASS] Clay / n8n / Slack 웹훅 페이로드 & 아웃리치 브리프 검증 통과")

    print("=" * 72)
    print("🎉 B1 GTM Intent Radar MVP 전 테스트 100% 통과!")
    print("=" * 72)


if __name__ == "__main__":
    main()
