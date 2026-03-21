# Polymarket Research Bot

An AI-powered prediction market research and trading recommendation bot for [Polymarket](https://polymarket.com).

## Features

- **Deep AI Research**: Uses Claude claude-opus-4-6 to analyze each market with rigorous reasoning
- **Multi-category Coverage**: Politics, sports, crypto, economics, entertainment, science, and more
- **Edge Detection**: Identifies mispricings by comparing AI-estimated true probabilities vs. market prices
- **Rich Terminal Output**: Beautiful tables, detailed analysis panels, and portfolio summaries
- **Report Export**: Save full analysis as Markdown or JSON
- **No wallet required**: Works entirely with public read-only APIs

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set your Anthropic API key

```bash
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
# Get a key at: https://console.anthropic.com
```

### 3. Run the bot

```bash
# Standard run (15 markets, all categories)
python bot.py

# Analyze more markets
python bot.py --markets 25

# Focus on specific categories
python bot.py --categories politics crypto economics

# Only high-volume markets ($50K+)
python bot.py --min-volume 50000

# Show top 10 detailed recommendations
python bot.py --top 10

# Save a full markdown report
python bot.py --output report.md

# Get JSON output (for integration)
python bot.py --json

# Fast mode — skip AI research, just show market data
python bot.py --no-research
```

## How It Works

1. **Market Fetching**: Pulls active markets from Polymarket's Gamma API, filtered by volume and liquidity
2. **Deep Research**: For each market, Claude:
   - Analyzes the question with historical base rates
   - Considers current news and evidence
   - Estimates the true probability vs. the market price
   - Calculates the edge (potential profit opportunity)
   - Generates bull/bear cases and key factors
3. **Recommendations**: Markets are ranked by `|edge| × confidence`:
   - **BUY_YES**: Claude thinks YES is underpriced (true prob > market price by >5%)
   - **BUY_NO**: Claude thinks YES is overpriced (true prob < market price by >5%)
   - **HOLD**: Market appears fairly priced
   - **SKIP**: Insufficient data or too close to resolution

## Output Example

```
Market Analysis Summary
┌───┬──────────────────────────┬──────────┬────────┬────────┬───────┬────────────┬──────────┬──────┬──────────┐
│ # │ Question                 │ Category │ Market │ True   │ Edge  │ Confidence │ Action   │ Risk │ Volume   │
│   │                          │          │ Price  │ Prob.  │       │            │          │      │          │
├───┼──────────────────────────┼──────────┼────────┼────────┼───────┼────────────┼──────────┼──────┼──────────┤
│ 1 │ Will X happen by June?   │ politics │ 34.2%  │ 52.0%  │+17.8% │ ████░ 78%  │ BUY_YES  │ MED  │ $450K    │
│ 2 │ Will BTC hit $100K?      │ crypto   │ 71.5%  │ 55.0%  │-16.5% │ ███░░ 65%  │ BUY_NO   │ HIGH │ $1.2M    │
└───┴──────────────────────────┴──────────┴────────┴────────┴───────┴────────────┴──────────┴──────┴──────────┘
```

## Configuration

All settings can be set in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | required | Your Anthropic API key |
| `NEWS_API_KEY` | optional | NewsAPI.org key for news context |
| `MAX_MARKETS_TO_ANALYZE` | 15 | Markets to analyze per run |
| `MIN_VOLUME_USD` | 10000 | Minimum market trading volume |
| `MIN_LIQUIDITY_USD` | 5000 | Minimum liquidity |

## Disclaimer

**This bot is for research and educational purposes only.** Prediction markets are speculative and risky. The AI recommendations are based on publicly available information and probabilistic reasoning — they are not financial advice. Never bet more than you can afford to lose. Always conduct your own research before placing any trades.
