"""
analyzer.py — Content intelligence, segmentation, and brand-fit scoring.

TASKS COVERED:
  Task 2 — Automated filtering & creator segmentation
  Task 4 — Content context intelligence layer
  Task 5 — Brand-creator fit matching engine

DESIGN PRINCIPLES:
  All classification uses content signals (text, hashtags, titles, descriptions)
  NOT follower-bio assumptions. A finance creator is identified because their
  content contains terms like "SIP", "mutual fund", "budgeting" — not because
  their bio says "finance creator."
"""

import re
import sys
import math
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import SEGMENT_RULES, COLLAB_STRATEGIES, MIN_FOLLOWERS, MAX_FOLLOWERS


# ── Content signal extraction ─────────────────────────────────────────────────

def extract_content_signals(creator: Dict[str, Any]) -> List[str]:
    """
    Aggregate all text signals from a creator's profile and content.
    Sources: bio/description, video titles, captions, hashtags, tags.
    Returns a flat lowercase list of signal tokens.
    """
    signal_sources = []

    # Bio / description
    signal_sources.append(creator.get("description", ""))
    signal_sources.append(creator.get("recent_caption", ""))
    signal_sources.append(creator.get("name", ""))

    # YouTube recent videos
    for video in creator.get("_recent_videos", []):
        signal_sources.append(video.get("title", ""))
        signal_sources.append(video.get("description", ""))
        signal_sources.extend(video.get("tags", []))

    # Discovery keyword itself
    signal_sources.append(creator.get("discovery_keyword", ""))

    combined = " ".join(signal_sources).lower()
    # Tokenise: words + bigrams from hashtags
    tokens = re.findall(r'[a-z0-9]+', combined)
    return tokens


def extract_hashtags(creator: Dict[str, Any]) -> List[str]:
    """Extract hashtags from all text fields."""
    all_text = " ".join([
        creator.get("description", ""),
        creator.get("recent_caption", ""),
    ])
    return re.findall(r'#(\w+)', all_text.lower())


def estimate_engagement_rate(creator: Dict[str, Any]) -> float:
    """
    Estimate engagement rate from available signals.

    YouTube: (likes + comments) / views * 100
    Instagram: estimated at 3-8% for micro-influencers (industry standard)

    Returns percentage as float.
    """
    platform = creator.get("platform", "")
    followers = creator.get("follower_count", 1)

    if platform == "YouTube":
        videos = creator.get("_recent_videos", [])
        if not videos:
            # Estimate from subscriber/view ratio
            view_count = creator.get("view_count", 0)
            video_count = max(creator.get("video_count", 1), 1)
            avg_views = view_count / video_count
            # YouTube avg engagement: ~4% of avg views vs subs
            if followers > 0:
                return round(min((avg_views / followers) * 100, 25), 2)
            return 3.5

        total_eng = sum(
            v.get("like_count", 0) + v.get("comment_count", 0)
            for v in videos
        )
        total_views = sum(v.get("view_count", 1) for v in videos)
        if total_views > 0:
            return round(min((total_eng / total_views) * 100, 25), 2)
        return 3.5

    elif platform == "Instagram":
        # Standard micro-influencer engagement heuristic
        if followers < 20000:
            return round(6.5 + (20000 - followers) / 20000 * 2, 2)
        elif followers < 50000:
            return round(4.5 + (50000 - followers) / 50000, 2)
        else:
            return round(3.5 + (100000 - followers) / 100000, 2)

    return 4.0


# ── Automated segmentation ────────────────────────────────────────────────────

def classify_segment(
    creator: Dict[str, Any],
    industry: str,
) -> Tuple[str, float]:
    """
    Classify a creator into a segment using content signal matching.
    Returns (segment_name, confidence_score 0.0-1.0).

    Algorithm:
      1. Extract all content signals from the creator
      2. For each segment, count how many segment keywords appear in signals
      3. Assign to the segment with highest keyword overlap
      4. Confidence = matched_keywords / total_segment_keywords (normalised)
    """
    rules = SEGMENT_RULES.get(industry, {})
    if not rules:
        return ("General", 0.5)

    signals = extract_content_signals(creator)
    signal_text = " ".join(signals)

    best_segment  = "General"
    best_score    = 0.0

    for segment_name, keywords in rules.items():
        matched = sum(1 for kw in keywords if kw.lower() in signal_text)
        score   = matched / len(keywords) if keywords else 0.0
        if score > best_score:
            best_score    = score
            best_segment  = segment_name

    # If nothing matched well, assign to first segment with low confidence
    if best_score == 0.0:
        best_segment = list(rules.keys())[0]
        best_score   = 0.15  # low confidence

    return (best_segment, round(best_score, 3))


