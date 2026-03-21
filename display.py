"""
Rich display module for Polymarket Bot output.
"""

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.columns import Columns
from rich import box
from rich.progress import Progress, SpinnerColumn, TextColumn
from research_engine import ResearchReport

console = Console(width=220)

ACTION_COLORS = {
    "BUY_YES": "bold green",
    "BUY_NO": "bold red",
    "HOLD": "yellow",
    "SKIP": "dim",
}

RISK_COLORS = {
    "LOW": "green",
    "MEDIUM": "yellow",
    "HIGH": "red",
}


def print_banner():
    console.print()
    console.rule("[bold cyan]POLYMARKET RESEARCH BOT[/bold cyan]")
    console.print(
        "[dim]AI-powered deep research & trading recommendations[/dim]",
        justify="center",
    )
    console.print()


def print_market_summary_table(reports: list[ResearchReport]):
    """Print a high-level summary table of all analyzed markets."""
    table = Table(
        title="Market Analysis Summary",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold magenta",
        show_lines=True,
        expand=True,
    )

    table.add_column("#", style="dim", width=3, justify="right")
    table.add_column("Question", min_width=30, max_width=50)
    table.add_column("Category", width=12)
    table.add_column("Market\nPrice", width=8, justify="right")
    table.add_column("True\nProb.", width=8, justify="right")
    table.add_column("Edge", width=7, justify="right")
    table.add_column("Confidence", width=10, justify="center")
    table.add_column("Action", width=12, justify="center")
    table.add_column("Risk", width=8, justify="center")
    table.add_column("Volume", width=10, justify="right")

    for i, r in enumerate(reports, 1):
        q = r.market.question
        if len(q) > 60:
            q = q[:57] + "..."

        action_style = ACTION_COLORS.get(r.action, "white")
        risk_style = RISK_COLORS.get(r.risk_level, "white")

        edge_str = f"{r.edge*100:+.1f}%"
        edge_style = "green" if r.edge > 0.05 else "red" if r.edge < -0.05 else "yellow"

        conf_bar = _confidence_bar(r.confidence)

        table.add_row(
            str(i),
            q,
            r.market.category[:12] if r.market.category else "—",
            f"{r.current_price*100:.1f}%",
            f"{r.recommended_price*100:.1f}%",
            f"[{edge_style}]{edge_str}[/{edge_style}]",
            conf_bar,
            f"[{action_style}]{r.action}[/{action_style}]",
            f"[{risk_style}]{r.risk_level}[/{risk_style}]",
            f"${r.market.volume/1000:.0f}K",
        )

    console.print(table)


def _confidence_bar(confidence: float) -> str:
    filled = int(confidence * 5)
    bar = "█" * filled + "░" * (5 - filled)
    pct = int(confidence * 100)
    color = "green" if confidence >= 0.7 else "yellow" if confidence >= 0.5 else "red"
    return f"[{color}]{bar}[/{color}] {pct}%"


def print_top_recommendations(reports: list[ResearchReport], top_n: int = 5):
    """Print detailed analysis for the top recommendations."""
    actionable = [r for r in reports if r.action in ("BUY_YES", "BUY_NO")][:top_n]
    if not actionable:
        console.print("[yellow]No strong actionable recommendations found.[/yellow]")
        return

    console.print()
    console.rule(f"[bold green]TOP {len(actionable)} RECOMMENDATIONS — DETAILED ANALYSIS[/bold green]")

    for i, r in enumerate(actionable, 1):
        _print_detailed_report(i, r)


