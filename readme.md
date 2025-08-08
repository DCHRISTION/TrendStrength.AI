# Trend Strength AI Tool

## Overview

This Streamlit app calculates a trend strength score for stocks and cryptocurrencies using free data sources:
- Stocks: `yfinance` for prices and holders, SEC filings RSS for official filings, and Google News RSS for recent headlines.
- Crypto: CoinGecko public API for prices and developer data, plus Google News RSS for headlines.

The formula:
Trend Strength = α · InnovationSignals + β · (Earnings/NewsVolume) + γ · (InstitutionalActivity/Partners)

Innovation signals include keyword hits in news + SEC filings count.

## How to run locally

1. Install dependencies:
```bash
pip install -r requirements.txt

