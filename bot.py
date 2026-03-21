#!/usr/bin/env python3
"""
Polymarket Trading Bot
======================
AI-powered deep research and trading recommendations for Polymarket prediction markets.

Usage:
    python bot.py                          # Run with defaults
    python bot.py --markets 20             # Analyze 20 markets
    python bot.py --categories politics    # Focus on specific categories
    python bot.py --min-volume 50000       # Only high-volume markets
    python bot.py --output report.md       # Save report to file
    python bot.py --no-research            # Skip AI research (fast mode)
"""

import os
import sys
import argparse
import json
from datetime import datetime
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

load_dotenv()

console = Console(width=220)

CATEGORIES = [
    "politics",
    "sports",
    "crypto",
    "economics",
    "entertainment",
    "science",
    "world",
    "pop culture",
]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Polymarket Research Bot - AI-powered trading recommendations",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--markets", "-m",
        type=int,
        default=int(os.getenv("MAX_MARKETS_TO_ANALYZE", 15)),
        help="Number of markets to analyze (default: 15)",
    )
    parser.add_argument(
        "--categories", "-c",
        nargs="+",
        choices=CATEGORIES + ["all"],
        default=["all"],
        help="Market categories to focus on",
    )
    parser.add_argument(
        "--min-volume",
        type=float,
        default=float(os.getenv("MIN_VOLUME_USD", 10000)),
        help="Minimum market volume in USD (default: 10000)",
    )
    parser.add_argument(
        "--min-liquidity",
        type=float,
        default=float(os.getenv("MIN_LIQUIDITY_USD", 5000)),
        help="Minimum liquidity in USD (default: 5000)",
    )
    parser.add_argument(
        "--top", "-t",
        type=int,
        default=5,
        help="Number of top recommendations to show in detail (default: 5)",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="Save full report to file (e.g., report.md)",
    )
    parser.add_argument(
        "--no-research",
        action="store_true",
        help="Skip AI research (just show market data)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON",
    )
    return parser.parse_args()


def check_api_key() -> str:
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key:
        console.print("[bold red]Error:[/bold red] ANTHROPIC_API_KEY not set.")
        console.print("Please set it in your .env file or environment:")
        console.print("  [cyan]export ANTHROPIC_API_KEY=your_key_here[/cyan]")
        console.print("  [dim]Get a key at: https://console.anthropic.com[/dim]")
        sys.exit(1)
    return key


def fetch_markets_with_progress(args) -> list:
    from polymarket_client import fetch_markets_diverse

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Fetching markets from Polymarket...", total=None)

        markets = fetch_markets_diverse(
            total=args.markets * 3,  # Fetch extra so we have buffer after filtering
            min_volume=args.min_volume,
            min_liquidity=args.min_liquidity,
        )

        progress.update(task, completed=True)

    return markets


def research_markets_with_progress(markets, api_key, news_api_key, max_markets):
    from research_engine import ResearchEngine

    engine = ResearchEngine(anthropic_api_key=api_key, news_api_key=news_api_key)

    console.print(f"\n[bold cyan]Starting deep research on {min(len(markets), max_markets)} markets...[/bold cyan]")
    console.print("[dim]Using Claude claude-opus-4-6 for analysis — this may take a few minutes[/dim]\n")

    reports = engine.research_batch(markets, max_markets=max_markets, verbose=True)
    return reports


