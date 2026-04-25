"""
discovery_youtube.py — Real-time YouTube micro-influencer discovery.

API USED:
  YouTube Data API v3 (free tier: 10,000 units/day)
  Endpoint: search.list + channels.list
  Cost: Zero (standard Google free quota)

HOW IT WORKS:
  1. search.list(q=keyword, type=channel, regionCode=IN) → channel IDs
  2. channels.list(id=channel_ids) → subscriber counts, country, description
  3. Filter: Configurable subscriber range
  4. Return structured creator records

REQUIRED:
  Set YOUTUBE_API_KEY environment variable before running
"""

import sys
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path
from typing import List, Dict, Any, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import (
    YOUTUBE_API_KEY, MIN_FOLLOWERS, MAX_FOLLOWERS,
    MAX_RESULTS_PER_KEYWORD
)

YOUTUBE_SEARCH_URL   = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
YOUTUBE_VIDEOS_URL   = "https://www.googleapis.com/youtube/v3/videos"


def _http_get(url: str, params: dict) -> Optional[dict]:
    """Make HTTP GET request with error handling."""
    full_url = url + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(full_url, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8') if e.fp else ''
        print(f"    [HTTP {e.code} error] {error_body[:300]}")
        return None
    except Exception as e:
        print(f"    [HTTP error] {e}")
        return None


def search_youtube_channels(keyword: str, max_results: int = MAX_RESULTS_PER_KEYWORD) -> List[Dict]:
    """
    Search YouTube channels using the YouTube Data API v3.
    Returns REAL data from YouTube API.
    
    Raises:
        ValueError: If YOUTUBE_API_KEY is not set
    """
    # CRITICAL: Check if API key is configured
    if not YOUTUBE_API_KEY:
        raise ValueError(
            "\n" + "="*70 + "\n"
            "❌ YOUTUBE_API_KEY environment variable is NOT set!\n"
            "\n"
            "To get real YouTube data, you need to:\n"
            "1. Get a free API key from: https://console.cloud.google.com/\n"
            "2. Enable YouTube Data API v3\n"
            "3. Set environment variable:\n"
            "   Windows PowerShell: $env:YOUTUBE_API_KEY='your_key_here'\n"
            "   Windows CMD: set YOUTUBE_API_KEY=your_key_here\n"
            "   Mac/Linux: export YOUTUBE_API_KEY='your_key_here'\n"
            "="*70
        )
    
    print(f"    [INFO] Using YouTube API (key: {YOUTUBE_API_KEY[:4]}...{YOUTUBE_API_KEY[-4:]})")

    # Step 1: Search for CHANNELS (not videos) matching the keyword
    search_params = {
        "part":       "snippet",
        "q":          keyword,
        "type":       "channel",  # Changed from 'video' to 'channel' for better results
        "maxResults": min(max_results, 50),
        "key":        YOUTUBE_API_KEY,
    }
    
    print(f"    [API] Searching YouTube for channel: '{keyword}'")
    search_data = _http_get(YOUTUBE_SEARCH_URL, search_params)
    
    if not search_data:
        print(f"    [ERROR] No response from YouTube API for keyword: '{keyword}'")
        return []
    
    if "error" in search_data:
        error_msg = search_data['error'].get('message', 'Unknown error')
        print(f"    [API Error] {error_msg}")
        return []
    
    if "items" not in search_data or not search_data["items"]:
        print(f"    [INFO] No channels found for keyword: '{keyword}'")
        return []

    # Extract channel IDs from search results
    channel_ids = []
    for item in search_data["items"]:
        if "snippet" in item and "channelId" in item.get("id", {}):
            channel_ids.append(item["id"]["channelId"])
        elif "snippet" in item and "channelId" in item.get("snippet", {}):
            # Alternative structure
            channel_ids.append(item["snippet"]["channelId"])
    
    # Remove duplicates while preserving order
    channel_ids = list(dict.fromkeys(channel_ids))
    
    if not channel_ids:
        print(f"    [INFO] No channel IDs found for keyword: '{keyword}'")
        return []

    print(f"    [API] Found {len(channel_ids)} unique channels, fetching details...")

    # Step 2: Get channel details (subscriber counts, etc.)
    # Process in batches of 50 (API limit)
    all_results = []
    
    for i in range(0, len(channel_ids), 50):
        batch_ids = channel_ids[i:i+50]
        
        channel_params = {
            "part":  "snippet,statistics,brandingSettings",
            "id":    ",".join(batch_ids),
            "key":   YOUTUBE_API_KEY,
        }
        channel_data = _http_get(YOUTUBE_CHANNELS_URL, channel_params)
        
        if not channel_data or "items" not in channel_data:
            print(f"    [WARN] Failed to fetch batch {i//50 + 1}")
            continue
        
        all_results.extend(channel_data["items"])
    
    print(f"    [API] Retrieved {len(all_results)} channel profiles")

    # Step 3: Process and filter channels
    results = []
    filtered_subs_low = 0
    filtered_subs_high = 0
    filtered_country = 0
    
    for ch in all_results:
        stats = ch.get("statistics", {})
        snippet = ch.get("snippet", {})
        
        # Get subscriber count (handle missing or invalid data)
        subs_str = stats.get("subscriberCount", "0")
        try:
            subs = int(subs_str)
        except (ValueError, TypeError):
            print(f"    [WARN] Invalid subscriber count for {snippet.get('title', 'unknown')}")
            continue
        
        # Get country (may be missing)
        country = snippet.get("country", "")
        
        # Apply subscriber filters
        if subs < MIN_FOLLOWERS:
            filtered_subs_low += 1
            continue
        if subs > MAX_FOLLOWERS:
            filtered_subs_high += 1
            continue
        
        # Apply country filter (only if country is specified and not India)
        if country and country.upper() != "IN":
            filtered_country += 1
            continue
        
        # Get custom URL if available
        custom_url = None
        branding = ch.get("brandingSettings", {})
        if branding.get("channel", {}).get("customUrl"):
            custom_url = branding["channel"]["customUrl"]
        
        # Create creator record with REAL YouTube data
        creator = {
            "platform":         "YouTube",
            "channel_id":       ch["id"],
            "name":             snippet.get("title", "Unknown"),
            "username":         custom_url,
            "description":      snippet.get("description", ""),
            "follower_count":   subs,  # REAL subscriber count from API
            "video_count":      int(stats.get("videoCount", 0)),
            "view_count":       int(stats.get("viewCount", 0)),
            "country":          country or "IN",
            "profile_link":     f"https://youtube.com/channel/{ch['id']}",
            "thumbnail":        snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
            "discovery_keyword": keyword,
            "data_source":      "YouTube API v3",
        }
        
        # Use custom URL for profile link if available
        if custom_url:
            creator["profile_link"] = f"https://youtube.com/@{custom_url}"
        
        results.append(creator)
    
    # Print filtering statistics
    print(f"    [FILTER] Subscribers < {MIN_FOLLOWERS:,}: {filtered_subs_low} channels")
    print(f"    [FILTER] Subscribers > {MAX_FOLLOWERS:,}: {filtered_subs_high} channels")
    print(f"    [FILTER] Non-India channels: {filtered_country} channels")
    print(f"    [RESULT] Returning {len(results)} channels with real YouTube data")
    
    return results


def get_recent_video_details(channel_id: str, max_videos: int = 5) -> List[Dict]:
    """
    Fetch recent videos for a YouTube channel using REAL YouTube API data.
    
    Args:
        channel_id: YouTube channel ID
        max_videos: Maximum number of videos to fetch (default 5)
    
    Returns:
        List of video details with REAL view counts, likes, comments
    """
    if not YOUTUBE_API_KEY:
        raise ValueError("YOUTUBE_API_KEY not set. Cannot fetch video details.")
    
    # Search for recent videos from this channel
    params = {
        "part":       "snippet",
        "channelId":  channel_id,
        "type":       "video",
        "order":      "date",
        "maxResults": min(max_videos, 50),
        "key":        YOUTUBE_API_KEY,
    }
    data = _http_get(YOUTUBE_SEARCH_URL, params)
    
    if not data or "items" not in data:
        return []
    
    # Extract video IDs
    video_ids = []
    for item in data["items"]:
        if "id" in item and "videoId" in item["id"]:
            video_ids.append(item["id"]["videoId"])
    
    if not video_ids:
        return []
    
    # Get video statistics (real view counts, likes, comments)
    vid_params = {
        "part": "snippet,statistics",
        "id":   ",".join(video_ids),
        "key":  YOUTUBE_API_KEY,
    }
    vid_data = _http_get(YOUTUBE_VIDEOS_URL, vid_params)
    
    if not vid_data or "items" not in vid_data:
        return []
    
    # Process video data with REAL engagement metrics
    videos = []
    for v in vid_data["items"]:
        snip = v.get("snippet", {})
        stats = v.get("statistics", {})
        
        videos.append({
            "title":        snip.get("title", ""),
            "description":  snip.get("description", "")[:500],
            "tags":         snip.get("tags", [])[:10],
            "published":    snip.get("publishedAt", ""),
            "view_count":   int(stats.get("viewCount", 0)),
            "like_count":   int(stats.get("likeCount", 0)),
            "comment_count": int(stats.get("commentCount", 0)),
        })
    
    return videos