"""
config.py — All configuration, constants, and industry keyword maps.
"""

import os

# ── API Keys (set via environment variables, never hardcoded) ─────────────────
YOUTUBE_API_KEY  = os.getenv("YOUTUBE_API_KEY", "")
OPENAI_API_KEY   = os.getenv("OPENAI_API_KEY", "")
INSTAGRAM_TOKEN  = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")

# ── Discovery filters ─────────────────────────────────────────────────────────
MIN_FOLLOWERS    = 5_000
MAX_FOLLOWERS    = 10_000_000_000
TARGET_REGION    = "India"
MAX_RESULTS_PER_KEYWORD = 10

# ── Outreach constraints ──────────────────────────────────────────────────────
EMAIL_MIN_WORDS  = 60
EMAIL_MAX_WORDS  = 90
DM_MIN_WORDS     = 15
DM_MAX_WORDS     = 30

# ── Industry keyword library (runtime extensible) ─────────────────────────────
INDUSTRY_KEYWORDS = {
    "education": [
        "olympiad preparation India",
        "CBSE math tricks",
        "student competitions India",
        "olympiad coaching",
        "reasoning aptitude kids India",
        "competitive exam prep India",
    ],
    "beauty": [
        "skincare routine India",
        "affordable makeup India",
        "dermatologist skincare tips",
        "Indian skin tone makeup",
        "budget beauty products India",
    ],
    "finance": [
        "personal finance India",
        "SIP investing basics",
        "credit card hacks India",
        "stock market beginners India",
        "budgeting tips India",
    ],
    "lifestyle": [
        "Indian lifestyle vlog",
        "sustainable living India",
        "minimalism India",
        "work from home India",
    ],
    "health": [
        "yoga for beginners India",
        "Indian diet nutrition",
        "mental health India",
        "home workout India",
    ],
    "d2c": [
        "Indian homegrown brands",
        "D2C product review India",
        "small business India",
        "startup product unboxing India",
    ],
}

# ── Creator segmentation rules (keyword signals → segment name) ───────────────
SEGMENT_RULES = {
    "education": {
        "Olympiad Preparation":       ["olympiad", "competition", "competitive exam"],
        "Reasoning & Aptitude":       ["reasoning", "aptitude", "logical", "mental ability"],
        "Exam Strategy & Tips":       ["cbse", "board exam", "study tips", "revision", "marks"],
    },
    "beauty": {
        "Skincare Educators":         ["skincare", "dermatologist", "moisturizer", "serum", "skin"],
        "Makeup Tutorial Creators":   ["makeup", "eyeshadow", "foundation", "lipstick", "tutorial"],
        "Product Review Creators":    ["review", "haul", "affordable", "budget", "worth it"],
    },
    "finance": {
        "Investment Educators":       ["sip", "mutual fund", "stock", "invest", "portfolio"],
        "Budgeting Advisors":         ["budget", "saving", "expense", "salary", "frugal"],
        "Credit & Debt Literacy":     ["credit card", "loan", "emi", "credit score", "debt"],
    },
    "lifestyle": {
        "Vlog & Daily Life":          ["vlog", "day in life", "routine", "daily"],
        "Sustainable Living":         ["sustainable", "eco", "green", "minimalist", "zero waste"],
        "Work & Productivity":        ["productivity", "work from home", "remote", "freelance"],
    },
    "health": {
        "Yoga & Fitness":             ["yoga", "workout", "exercise", "fitness", "gym"],
        "Nutrition & Diet":           ["diet", "nutrition", "healthy eating", "weight loss", "food"],
        "Mental Wellness":            ["mental health", "anxiety", "meditation", "mindfulness"],
    },
    "d2c": {
        "Product Reviewers":          ["review", "unboxing", "honest review", "testing"],
        "Small Business Advocates":   ["small business", "homegrown", "startup", "indian brand"],
        "Lifestyle Shoppers":         ["haul", "shopping", "try on", "worth buying"],
    },
}

# ── Brand collaboration strategy map ─────────────────────────────────────────
COLLAB_STRATEGIES = {
    "Olympiad Preparation":     ["paid sponsorship", "affiliate program", "barter collaboration"],
    "Reasoning & Aptitude":     ["UGC partnership", "product trial", "affiliate program"],
    "Exam Strategy & Tips":     ["barter collaboration", "ambassador program", "paid sponsorship"],
    "Skincare Educators":       ["product trial", "paid sponsorship", "ambassador program"],
    "Makeup Tutorial Creators": ["paid sponsorship", "UGC partnership", "barter collaboration"],
    "Product Review Creators":  ["affiliate program", "product trial", "barter collaboration"],
    "Investment Educators":     ["affiliate program", "paid sponsorship", "UGC partnership"],
    "Budgeting Advisors":       ["affiliate program", "barter collaboration", "ambassador program"],
    "Credit & Debt Literacy":   ["affiliate program", "paid sponsorship"],
    "Vlog & Daily Life":        ["barter collaboration", "UGC partnership", "product trial"],
    "Sustainable Living":       ["ambassador program", "barter collaboration", "product trial"],
    "Work & Productivity":      ["paid sponsorship", "affiliate program", "UGC partnership"],
    "Yoga & Fitness":           ["product trial", "ambassador program", "paid sponsorship"],
    "Nutrition & Diet":         ["affiliate program", "product trial", "barter collaboration"],
    "Mental Wellness":          ["ambassador program", "barter collaboration", "UGC partnership"],
    "Product Reviewers":        ["affiliate program", "product trial", "UGC partnership"],
    "Small Business Advocates": ["ambassador program", "paid sponsorship", "barter collaboration"],
    "Lifestyle Shoppers":       ["affiliate program", "UGC partnership", "product trial"],
}