def extract_content_themes(creator: Dict[str, Any], industry: str) -> List[str]:
    """
    Extract the top content themes from a creator's signals.
    Returns human-readable theme labels.
    """
    signals = extract_content_signals(creator)
    signal_set = set(signals)

    # Theme detection patterns
    theme_patterns = {
        "Olympiad preparation":   ["olympiad", "imo", "rmo", "ioqm", "competition"],
        "Exam strategy":          ["cbse", "board", "revision", "exam", "marks"],
        "Math tricks":            ["math", "algebra", "geometry", "trigonometry", "tricks"],
        "Skincare education":     ["skincare", "moisturizer", "serum", "spf", "vitamin"],
        "Makeup tutorials":       ["makeup", "foundation", "eyeshadow", "lipstick", "blush"],
        "Product reviews":        ["review", "honest", "worth", "haul", "testing"],
        "SIP & Mutual Funds":     ["sip", "mutual fund", "index fund", "portfolio"],
        "Budgeting advice":       ["budget", "saving", "expense", "salary", "50-30-20"],
        "Credit literacy":        ["credit card", "credit score", "loan", "emi", "debt"],
        "Yoga & fitness":         ["yoga", "workout", "exercise", "pose", "asana"],
        "Nutrition":              ["diet", "nutrition", "calories", "protein", "healthy"],
        "Mental wellness":        ["meditation", "mental health", "anxiety", "stress"],
        "Lifestyle vlogs":        ["vlog", "day in my life", "routine", "daily"],
        "Sustainable living":     ["sustainable", "eco", "minimalist", "zero waste"],
        "D2C product coverage":   ["homegrown", "small business", "indian brand", "startup"],
    }

    detected = []
    for theme, keywords in theme_patterns.items():
        if any(kw in signal_set or any(kw in s for s in signals) for kw in keywords):
            detected.append(theme)

    return detected[:4] if detected else [f"{industry.title()} content"]


# ── Brand-fit scoring ─────────────────────────────────────────────────────────

def compute_brand_fit_score(
    creator: Dict[str, Any],
    brand_keywords: List[str],
    brand_industry: str,
) -> Dict[str, Any]:
    """
    Compute a 0–100 brand-fit relevance score for a creator.

    Scoring components:
      A. Keyword match score (40%):
         How many brand keywords appear in creator content signals
      B. Segment alignment score (30%):
         Does creator's segment align with the brand's industry
      C. Engagement quality score (20%):
         Higher engagement = more authentic audience
      D. Follower range fit (10%):
         5K–100K is the target; penalty for edges of range

    Returns score dict with breakdown.
    """
    signals   = extract_content_signals(creator)
    signal_text = " ".join(signals)
    followers = creator.get("follower_count", 0)
    engagement = creator.get("engagement_rate", 4.0)

    # A. Keyword match
    matched_kws = [kw for kw in brand_keywords if kw.lower() in signal_text]
    kw_score    = min(len(matched_kws) / max(len(brand_keywords), 1), 1.0) * 40

    # B. Segment alignment
    segment, confidence = classify_segment(creator, brand_industry)
    seg_score = confidence * 30

    # C. Engagement quality (normalise: 3%=15pts, 8%+=30pts)
    eng_normalised = min(engagement / 8.0, 1.0)
    eng_score      = eng_normalised * 20

    # D. Follower range fit (penalise extremes)
    mid_point   = (MIN_FOLLOWERS + MAX_FOLLOWERS) / 2
    distance    = abs(followers - mid_point) / mid_point
    follow_score = max(0, (1 - distance)) * 10

    total = round(kw_score + seg_score + eng_score + follow_score, 1)

    return {
        "total_score":           total,
        "keyword_match_score":   round(kw_score, 1),
        "segment_align_score":   round(seg_score, 1),
        "engagement_score":      round(eng_score, 1),
        "follower_fit_score":    round(follow_score, 1),
        "matched_keywords":      matched_kws,
        "segment":               segment,
        "segment_confidence":    confidence,
    }


# ── Full profile enrichment ────────────────────────────────────────────────────

def enrich_creator_profile(
    creator: Dict[str, Any],
    industry: str,
    brand_keywords: List[str],
    brand_name: str = "",
) -> Dict[str, Any]:
    """
    Full enrichment pipeline for one creator.
    Adds: engagement_rate, content_themes, segment, brand_fit, collab_strategy.
    """
    # Engagement
    creator["engagement_rate"] = estimate_engagement_rate(creator)

    # Content themes
    creator["content_themes"] = extract_content_themes(creator, industry)

    # Segment classification
    segment, confidence = classify_segment(creator, industry)
    creator["segment"]             = segment
    creator["segment_confidence"]  = confidence

    # Hashtags
    creator["hashtags"] = extract_hashtags(creator)[:10]

    # Brand-fit score
    fit = compute_brand_fit_score(creator, brand_keywords, industry)
    creator["brand_fit"] = fit

    # Collaboration strategy
    creator["collab_strategies"] = COLLAB_STRATEGIES.get(
        segment, ["barter collaboration", "product trial"]
    )

    # Contact info (email from bio if not already set)
    if not creator.get("contact_email"):
        from src.discovery_instagram import extract_email_from_bio
        creator["contact_email"] = extract_email_from_bio(creator.get("description", ""))

    return creator


def filter_and_enrich_batch(
    creators: List[Dict[str, Any]],
    industry: str,
    brand_keywords: List[str],
    brand_name: str = "",
    min_fit_score: float = 25.0,
) -> List[Dict[str, Any]]:
    """
    Filter, enrich, and sort a batch of creators.
    Returns creators sorted by brand-fit score descending.
    """
    enriched = []
    for c in creators:
        # Hard filter: follower range
        followers = c.get("follower_count", 0)
        if followers < MIN_FOLLOWERS or followers > MAX_FOLLOWERS:
            continue

        enriched_c = enrich_creator_profile(c, industry, brand_keywords, brand_name)

        # Soft filter: minimum brand-fit score
        if enriched_c["brand_fit"]["total_score"] >= min_fit_score:
            enriched.append(enriched_c)

    # Sort by brand-fit descending
    enriched.sort(key=lambda x: x["brand_fit"]["total_score"], reverse=True)
    return enriched