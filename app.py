import streamlit as st
import pandas as pd
import datetime as dt
import time
from utils import (
    fetch_sec_filings_rss,
    count_news_mentions,
    fetch_stock_data,
    fetch_crypto_data,
    normalize,
    project_roi,
)
from presets import STOCK_PRESETS, CRYPTO_PRESETS
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Trend Strength AI Tool", layout="wide")

st.title("Trend Strength AI Tool — Stocks & Crypto with SEC filings & Auto-refresh")

# Sidebar inputs
with st.sidebar:
    mode = st.selectbox("Mode", ["Stocks", "Crypto"])
    if mode == "Stocks":
        preset_name = st.selectbox("Select Stock Preset", ["Custom"] + list(STOCK_PRESETS.keys()))
    else:
        preset_name = st.selectbox("Select Crypto Preset", ["Custom"] + list(CRYPTO_PRESETS.keys()))
    if preset_name == "Custom":
        user_input = st.text_input("Enter tickers / coin IDs (comma separated)", "NVDA,TSLA,SERV")
        symbols = [x.strip().upper() for x in user_input.split(",") if x.strip()]
    else:
        symbols = STOCK_PRESETS[preset_name] if mode == "Stocks" else CRYPTO_PRESETS[preset_name]

    alpha = st.slider("α — Innovation weight", 0.0, 2.0, 0.6, 0.05)
    beta = st.slider("β — Earnings/News weight", 0.0, 2.0, 0.25, 0.05)
    gamma = st.slider("γ — Institutional weight", 0.0, 2.0, 0.15, 0.05)

    news_window = st.selectbox("News window", ["24h", "48h", "7d", "14d"], index=2)
    projection_horizon = st.selectbox("ROI horizon", ["7d", "14d", "30d"], index=0)

    auto_refresh = st.checkbox("Auto-refresh every 3 minutes", value=True)

    run = st.button("Run Analysis")

# Handle auto-refresh if enabled
if auto_refresh:
    count = st_autorefresh(interval=180000, limit=None, key="autorefresh")

results = []

if run or auto_refresh:
    hours_map = {"24h": 24, "48h": 48, "7d": 168, "14d": 336}
    hours = hours_map.get(news_window, 168)
    st.info(f"Analyzing {len(symbols)} items in {mode} mode — this may take a few seconds.")
    progress = st.progress(0)

    for i, sym in enumerate(symbols):
        try:
            if mode == "Stocks":
                # Stock data
                price, earnings_surprise, inst_score_raw = fetch_stock_data(sym)
                # SEC filings for innovation boost
                sec_filings = fetch_sec_filings_rss(sym, hours)
                # Innovation scoring: news keyword hits + SEC filings count
                news_count, news_titles = count_news_mentions(f"{sym} company", hours)
                innovation_keywords = [
                    "launch", "patent", "partnership", "acquire", "upgrade", "release",
                    "deploy", "open", "announce", "AI", "blockchain", "ML", "FDA", "FDA approval",
                    "research", "R&D", "innovation", "product", "expansion", "collaboration"
                ]
                kw_hits = 0
                for title in news_titles:
                    low = title.lower()
                    for kw in innovation_keywords:
                        if kw in low:
                            kw_hits += 1

                innovation_score = normalize(min(kw_hits + len(sec_filings), 7), 0, 7)
                news_score = normalize(min(news_count, 200), 0, 200)
                earnings_score = normalize(earnings_surprise, -10, 20)
                inst_score = normalize(inst_score_raw, 0, 50)

                institutional_score = 0.7 * inst_score + 0.3 * 0  # partners_score=0 placeholder
                earnings_news_comp = 0.6 * news_score + 0.4 * earnings_score
                trend_strength = alpha * innovation_score + beta * earnings_news_comp + gamma * institutional_score

                expected_pct, proj_price = project_roi(trend_strength, price, projection_horizon)

                results.append({
                    "ticker": sym,
                    "mode": "stock",
                    "price": round(price, 2),
                    "news_count": news_count,
                    "kw_hits": kw_hits,
                    "sec_filings_count": len(sec_filings),
                    "innovation_score": round(innovation_score, 3),
                    "news_score": round(news_score, 3),
                    "earnings_score": round(earnings_score, 3),
                    "institutional_score": round(institutional_score, 3),
                    "trend_strength": round(trend_strength, 3),
                    "expected_pct": round(expected_pct, 3),
                    "projected_price": round(proj_price, 3)
                })
            else:
                # Crypto mode
                price, dev_score, mcap = fetch_crypto_data(sym)
                innovation_score = normalize(dev_score, 0, 100)
                news_count, news_titles = count_news_mentions(sym.lower() + " crypto", hours)
                news_score = normalize(min(news_count, 200), 0, 200)
                inst_score = normalize(mcap, 0, 1e12)

                earnings_score = 0  # no earnings for crypto
                institutional_score = inst_score
                earnings_news_comp = 0.6 * news_score + 0.4 * earnings_score
                trend_strength = alpha * innovation_score + beta * earnings_news_comp + gamma * institutional_score

                expected_pct, proj_price = project_roi(trend_strength, price, projection_horizon)

                results.append({
                    "ticker": sym,
                    "mode": "crypto",
                    "price": round(price, 2),
                    "news_count": news_count,
                    "innovation_score": round(innovation_score, 3),
                    "news_score": round(news_score, 3),
                    "institutional_score": round(institutional_score, 3),
                    "trend_strength": round(trend_strength, 3),
                    "expected_pct": round(expected_pct, 3),
                    "projected_price": round(proj_price, 3)
                })
        except Exception as e:
            results.append({"ticker": sym, "error": str(e)})
        progress.progress(int((i + 1) / len(symbols) * 100))
        time.sleep(0.25)

    df = pd.DataFrame(results)
    if "trend_strength" in df.columns:
        df = df.sort_values(by="trend_strength", ascending=False)
    st.subheader("Trend Strength Results")
    st.dataframe(df.fillna(""))

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("Download CSV", csv, "trend_strength_results.csv", "text/csv")

