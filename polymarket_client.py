"""
Polymarket API Client
Fetches markets, prices, and order book data from Polymarket's public APIs.
"""

import json
import requests
import time
from typing import Optional
from dataclasses import dataclass, field


GAMMA_API = "https://gamma-api.polymarket.com"
CLOB_API = "https://clob.polymarket.com"

HEADERS = {
    "User-Agent": "PolymarketResearchBot/1.0",
    "Accept": "application/json",
}


def _parse_json_field(value, default=None):
    """Parse a field that might be a JSON string or already a list/dict."""
    if default is None:
        default = []
    if isinstance(value, (list, dict)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except Exception:
            return default
    return default


def _to_float(value, default=0.0) -> float:
    try:
        return float(value) if value is not None else default
    except (ValueError, TypeError):
        return default


@dataclass
class Market:
    condition_id: str
    question: str
    description: str
    category: str
    end_date: str
    volume: float
    liquidity: float
    outcomes: list[str]
    outcome_prices: list[float]
    clob_token_ids: list[str]
    active: bool
    closed: bool
    slug: str
    url: str

    def best_outcome(self) -> tuple[str, float]:
        if not self.outcomes or not self.outcome_prices:
            return ("Unknown", 0.0)
        best_idx = self.outcome_prices.index(max(self.outcome_prices))
        return (self.outcomes[best_idx], self.outcome_prices[best_idx])

    def implied_probability(self, outcome_idx: int) -> float:
        if outcome_idx < len(self.outcome_prices):
            return self.outcome_prices[outcome_idx]
        return 0.0

    def summary(self) -> str:
        lines = [f"Q: {self.question}"]
        for i, (o, p) in enumerate(zip(self.outcomes, self.outcome_prices)):
            lines.append(f"  {o}: {p*100:.1f}%")
        lines.append(f"  Volume: ${self.volume:,.0f} | Liquidity: ${self.liquidity:,.0f}")
        lines.append(f"  Ends: {self.end_date[:10] if self.end_date else 'N/A'}")
        return "\n".join(lines)


def _parse_market(item: dict) -> Optional["Market"]:
    """Parse a raw API market dict into a Market object."""
    try:
        outcomes = _parse_json_field(item.get("outcomes"), [])
        prices_raw = _parse_json_field(item.get("outcomePrices"), [])
        outcome_prices = [_to_float(p) for p in prices_raw]
        clob_ids = _parse_json_field(item.get("clobTokenIds"), [])

        volume = _to_float(item.get("volumeNum", item.get("volume")))
        liquidity = _to_float(item.get("liquidityNum", item.get("liquidity")))

        slug = item.get("slug", "")
        question = item.get("question", "")
        if not question or not outcomes:
            return None

        return Market(
            condition_id=item.get("conditionId", ""),
            question=question,
            description=item.get("description", ""),
            category=item.get("category", "General"),
            end_date=item.get("endDate", item.get("endDateIso", "")),
            volume=volume,
            liquidity=liquidity,
            outcomes=outcomes,
            outcome_prices=outcome_prices,
            clob_token_ids=clob_ids,
            active=item.get("active", True),
            closed=item.get("closed", False),
            slug=slug,
            url=f"https://polymarket.com/event/{slug}",
        )
    except Exception:
        return None


def _get(url: str, params: dict = None, retries: int = 3) -> Optional[dict | list]:
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=15)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            if attempt == retries - 1:
                print(f"  [warn] Failed to fetch {url}: {e}")
                return None
            time.sleep(2 ** attempt)
    return None


def fetch_markets(
    limit: int = 100,
    min_volume: float = 5000,
    min_liquidity: float = 1000,
    offset: int = 0,
) -> list[Market]:
    """Fetch top markets from Polymarket Gamma API sorted by volume."""
    params = {
        "active": "true",
        "closed": "false",
        "limit": min(limit, 100),
        "_order": "volumeNum",
        "_sort": "desc",
        "offset": offset,
    }

    data = _get(f"{GAMMA_API}/markets", params=params)
    if not data:
        return []

    markets = []
    for item in data:
        volume = _to_float(item.get("volumeNum", item.get("volume")))
        liquidity = _to_float(item.get("liquidityNum", item.get("liquidity")))
        if volume < min_volume or liquidity < min_liquidity:
            continue
        market = _parse_market(item)
        if market:
            markets.append(market)

    return markets


def fetch_markets_diverse(
    total: int = 50,
    min_volume: float = 5000,
    min_liquidity: float = 1000,
) -> list[Market]:
    """
    Fetch a diverse set of markets by pulling multiple pages and combining.
    Returns markets sorted by volume descending.
    """
    all_items = []
    seen_ids = set()

    # Pull multiple pages to get diversity
    for offset in [0, 100, 200, 300]:
        params = {
            "active": "true",
            "closed": "false",
            "limit": 100,
            "_order": "volumeNum",
            "_sort": "desc",
            "offset": offset,
        }
        data = _get(f"{GAMMA_API}/markets", params=params)
        if not data:
            break
        for item in data:
            cid = item.get("conditionId", item.get("id", ""))
            if cid and cid not in seen_ids:
                seen_ids.add(cid)
                all_items.append(item)
        if len(data) < 100:
            break  # Last page

    # Filter and parse
    markets = []
    for item in all_items:
        volume = _to_float(item.get("volumeNum", item.get("volume")))
        liquidity = _to_float(item.get("liquidityNum", item.get("liquidity")))
        if volume < min_volume or liquidity < min_liquidity:
            continue
        market = _parse_market(item)
        if market:
            markets.append(market)

    # Sort by volume
    markets.sort(key=lambda m: m.volume, reverse=True)
    return markets[:total]


def fetch_price_history(token_id: str, interval: str = "1d") -> Optional[list]:
    """Fetch recent price history for a CLOB token."""
    data = _get(
        f"{CLOB_API}/prices-history",
        params={"token_id": token_id, "interval": interval, "fidelity": 1},
    )
    if data and "history" in data:
        return data["history"]
    return None


def fetch_orderbook(token_id: str) -> Optional[dict]:
    """Fetch the order book for a CLOB token."""
    return _get(f"{CLOB_API}/book", params={"token_id": token_id})
