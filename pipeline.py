"""
pipeline.py — End-to-end influencer intelligence pipeline orchestrator.

PIPELINE FLOW (Task 8):
  keyword input
       ↓
  creator discovery (YouTube + Instagram)
       ↓
  deduplication + follower filter
       ↓
  content analysis layer
       ↓
  brand-fit scoring
       ↓
  profile enrichment
       ↓
  message personalization
       ↓
  outreach automation (email + DM)
       ↓
  JSON output + CSV log
"""

import sys
import json
import time
import hashlib
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

# Path setup
_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "src"))

from config import INDUSTRY_KEYWORDS, MIN_FOLLOWERS, MAX_FOLLOWERS
from src.discovery_youtube   import search_youtube_channels, get_recent_video_details
from src.discovery_instagram import search_instagram_by_hashtag
from src.analyzer            import filter_and_enrich_batch
from src.outreach_generator  import generate_outreach_for_creator
from src.outreach_automation import execute_outreach_batch

OUTPUT_DIR = _ROOT / "output"


def run_pipeline(
    industry:          str,
    brand_name:        str,
    brand_description: str,
    custom_keywords:   List[str] = None,
    max_creators:      int = 20,
    dry_run:           bool = True,
    verbose:           bool = True,
) -> Dict[str, Any]:
    """
    Execute the full influencer intelligence pipeline.

    Args:
        industry:          Industry category (education, beauty, finance, etc.)
        brand_name:        Name of the brand for outreach
        brand_description: Short brand description for email context
        custom_keywords:   Override default keywords (runtime input)
        max_creators:      Max creators to return
        dry_run:           If True, simulate outreach without sending
        verbose:           Print progress

    Returns:
        Full pipeline output dict with creators, outreach, and stats
    """
    start_time = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    def log(msg: str):
        if verbose:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

    log(f"=== Influencer Intelligence Pipeline ===")
    log(f"Industry: {industry} | Brand: {brand_name}")

    # ── STEP 1: Keyword setup ─────────────────────────────────────────────────
    keywords = custom_keywords or INDUSTRY_KEYWORDS.get(industry, [f"{industry} India"])
    brand_keywords = keywords  # used for fit scoring
    log(f"Keywords: {keywords}")

    # ── STEP 2: Creator discovery ─────────────────────────────────────────────
    log(f"\n[1/6] Discovering creators...")
    all_raw = []

    for kw in keywords[:4]:  # limit to 4 keywords to respect API quotas
        log(f"  Searching YouTube: '{kw}'")
        try:
            yt_results = search_youtube_channels(kw, max_results=5)
            log(f"    → {len(yt_results)} YouTube creators found")
            all_raw.extend(yt_results)
        except ValueError as e:
            log(f"    ❌ {str(e)}")
            log(f"    Stopping pipeline - API key required")
            return {"status": "error", "message": str(e), "industry": industry, "brand": brand_name}
        
        log(f"  Searching Instagram: '{kw}'")
        try:
            ig_results = search_instagram_by_hashtag(kw)
            log(f"    → {len(ig_results)} Instagram creators found")
            all_raw.extend(ig_results)
        except ValueError as e:
            log(f"    ❌ {str(e)}")
            log(f"    Stopping pipeline - API key required")
            return {"status": "error", "message": str(e), "industry": industry, "brand": brand_name}

    log(f"  Total raw: {len(all_raw)} creators across platforms")

    # ── STEP 3: Deduplication ─────────────────────────────────────────────────
    log(f"\n[2/6] Deduplicating...")
    seen = set()
    unique = []
    for c in all_raw:
        uid = hashlib.md5(f"{c['platform']}{c['name']}".lower().encode()).hexdigest()
        if uid not in seen:
            seen.add(uid)
            unique.append(c)

    log(f"  After dedup: {len(unique)} unique creators")

    # ── STEP 4: Enrich recent videos (YouTube only) ───────────────────────────
    log(f"\n[3/6] Enriching content signals...")
    for c in unique:
        if c["platform"] == "YouTube" and not c.get("_recent_videos") and c.get("channel_id"):
            try:
                videos = get_recent_video_details(c["channel_id"], max_videos=3)
                if videos:
                    c["_recent_videos"] = videos
            except Exception as e:
                log(f"    [WARN] Could not fetch videos for {c.get('name', 'unknown')}: {e}")

    # ── STEP 5: Filter, classify, brand-fit score ─────────────────────────────
    log(f"\n[4/6] Analyzing content + scoring brand fit...")
    enriched = filter_and_enrich_batch(
        unique,
        industry=industry,
        brand_keywords=brand_keywords,
        brand_name=brand_name,
        min_fit_score=20.0,
    )
    enriched = enriched[:max_creators]
    log(f"  {len(enriched)} creators passed filters (min fit score: 20)")

    if not enriched:
        log("  [WARN] No creators passed filters. Try different keywords.")
        return {"status": "no_creators", "industry": industry, "brand": brand_name}

    # ── STEP 6: Outreach generation ───────────────────────────────────────────
    log(f"\n[5/6] Generating personalized outreach...")
    for c in enriched:
        c["outreach"] = generate_outreach_for_creator(
            c, brand_name, brand_description, industry
        )

    # ── STEP 7: Execute/simulate outreach ─────────────────────────────────────
    log(f"\n[6/6] {'Simulating' if dry_run else 'Executing'} outreach...")
    outreach_results = execute_outreach_batch(
        enriched, brand_name, brand_description, industry, dry_run=dry_run
    )

    # ── STEP 8: Compile output ────────────────────────────────────────────────
    elapsed = round(time.time() - start_time, 1)
    log(f"\n✓ Pipeline complete in {elapsed}s")

    # Segment summary
    segment_counts: Dict[str, int] = {}
    for c in enriched:
        seg = c.get("segment", "Unknown")
        segment_counts[seg] = segment_counts.get(seg, 0) + 1

    output = {
        "pipeline_metadata": {
            "industry":       industry,
            "brand":          brand_name,
            "keywords_used":  keywords[:4],
            "total_discovered": len(all_raw),
            "total_enriched": len(enriched),
            "run_timestamp":  datetime.now().isoformat(),
            "elapsed_seconds": elapsed,
        },
        "segment_distribution": segment_counts,
        "creators": [_serialize_creator(c) for c in enriched],
        "outreach_log": outreach_results,
    }

    # Save JSON
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = OUTPUT_DIR / f"creators_{industry}_{ts}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    log(f"\nOutput saved: {path}")

    return output