def save_report(reports, output_path: str):
    """Save a markdown report to file."""
    from research_engine import ResearchReport

    lines = [
        f"# Polymarket Research Report",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Markets analyzed: {len(reports)}",
        "",
        "---",
        "",
        "## Summary Table",
        "",
        "| # | Question | Market % | True % | Edge | Action | Risk | Volume |",
        "|---|----------|----------|--------|------|--------|------|--------|",
    ]

    for i, r in enumerate(reports, 1):
        q = r.market.question[:60].replace("|", "\\|")
        lines.append(
            f"| {i} | {q} | {r.current_price*100:.1f}% | "
            f"{r.recommended_price*100:.1f}% | {r.edge*100:+.1f}% | "
            f"{r.action} | {r.risk_level} | ${r.market.volume:,.0f} |"
        )

    lines += ["", "---", "", "## Detailed Analysis", ""]

    for i, r in enumerate(reports, 1):
        lines += [
            f"### {i}. {r.market.question}",
            "",
            f"**Action:** {r.action}  ",
            f"**Market Price:** {r.current_price*100:.1f}%  ",
            f"**True Probability:** {r.recommended_price*100:.1f}%  ",
            f"**Edge:** {r.edge*100:+.1f}%  ",
            f"**Confidence:** {r.confidence*100:.0f}%  ",
            f"**Risk:** {r.risk_level}  ",
            f"**Volume:** ${r.market.volume:,.0f}  ",
            f"**URL:** {r.market.url}",
            "",
            f"**Summary:** {r.summary}",
            "",
            "**Key Factors:**",
        ]
        for f in r.key_factors:
            lines.append(f"- {f}")

        lines += [
            "",
            f"**Bull Case:** {r.bull_case}",
            "",
            f"**Bear Case:** {r.bear_case}",
            "",
            f"**Reasoning:** {r.reasoning}",
            "",
            "---",
            "",
        ]

    with open(output_path, "w") as f:
        f.write("\n".join(lines))

    console.print(f"\n[green]Report saved to:[/green] {output_path}")


def output_json(reports):
    data = []
    for r in reports:
        data.append({
            "question": r.market.question,
            "category": r.market.category,
            "url": r.market.url,
            "outcomes": r.market.outcomes,
            "outcome_prices": r.market.outcome_prices,
            "volume": r.market.volume,
            "liquidity": r.market.liquidity,
            "action": r.action,
            "recommended_outcome": r.recommended_outcome,
            "current_price": r.current_price,
            "true_probability": r.recommended_price,
            "edge": r.edge,
            "confidence": r.confidence,
            "risk_level": r.risk_level,
            "summary": r.summary,
            "key_factors": r.key_factors,
            "bull_case": r.bull_case,
            "bear_case": r.bear_case,
            "reasoning": r.reasoning,
            "data_points": r.data_points,
        })
    print(json.dumps(data, indent=2))


def show_markets_only(markets):
    """Show raw market data without AI research."""
    console.print()
    for i, m in enumerate(markets, 1):
        yes_p = m.outcome_prices[0] if m.outcome_prices else 0
        no_p = m.outcome_prices[1] if len(m.outcome_prices) > 1 else 1 - yes_p
        ends = m.end_date[:10] if m.end_date else "—"
        console.print(f"[bold cyan]{i:2}.[/bold cyan] {m.question}")
        console.print(
            f"    YES=[green]{yes_p*100:.1f}%[/green]  "
            f"NO=[red]{no_p*100:.1f}%[/red]  "
            f"Vol=${m.volume/1000:.0f}K  Liq=${m.liquidity/1000:.0f}K  "
            f"Ends={ends}  [dim]{m.url}[/dim]"
        )
        console.print()


def main():
    args = parse_args()

    from display import print_banner, print_market_summary_table, print_top_recommendations, print_portfolio_summary

    print_banner()

    # Check API key (only needed for research)
    api_key = None
    if not args.no_research:
        api_key = check_api_key()

    news_api_key = os.getenv("NEWS_API_KEY")

    # Step 1: Fetch markets
    console.print("[bold]Step 1:[/bold] Fetching markets from Polymarket API...")
    markets = fetch_markets_with_progress(args)

    if not markets:
        console.print("[bold red]No markets found matching your criteria.[/bold red]")
        console.print("Try lowering --min-volume or --min-liquidity thresholds.")
        sys.exit(1)

    console.print(f"[green]✓[/green] Found {len(markets)} markets matching criteria")

    if args.no_research:
        show_markets_only(markets[: args.markets])
        return

    # Step 2: Deep research
    console.print(f"\n[bold]Step 2:[/bold] Running deep AI research...")
    reports = research_markets_with_progress(markets, api_key, news_api_key, args.markets)

    if args.json:
        output_json(reports)
        return

    # Step 3: Display results
    console.print(f"\n[green]✓[/green] Research complete for {len(reports)} markets")
    console.print()

    print_market_summary_table(reports)
    print_top_recommendations(reports, top_n=args.top)
    print_portfolio_summary(reports)

    # Optional: save report
    if args.output:
        save_report(reports, args.output)


if __name__ == "__main__":
    main()
