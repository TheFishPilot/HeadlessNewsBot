# Headless-News-Bot: Automated Intel Aggregator
**A persistent background bot that scrapes, summarizes, and alerts on breaking news.**

## Project Philosophy
In an era of information overload, **Headless-News-Bot** acts as a personal curator. It autonomously monitors various sources, filters for relevance, and provides concise summaries. It showcases proficiency in **asynchronous task scheduling**, **web scraping**, and **system automation**.

## Key Features
- **Headless Scraping**: Uses optimized request patterns to gather data from multiple news portals.
- **AI Summarization**: Condenses long-form articles into three-bullet executive summaries.
- **Automated Scheduler**: Robust cron-like internal scheduler for 24/7 autonomous operation.
- **Configurable Alerts**: JSON-driven configuration to target specific keywords and topics.

## Tech Stack
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![BeautifulSoup](https://img.shields.io/badge/BS4-blue?logo=python&logoColor=white)
![JSON](https://img.shields.io/badge/JSON-000000?logo=json&logoColor=white)

- **Python**: Scraper logic and scheduling engine.
- **BeautifulSoup**: HTML parsing and cleaning.
- **OpenAI/Anthropic**: Powering the NLP summarization layer.

## How I Built This / Challenges

### Handling Dynamic Content
Many news sites use heavy JavaScript. I implemented defensive scraping techniques and fallback mechanisms to ensure data extraction remains reliable even when site structures change.

### Deduplication Logic
The bot often encounters the same story across different sources. I built a hashing-based deduplication layer to ensure users only receive unique, high-signal alerts.

## Quick Start

### Prerequisites
- Python 3.8+
- API access for LLM (OpenAI/Anthropic)

### Installation & Run
```bash
# Clone the repository
git clone https://github.com/yourusername/antigravity-opencode.git
cd headless-news-bot

# Set up environment
./setup.sh

# Start the scheduler
python scheduler.py
```

### Usage
1. Edit `config.json` to add your favorite news sources and keywords.
2. Run `scheduler.py` to start the background process.
3. Check the logs or configured output channel for regular news digests.

## Project Structure
```
headless-news-bot/
├── news_bot.py      # Scraper and AI logic
├── scheduler.py     # Persistence and timing engine
├── config.json      # User-defined topics and sources
└── setup.sh         # Environment bootstrap script
```

## Contributing
Open to adding support for RSS feed integration.

---