def _serialize_creator(c: Dict[str, Any]) -> Dict[str, Any]:
    """Clean creator dict for JSON output — remove internal fields."""
    fields_to_include = [
        "platform", "name", "username", "follower_count", "engagement_rate",
        "country", "profile_link", "contact_email", "content_themes",
        "segment", "segment_confidence", "hashtags", "collab_strategies",
        "brand_fit", "outreach", "discovery_keyword",
    ]
    result = {k: c[k] for k in fields_to_include if k in c}

    # Add recent video summary if available
    if "_recent_videos" in c and c["_recent_videos"]:
        result["recent_content_signals"] = [
            v["title"] for v in c["_recent_videos"][:3] if v.get("title")
        ]

    return result


def print_summary(output: Dict[str, Any]) -> None:
    """Print a human-readable pipeline summary."""
    if output.get("status") == "error":
        print("\n" + "="*65)
        print(f"  ERROR: {output.get('message', 'Unknown error')}")
        print("="*65)
        return
    
    meta     = output.get("pipeline_metadata", {})
    creators = output.get("creators", [])
    segments = output.get("segment_distribution", {})

    print("\n" + "="*65)
    print(f"  PIPELINE SUMMARY — {meta.get('brand', '')} × {meta.get('industry', '').title()}")
    print("="*65)
    print(f"  Discovered : {meta.get('total_discovered', 0)} creators")
    print(f"  Enriched   : {meta.get('total_enriched', 0)} qualifying creators")
    print(f"  Runtime    : {meta.get('elapsed_seconds', 0)}s")

    print(f"\n  SEGMENT BREAKDOWN:")
    for seg, count in segments.items():
        print(f"    {seg:<35} {count} creator(s)")

    print(f"\n  TOP CREATORS BY BRAND FIT:")
    print(f"  {'#':<3} {'Name':<28} {'Platform':<12} {'Followers':<10} {'Fit Score':<10} {'Segment'}")
    print(f"  {'-'*90}")
    for i, c in enumerate(creators[:8], 1):
        score = c.get("brand_fit", {}).get("total_score", 0)
        print(
            f"  {i:<3} {c.get('name', '')[:26]:<28} "
            f"{c.get('platform', ''):<12} "
            f"{c.get('follower_count', 0):<10,} "
            f"{score:<10.1f} "
            f"{c.get('segment', '')}"
        )

    if creators:
        print(f"\n  SAMPLE OUTREACH — {creators[0].get('name', '')}:")
        outreach = creators[0].get("outreach", {})
        email = outreach.get("email_pitch", "")
        dm    = outreach.get("dm_pitch", "")
        if email:
            print(f"\n  [EMAIL PITCH ({outreach.get('word_count_email', 0)} words)]")
            print("  " + email.replace("\n", "\n  ")[:400])
        if dm:
            print(f"\n  [INSTAGRAM DM ({outreach.get('word_count_dm', 0)} words)]")
            print(f"  {dm}")

    print("="*65)


if __name__ == "__main__":
    # Demo run: education industry
    output = run_pipeline(
        industry="education",
        brand_name="SPARK Olympiads",
        brand_description="India's leading olympiad preparation platform for students in grades 3–12",
        max_creators=10,
        dry_run=True,
        verbose=True,
    )
    print_summary(output)