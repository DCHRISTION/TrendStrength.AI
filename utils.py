import datetime as dt
import requests
from bs4 import BeautifulSoup
import yfinance as yf
from pycoingecko import CoinGeckoAPI
import math

# Google News RSS headline count for a query within hours_window
def count_news_mentions(query, hours_window=168):
    try:
        url = "https://news.google.com/rss/search?q=" + requests.utils.requote_uri(query)
        resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        if resp.status_code != 200:
            return 0, []
        soup = BeautifulSoup(resp.content, "xml")
        items = soup.find_all("item")
        now = dt.datetime.utcnow()
        cutoff = now - dt.timedelta(hours=hours_window)
        count = 0
        titles = []
        for it in items:
            pub = it.pubDate
            title = it.title.text if it.title else ""
            try:
                pub_dt = dt.datetime.strptime(pub, "%a, %d %b %Y %H:%M:%S %Z")
            except Exception:
                try:
                    pub_dt = dt.datetime.strptime(pub, "%a, %d %b %Y %H:%M:%S %z")
                except Exception:
                    pub_dt = None
            if pub_dt is None or pub_dt >= cutoff:
                count += 1
                titles.append(title)
        return count, titles
    except Exception:
        return 0, []

# Fetch recent SEC filings from EDGAR RSS (last 'hours' hours)
def fetch_sec_filings_rss(ticker, hours):
    filings = []
    try:
        url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=8-K&owner=exclude&count=10&output=atom"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
        if resp.status_code != 200:
            return filings
        soup = BeautifulSoup(resp.content, "xml")
        entries = soup.find_all("entry")
        now = dt.datetime.utcnow()
        cutoff = now - dt.timedelta(hours=hours)
        for e in entries:
            date_str = e.find("updated").text
            date = dt.datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%S-04:00")
            if date >= cutoff:
                title = e.find("title").text
                filings.append(title)
        return filings
    except Exception:
        return filings

# Fetch stock data (price, earnings surprise, institutional holders count)
def fetch_stock_data(ticker):
    tk = yf.Ticker(ticker)
    info = tk.info
    price = info.get("regularMarketPrice") or info.get("previousClose") or 0.0
    # Earnings surprise: not reliable via yfinance, set to 0
    earnings_surprise = 0.0
    inst_score_raw = 0.0
    try:
        ih = tk.institutional_holders
        if ih is not None and not ih.empty:
            inst_score_raw = min(100, float(len(ih)))
    except Exception:
        inst_score_raw = 0.0
    return price, earnings_surprise, inst_score_raw

# Fetch crypto data (price, developer score, market cap)
def fetch_crypto_data(coin_id):
    cg = CoinGeckoAPI()
    coin = None
    try:
        coin = cg.get_coin_by_id(coin_id.lower())
    except Exception:
        # Try search by symbol fallback
        s = cg.search(coin_id.lower())
        if "coins" in s and len(s["coins"]) > 0:
            coin = cg.get_coin_by_id(s["coins"][0]["id"])
    if coin is None:
        raise Exception(f"Coin {coin_id} not found")
    price = coin.get("market_data", {}).get("current_price", {}).get("usd", 0.0)
    dev_score = coin.get("developer_data", {}).get("developer_score") or 0.0
    mcap = coin.get("market_data", {}).get("market_cap", {}).get("usd", 0.0) or 0.0
    return price, dev_score, mcap

# Normalize x between lo and hi
def normalize(x, lo, hi):
    if hi == lo:
        return 0.0
    return max(0.0, min(1.0, (x - lo) / (hi - lo)))

# Project ROI based on trend strength and base price
def project_roi(trend_strength, base_price, horizon):
    scale_map = {"7d": 0.15, "14d": 0.25, "30d": 0.45}
    scale = scale_map.get(horizon, 0.15)
    expected_pct = (trend_strength - 0.5) * (scale * 2)
    expected_pct = max(-0.5, min(1.0, expected_pct))
    return expected_pct, base_price * (1 + expected_pct)