def _print_detailed_report(rank: int, r: ResearchReport):
    action_color = ACTION_COLORS.get(r.action, "white")
    risk_color = RISK_COLORS.get(r.risk_level, "white")

    # Header
    console.print()
    header = Text()
    header.append(f"#{rank} ", style="bold dim")
    header.append(r.market.question, style="bold white")
    console.print(Panel(header, style="bold"))

    # Stats row
    stats_text = (
        f"[cyan]Market Price:[/cyan] {r.current_price*100:.1f}%  "
        f"[cyan]True Probability:[/cyan] {r.recommended_price*100:.1f}%  "
        f"[cyan]Edge:[/cyan] {r.edge*100:+.1f}%  "
        f"[cyan]Confidence:[/cyan] {r.confidence*100:.0f}%  "
        f"[cyan]Risk:[/cyan] [{risk_color}]{r.risk_level}[/{risk_color}]  "
        f"[cyan]Volume:[/cyan] ${r.market.volume:,.0f}"
    )
    console.print(stats_text)
    console.print(
        f"  [bold {action_color}]RECOMMENDATION: {r.action}[/bold {action_color}]  "
        f"[dim]→ Buy [{r.recommended_outcome}] at {r.current_price*100:.1f}¢[/dim]"
    )

    console.print()
    console.print("[bold]Summary:[/bold]")
    console.print(f"  {r.summary}")

    if r.key_factors:
        console.print()
        console.print("[bold]Key Factors:[/bold]")
        for f in r.key_factors:
            console.print(f"  • {f}")

    if r.data_points:
        console.print()
        console.print("[bold]Key Data Points:[/bold]")
        for dp in r.data_points:
            console.print(f"  [cyan]→[/cyan] {dp}")

    console.print()
    console.print("[bold green]Bull Case:[/bold green]")
    console.print(f"  {r.bull_case}")

    console.print()
    console.print("[bold red]Bear Case:[/bold red]")
    console.print(f"  {r.bear_case}")

    console.print()
    console.print("[bold]AI Reasoning:[/bold]")
    console.print(f"  {r.reasoning}")

    if r.market.url:
        console.print()
        console.print(f"  [dim]Link: {r.market.url}[/dim]")

    if r.sources:
        console.print()
        console.print("[dim]Sources:[/dim]")
        for s in r.sources[:3]:
            console.print(f"  [dim]• {s}[/dim]")

    console.print()
    console.rule(style="dim")


def print_portfolio_summary(reports: list[ResearchReport]):
    """Print a final portfolio-level summary."""
    buy_yes = [r for r in reports if r.action == "BUY_YES"]
    buy_no = [r for r in reports if r.action == "BUY_NO"]
    hold = [r for r in reports if r.action == "HOLD"]
    skip = [r for r in reports if r.action == "SKIP"]

    console.print()
    console.rule("[bold]PORTFOLIO OVERVIEW[/bold]")
    console.print()

    table = Table(box=box.SIMPLE, show_header=False)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")

    table.add_row("Markets Analyzed", str(len(reports)))
    table.add_row("BUY YES signals", f"[green]{len(buy_yes)}[/green]")
    table.add_row("BUY NO signals", f"[red]{len(buy_no)}[/red]")
    table.add_row("HOLD", f"[yellow]{len(hold)}[/yellow]")
    table.add_row("SKIP / Insufficient Data", f"[dim]{len(skip)}[/dim]")

    if buy_yes + buy_no:
        avg_edge = sum(abs(r.edge) for r in buy_yes + buy_no) / len(buy_yes + buy_no)
        avg_conf = sum(r.confidence for r in buy_yes + buy_no) / len(buy_yes + buy_no)
        table.add_row("Avg Edge (actionable)", f"{avg_edge*100:.1f}%")
        table.add_row("Avg Confidence (actionable)", f"{avg_conf*100:.0f}%")

    console.print(table)

    console.print()
    console.print("[bold yellow]DISCLAIMER:[/bold yellow]")
    console.print(
        "[dim]This bot provides research and analysis only. Prediction markets are risky.\n"
        "Past performance does not guarantee future results. Never bet more than you can\n"
        "afford to lose. Always do your own additional research before placing any bets.[/dim]"
    )
    console.print()
