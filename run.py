"""
run.py — CLI entry point for the Influencer Intelligence System.

USAGE:
    # Interactive mode (prompts for industry and brand)
    python run.py

    # Full arguments
    python run.py --industry beauty --brand "GlowLab India" --keywords "skincare India" "affordable beauty"

    # Evaluation / demo mode (runs all industries)
    python run.py --demo

    # Live outreach (not dry run)
    python run.py --industry finance --brand "ClearTax" --send
"""

import sys
import argparse
import json
from pathlib import Path

# Path setup
_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "src"))

from config import INDUSTRY_KEYWORDS
from pipeline import run_pipeline, print_summary


def interactive_mode():
    """Prompt user for runtime inputs."""
    print("\n" + "="*60)
    print("  INFLUENCER INTELLIGENCE SYSTEM — Interactive Mode")
    print("="*60)

    industries = list(INDUSTRY_KEYWORDS.keys())
    print(f"\nAvailable industries: {', '.join(industries)}")
    industry = input("Enter industry (or custom): ").strip().lower() or "education"

    brand = input("Enter brand name: ").strip() or "Sample Brand"
    brand_desc = input("Enter brand description (1 line): ").strip() or f"A leading {industry} brand in India"

    kw_input = input(f"Enter custom keywords (comma-separated, or ENTER for defaults): ").strip()
    custom_kws = [k.strip() for k in kw_input.split(",") if k.strip()] if kw_input else None

    max_c = input("Max creators to find (default 15): ").strip()
    max_creators = int(max_c) if max_c.isdigit() else 15

    return {
        "industry":          industry,
        "brand_name":        brand,
        "brand_description": brand_desc,
        "custom_keywords":   custom_kws,
        "max_creators":      max_creators,
        "dry_run":           True,
    }


def demo_mode():
    """Run a demonstration with education industry."""
    print("\n[DEMO MODE] Running education industry pipeline...")
    return {
        "industry":          "education",
        "brand_name":        "SPARK Olympiads",
        "brand_description": "India's leading olympiad preparation platform for students in grades 3–12",
        "custom_keywords":   None,
        "max_creators":      12,
        "dry_run":           True,
    }


def main():
    parser = argparse.ArgumentParser(description="Influencer Intelligence System")
    parser.add_argument("--industry",   type=str, help="Industry category")
    parser.add_argument("--brand",      type=str, help="Brand name")
    parser.add_argument("--desc",       type=str, default="", help="Brand description")
    parser.add_argument("--keywords",   nargs="+", help="Custom keywords")
    parser.add_argument("--max",        type=int, default=15, help="Max creators")
    parser.add_argument("--send",       action="store_true", help="Actually send outreach (not dry run)")
    parser.add_argument("--demo",       action="store_true", help="Run demo with education industry")
    parser.add_argument("--json-only",  action="store_true", help="Output JSON only")
    args = parser.parse_args()

    if args.demo:
        config = demo_mode()
    elif args.industry and args.brand:
        config = {
            "industry":          args.industry.lower(),
            "brand_name":        args.brand,
            "brand_description": args.desc or f"A {args.industry} brand in India",
            "custom_keywords":   args.keywords,
            "max_creators":      args.max,
            "dry_run":           not args.send,
        }
    else:
        config = interactive_mode()

    # Run pipeline
    output = run_pipeline(**config, verbose=not args.json_only)

    if args.json_only:
        print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        print_summary(output)
        print(f"\nFull output saved to: output/")


if __name__ == "__main__":
    main()