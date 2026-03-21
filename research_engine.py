"""
Deep Research Engine
Uses Claude AI and web sources to research each Polymarket question thoroughly.
"""

import os
import re
import time
import requests
from typing import Optional
from dataclasses import dataclass, field
import anthropic
from polymarket_client import Market


@dataclass
class ResearchReport:
    market: Market
    summary: str
    key_factors: list[str]
    bull_case: str
    bear_case: str
    data_points: list[str]
    confidence: float  # 0-1
    recommended_outcome: str
    recommended_price: float  # what we think the TRUE probability is
    current_price: float      # what market says
    edge: float               # recommended_price - current_price (positive = undervalued YES)
    action: str               # BUY_YES, BUY_NO, SELL_YES, SELL_NO, HOLD, SKIP
    reasoning: str
    risk_level: str           # LOW, MEDIUM, HIGH
    sources: list[str] = field(default_factory=list)


def _search_news(query: str, api_key: Optional[str] = None) -> list[dict]:
    """Search for news articles using NewsAPI or fallback to DuckDuckGo."""
    articles = []

    # Try NewsAPI if key provided
    if api_key:
        try:
            r = requests.get(
                "https://newsapi.org/v2/everything",
                params={
                    "q": query,
                    "apiKey": api_key,
                    "pageSize": 5,
                    "sortBy": "publishedAt",
                    "language": "en",
                },
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                articles = data.get("articles", [])[:5]
        except Exception:
            pass

    return articles


def _format_news_context(articles: list[dict]) -> str:
    if not articles:
        return ""
    lines = ["Recent news articles:"]
    for a in articles:
        title = a.get("title", "")
        source = a.get("source", {}).get("name", "")
        desc = a.get("description", "")
        pub = a.get("publishedAt", "")[:10]
        lines.append(f"- [{pub}] {title} ({source}): {desc}")
    return "\n".join(lines)


class ResearchEngine:
    def __init__(self, anthropic_api_key: str, news_api_key: Optional[str] = None):
        self.client = anthropic.Anthropic(api_key=anthropic_api_key)
        self.news_api_key = news_api_key
        self.model = "claude-opus-4-6"

    def research_market(self, market: Market, verbose: bool = True) -> ResearchReport:
        """Conduct deep research on a single market and generate a recommendation."""
        if verbose:
            print(f"    Researching: {market.question[:70]}...")

        # Build outcome/price context
        outcome_context = "\n".join(
            f"  - {o}: {p*100:.1f}% (${p:.3f})"
            for o, p in zip(market.outcomes, market.outcome_prices)
        )

        # Try to get news
        news_articles = _search_news(market.question, self.news_api_key)
        news_context = _format_news_context(news_articles)

        # Price history summary if available
        price_trend = ""
        from polymarket_client import fetch_price_history  # noqa
        if market.clob_token_ids:
            hist = fetch_price_history(market.clob_token_ids[0])
            if hist and len(hist) >= 2:
                first_p = hist[0].get("p", 0)
                last_p = hist[-1].get("p", 0)
                delta = (last_p - first_p) * 100
                price_trend = f"Price trend (YES): {first_p*100:.1f}% → {last_p*100:.1f}% ({delta:+.1f}pp over last 24h)"

        # Comprehensive research prompt
        system_prompt = """You are an elite prediction market analyst and research expert. Your job is to:
1. Analyze prediction market questions with deep, rigorous research
2. Consider base rates, historical precedents, current evidence, and expert consensus
3. Identify potential mispricings (market inefficiencies)
4. Give clear, actionable trading recommendations with edge calculations

You are known for:
- Using Bayesian reasoning and calibrated probability estimates
- Identifying information that markets may have missed
- Being intellectually honest about uncertainty
- Giving specific, actionable recommendations

Always output in the exact JSON format requested. Be thorough but focused."""

        user_prompt = f"""Analyze this Polymarket prediction market question with deep research:

MARKET QUESTION: {market.question}

DESCRIPTION: {market.description[:500] if market.description else 'N/A'}

CATEGORY: {market.category}
RESOLUTION DATE: {market.end_date[:10] if market.end_date else 'Unknown'}
TRADING VOLUME: ${market.volume:,.0f}
LIQUIDITY: ${market.liquidity:,.0f}

CURRENT MARKET PRICES (implied probabilities):
{outcome_context}

{price_trend}

{news_context}

Conduct thorough research and analysis. Think deeply about:
1. What is the actual probability of each outcome based on all available evidence?
2. What do historical base rates suggest?
3. What key factors would move the needle?
4. Is the market price efficient or is there an edge?
5. What's the strongest bull and bear case?

Return ONLY a valid JSON object (no markdown, no extra text) with exactly this structure:
{{
  "summary": "2-3 sentence overview of the situation",
  "key_factors": ["factor 1", "factor 2", "factor 3", "factor 4", "factor 5"],
  "bull_case": "Detailed argument for YES outcome",
  "bear_case": "Detailed argument for NO outcome",
  "data_points": ["specific data point 1", "data point 2", "data point 3"],
  "true_probability_yes": 0.XX,
  "confidence": 0.XX,
  "reasoning": "Your detailed reasoning for the probability estimate and trading recommendation",
  "risk_level": "LOW|MEDIUM|HIGH",
  "action": "BUY_YES|BUY_NO|HOLD|SKIP",
  "action_reasoning": "Why this specific action at this price"
}}

For action:
- BUY_YES: True probability significantly higher than market price for YES (edge > 5%)
- BUY_NO: True probability significantly lower than market price for YES (edge < -5%)
- HOLD: Market is fairly priced, or edge is small
- SKIP: Insufficient information, too risky, or near resolution"""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                messages=[{"role": "user", "content": user_prompt}],
                system=system_prompt,
            )

            raw = response.content[0].text.strip()

            # Extract JSON if wrapped in markdown
            if "```" in raw:
                match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", raw)
                if match:
                    raw = match.group(1)

            import json
            data = json.loads(raw)

            yes_price = market.outcome_prices[0] if market.outcome_prices else 0.5
            true_prob = float(data.get("true_probability_yes", yes_price))
            edge = true_prob - yes_price

            # Determine action
            action = data.get("action", "HOLD")
            if action not in ("BUY_YES", "BUY_NO", "HOLD", "SKIP"):
                if edge > 0.05:
                    action = "BUY_YES"
                elif edge < -0.05:
                    action = "BUY_NO"
                else:
                    action = "HOLD"

            # Determine recommended outcome label
            if action == "BUY_YES":
                rec_outcome = market.outcomes[0] if market.outcomes else "YES"
            elif action == "BUY_NO":
                rec_outcome = market.outcomes[1] if len(market.outcomes) > 1 else "NO"
            else:
                rec_outcome = "HOLD"

            return ResearchReport(
                market=market,
                summary=data.get("summary", ""),
                key_factors=data.get("key_factors", []),
                bull_case=data.get("bull_case", ""),
                bear_case=data.get("bear_case", ""),
                data_points=data.get("data_points", []),
                confidence=float(data.get("confidence", 0.5)),
                recommended_outcome=rec_outcome,
                recommended_price=true_prob,
                current_price=yes_price,
                edge=edge,
                action=action,
                reasoning=data.get("reasoning", "") + "\n\n" + data.get("action_reasoning", ""),
                risk_level=data.get("risk_level", "MEDIUM"),
                sources=[a.get("url", "") for a in news_articles if a.get("url")],
            )

        except Exception as e:
            # Fallback report on error
            yes_price = market.outcome_prices[0] if market.outcome_prices else 0.5
            return ResearchReport(
                market=market,
                summary=f"Research failed: {e}",
                key_factors=[],
                bull_case="N/A",
                bear_case="N/A",
                data_points=[],
                confidence=0.0,
                recommended_outcome="SKIP",
                recommended_price=yes_price,
                current_price=yes_price,
                edge=0.0,
                action="SKIP",
                reasoning=f"Error during research: {e}",
                risk_level="HIGH",
            )

    def research_batch(
        self,
        markets: list[Market],
        max_markets: int = 15,
        verbose: bool = True,
    ) -> list[ResearchReport]:
        """Research multiple markets and return sorted recommendations."""
        reports = []
        markets_to_research = markets[:max_markets]

        if verbose:
            print(f"\n  Researching {len(markets_to_research)} markets with Claude {self.model}...")

        for i, market in enumerate(markets_to_research):
            if verbose:
                print(f"  [{i+1}/{len(markets_to_research)}] ", end="", flush=True)
            report = self.research_market(market, verbose=verbose)
            reports.append(report)
            # Rate limiting
            if i < len(markets_to_research) - 1:
                time.sleep(0.5)

        # Sort by absolute edge (best opportunities first)
        reports.sort(key=lambda r: (r.action != "SKIP", abs(r.edge) * r.confidence), reverse=True)
        return reports
