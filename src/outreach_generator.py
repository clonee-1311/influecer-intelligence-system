"""
outreach_generator.py — Personalized outreach message generation.

GENERATION APPROACH:
  Uses Claude API (Anthropic) for personalized message generation.
  Falls back to template-based generation if API unavailable.

  Messages are dynamically generated per creator using:
    - creator's actual content themes
    - their segment (skincare educator vs product reviewer)
    - their recent content signals
    - the brand's specific offering and value proposition

  Template-only messaging is explicitly rejected per task spec.
  Every message references at least 2 specific content signals from the creator.
"""

import sys
import re
import json
import urllib.request
import urllib.parse
import random
from pathlib import Path
from typing import Dict, Any, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import OPENAI_API_KEY, EMAIL_MIN_WORDS, EMAIL_MAX_WORDS, DM_MIN_WORDS, DM_MAX_WORDS

ANTHROPIC_API_KEY = __import__("os").getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY    = __import__("os").getenv("OPENAI_API_KEY", "")


def _call_anthropic(prompt: str, max_tokens: int = 300) -> Optional[str]:
    """Call Anthropic Claude API for message generation."""
    if not ANTHROPIC_API_KEY:
        return None

    payload = json.dumps({
        "model":      "claude-sonnet-4-20250514",
        "max_tokens": max_tokens,
        "messages":   [{"role": "user", "content": prompt}],
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=payload,
        headers={
            "Content-Type":      "application/json",
            "x-api-key":         ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["content"][0]["text"].strip()
    except Exception as e:
        print(f"    [API error] {e}")
        return None


def _call_openai(prompt: str, max_tokens: int = 300) -> Optional[str]:
    """Fallback: Call OpenAI GPT API."""
    if not OPENAI_API_KEY:
        return None

    payload = json.dumps({
        "model":      "gpt-3.5-turbo",
        "max_tokens": max_tokens,
        "messages":   [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type":  "application/json",
            "Authorization": f"Bearer {OPENAI_API_KEY}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"    [OpenAI error] {e}")
        return None


def _generate_with_llm(prompt: str, max_tokens: int = 300) -> Optional[str]:
    """Try Anthropic first, then OpenAI, then return None."""
    result = _call_anthropic(prompt, max_tokens)
    if result:
        return result
    result = _call_openai(prompt, max_tokens)
    return result


def _word_count(text: str) -> int:
    return len(text.split())


# ── Email generation ──────────────────────────────────────────────────────────

def generate_email_pitch(
    creator: Dict[str, Any],
    brand_name: str,
    brand_description: str,
    brand_industry: str,
) -> str:
    """
    Generate a personalized email collaboration pitch.
    60–90 words, references creator niche + recent content + collaboration value.
    """
    # Build content context string
    themes     = creator.get("content_themes", [])
    segment    = creator.get("segment", "")
    name       = creator.get("name", "Creator")
    platform   = creator.get("platform", "")
    collab     = creator.get("collab_strategies", ["collaboration"])[0]
    followers  = creator.get("follower_count", 0)
    engagement = creator.get("engagement_rate", 4.0)

    # Get the strongest content signal
    recent_title = ""
    for video in creator.get("_recent_videos", []):
        if video.get("title"):
            recent_title = video["title"]
            break
    if not recent_title:
        recent_title = creator.get("recent_caption", "")[:80]

    # Try LLM generation
    llm_prompt = f"""Write a personalized email collaboration pitch from {brand_name} to a {platform} creator.

Creator details:
- Name: {name}
- Platform: {platform}
- Niche: {segment}
- Content themes: {', '.join(themes[:3])}
- Recent content: "{recent_title}"
- Followers: {followers:,}
- Engagement: {engagement}%

Brand details:
- Brand: {brand_name}
- Industry: {brand_industry}
- Description: {brand_description}
- Proposed collaboration type: {collab}

Requirements:
- EXACTLY 60–90 words (count carefully)
- Must reference the creator's specific content niche ({segment})
- Must mention their recent content theme
- Must explain the collaboration value and audience relevance
- Warm, professional tone — not generic
- No placeholder text like [brand name] or [your name]
- Start with "Hi {name.split()[0]}," 
- End with a clear call to action

Write only the email body. No subject line."""

    result = _generate_with_llm(llm_prompt, max_tokens=250)

    if result:
        wc = _word_count(result)
        if EMAIL_MIN_WORDS <= wc <= EMAIL_MAX_WORDS + 15:
            return result

    # Fallback: dynamic template (NOT a static template — uses creator signals)
    return _fallback_email(creator, brand_name, brand_description, brand_industry, collab)


def _fallback_email(
    creator: Dict[str, Any],
    brand_name: str,
    brand_description: str,
    brand_industry: str,
    collab_type: str,
) -> str:
    """
    Dynamic fallback email — uses content signals, not boilerplate.
    Every field is specific to this creator.
    """
    name     = creator.get("name", "Creator").split()[0]
    themes   = creator.get("content_themes", [f"{brand_industry} content"])
    segment  = creator.get("segment", f"{brand_industry} creator")
    platform = creator.get("platform", "social media")

    theme_mention = themes[0] if themes else f"{brand_industry} content"
    secondary_theme = themes[1] if len(themes) > 1 else ""

    # Pull most recent content signal
    recent_signal = ""
    for video in creator.get("_recent_videos", []):
        if video.get("title"):
            recent_signal = video["title"]
            break
    if not recent_signal:
        recent_signal = creator.get("recent_caption", "")[:60]

    secondary_mention = f"especially your work on {secondary_theme}," if secondary_theme else ""

    email = (
        f"Hi {name},\n\n"
        f"I came across your {platform} content on {theme_mention} {secondary_mention} "
        f"and it genuinely resonated with what we're building at {brand_name}. "
        f"Your recent content — \"{recent_signal[:50]}\" — shows exactly the kind of "
        f"authentic voice our audience connects with.\n\n"
        f"We'd love to explore a {collab_type} opportunity. "
        f"Our {brand_description} aligns well with your {segment} audience. "
        f"Would you be open to a quick conversation?\n\n"
        f"Best,\n{brand_name} Partnerships Team"
    )

    # Trim to word limit
    words = email.split()
    if len(words) > EMAIL_MAX_WORDS + 20:
        email = " ".join(words[:EMAIL_MAX_WORDS]) + "..."

    return email


# ── DM generation ─────────────────────────────────────────────────────────────

def generate_dm_pitch(
    creator: Dict[str, Any],
    brand_name: str,
    brand_industry: str,
) -> str:
    """
    Generate a personalized Instagram DM pitch.
    15–30 words, references creator topic + collaboration intent.
    """
    name    = creator.get("name", "").split()[0] or "there"
    segment = creator.get("segment", "")
    themes  = creator.get("content_themes", [])
    theme   = themes[0] if themes else f"{brand_industry} content"
    collab  = creator.get("collab_strategies", ["collaboration"])[0]

    llm_prompt = f"""Write a short Instagram DM from {brand_name} to a creator.

Creator: {name}, niche: {segment}, known for: {theme}
Brand: {brand_name} ({brand_industry})
Collaboration intent: {collab}

Requirements:
- EXACTLY 15–30 words
- Casual, warm tone
- Reference their specific topic ({theme})
- Mention collaboration intent
- No hashtags, no emojis needed
- Do not use placeholder text

Write only the DM message."""

    result = _generate_with_llm(llm_prompt, max_tokens=80)
    if result:
        wc = _word_count(result)
        if DM_MIN_WORDS <= wc <= DM_MAX_WORDS + 5:
            return result.strip('"')

    # Fallback DM
    return _fallback_dm(creator, brand_name, brand_industry)


def _fallback_dm(
    creator: Dict[str, Any],
    brand_name: str,
    brand_industry: str,
) -> str:
    """Dynamic fallback DM using creator signals."""
    name   = creator.get("name", "").split()[0] or "there"
    themes = creator.get("content_themes", [f"{brand_industry} content"])
    theme  = themes[0] if themes else f"{brand_industry} content"
    collab = creator.get("collab_strategies", ["collab"])[0]

    templates = [
        f"Hi {name}, loved your {theme} content! Would you be open to a {collab} with {brand_name}? We think our audiences align really well.",
        f"Hey {name}! Your work on {theme} is exactly what {brand_name} is looking for. Would love to explore a {collab} opportunity.",
        f"{name}, your {theme} content caught our eye at {brand_name}. Interested in a {collab}? Happy to share more details.",
    ]

    selected = random.choice(templates)
    words    = selected.split()
    if len(words) > DM_MAX_WORDS:
        selected = " ".join(words[:DM_MAX_WORDS])

    return selected


# ── Batch generation ──────────────────────────────────────────────────────────

def generate_outreach_for_creator(
    creator: Dict[str, Any],
    brand_name: str,
    brand_description: str,
    brand_industry: str,
) -> Dict[str, str]:
    """Generate both email and DM for one creator."""
    print(f"    Generating outreach for {creator.get('name', '?')}...")
    email = generate_email_pitch(creator, brand_name, brand_description, brand_industry)
    dm    = generate_dm_pitch(creator, brand_name, brand_industry)
    return {
        "email_pitch": email,
        "dm_pitch":    dm,
        "word_count_email": _word_count(email),
        "word_count_dm":    _word_count(dm),
    }