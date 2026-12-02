#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
src/main.py — Apify Store PPE Actor + 로컬 CLI 겸용 진입점
실행 예 (로컬 라이브 5개사 테스트):
  python src/main.py --tier PRO --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import DEFAULT_GOLDEN_COMPANIES, build_clay_n8n_webhook_payload, run_radar_pipeline

try:
    from apify import Actor
    HAS_APIFY = True
except ImportError:
    HAS_APIFY = False


def normalize_company_inputs(raw_companies: Any) -> List[Dict[str, str]]:
    if not raw_companies:
        return list(DEFAULT_GOLDEN_COMPANIES)
    out: List[Dict[str, str]] = []
    for item in raw_companies:
        if isinstance(item, dict) and item.get("slug"):
            out.append({
                "company_name": str(item.get("company_name") or item["slug"].title()),
                "company_domain": str(item.get("company_domain") or f"{item['slug']}.com"),
                "ats": str(item.get("ats") or "auto"),
                "slug": str(item["slug"]).strip().lower(),
            })
        elif isinstance(item, str) and item.strip():
            s = item.strip().lower().replace("https://", "").replace("http://", "").replace("www.", "").split("/")[0]
            slug = s.split(".")[0]
            out.append({
                "company_name": slug.title(),
                "company_domain": s if "." in s else f"{slug}.com",
                "ats": "auto",
                "slug": slug,
            })
    return out or list(DEFAULT_GOLDEN_COMPANIES)


async def run_apify_actor() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        companies = normalize_company_inputs(inp.get("companies"))
        res = run_radar_pipeline(
            companies=companies,
            plan_tier=str(inp.get("planTier") or "APIFY_PPE"),
            max_jobs_per_company=int(inp.get("maxJobsPerCompany") or 15),
            min_intent_score=int(inp.get("minIntentScore") or 0),
            keyword_filter=inp.get("keywordFilter") or [],
            enable_salary_fallback=bool(inp.get("enableSalaryBenchmark", True)),
            snapshot_path=Path("state/seen_jobs.json"),
            webhook_url=str(inp.get("webhookUrl") or ""),
            dry_run_webhook=False,
        )
        for rec in res["records"]:
            if hasattr(Actor, "charge"):
                try:
                    await Actor.charge(event_name="intent-signal-record", count=1)
                except Exception:
                    pass
            await Actor.push_data(rec)
        await Actor.set_value("SUMMARY", {k: v for k, v in res.items() if k != "records"})
        Actor.log.info(
            f"Completed: {res['total_records']} records | fill_rates={res['fill_rates']} | delta={res['delta_stats']}"
        )


def run_cli() -> None:
    parser = argparse.ArgumentParser(description="GTM Intent Radar & Enrichment Suite (B1 MVP)")
    parser.add_argument("--companies", nargs="*", help="대상 도메인 또는 슬러그 (예: stripe.com figma.com vercel.com)")
    parser.add_argument("--tier", default="PRO", choices=["FREE", "PRO", "APIFY_PPE"], help="PLG 티어 모드")
    parser.add_argument("--max-jobs", type=int, default=15, help="기업당 최대 수집 공고 수")
    parser.add_argument("--min-score", type=int, default=0, help="최소 Intent Score 필터")
    parser.add_argument("--webhook-url", default="", help="Clay / n8n / Slack 웹훅 URL (PRO 전용)")
    parser.add_argument("--dry-run", action="store_true", help="웹훅 실제 발송 생략")
    parser.add_argument("--out", default="output/latest_signals.json", help="결과 저장 JSON 경로")
    args = parser.parse_args()

    companies = normalize_company_inputs(args.companies)
    res = run_radar_pipeline(
        companies=companies,
        plan_tier=args.tier,
        max_jobs_per_company=args.max_jobs,
        min_intent_score=args.min_score,
        enable_salary_fallback=True,
        snapshot_path=Path("state/seen_jobs.json"),
        webhook_url=args.webhook_url,
        dry_run_webhook=args.dry_run,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = build_clay_n8n_webhook_payload(res["records"], plan_tier=res["plan_tier"])
    payload["telemetry"] = {k: v for k, v in res.items() if k != "records"}
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 72)
    print(f"✅ GTM Intent Radar 실행 완료 | Tier={res['plan_tier']} | 수집={res['total_records']}건")
    print(f"   📊 RT-3 채움률 실측: {res['fill_rates']}")
    print(f"   🔄 일간 Delta 상태 : {res['delta_stats']}")
    print(f"   💾 결과 저장 경로  : {out_path}")
    print("=" * 72)


if __name__ == "__main__":
    if HAS_APIFY and any(k.startswith("APIFY_") for k in os.environ):
        asyncio.run(run_apify_actor())
    else:
        run_cli()
