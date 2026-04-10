#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
美股数据抓取模块
支持通过 yfinance（免费）或 Alpaca Market Data API 获取美股历史行情
"""

import pandas as pd
import yfinance as yf

__author__ = 'quant'
__date__ = '2024/1/1'


def fetch_us_stock_hist(symbol: str, start: str, end: str) -> pd.DataFrame:
    """
    通过 yfinance 获取美股历史日线数据（免费，无需注册）

    :param symbol: 股票代码，如 'AAPL', 'TSLA', 'SPY'
    :param start:  开始日期，格式 '2023-01-01'
    :param end:    结束日期，格式 '2024-01-01'
    :return: DataFrame，列：date, open, high, low, close, volume, p_change
    """
    ticker = yf.Ticker(symbol)
    df = ticker.history(start=start, end=end, interval='1d')

    if df.empty:
        return pd.DataFrame()

    df = df.reset_index()
    df.rename(columns={
        'Date':   'date',
        'Open':   'open',
        'High':   'high',
        'Low':    'low',
        'Close':  'close',
        'Volume': 'volume',
    }, inplace=True)

    df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
    df['p_change'] = df['close'].pct_change() * 100
    df['code'] = symbol

    return df[['date', 'code', 'open', 'high', 'low', 'close', 'volume', 'p_change']].dropna()


def fetch_us_batch(symbols: list, start: str, end: str) -> dict:
    """
    批量获取多只美股数据

    :param symbols: 股票代码列表，如 ['AAPL', 'MSFT', 'GOOGL']
    :return: dict，key 为 symbol，value 为 DataFrame
    """
    result = {}
    for symbol in symbols:
        df = fetch_us_stock_hist(symbol, start, end)
        if not df.empty:
            result[symbol] = df
    return result


# -----------------------------------------------------------------------
# 下面是使用 Alpaca Market Data API 的方案（需要注册免费账号）
# 注册地址：https://alpaca.markets/
# -----------------------------------------------------------------------

def fetch_us_stock_alpaca(symbol: str, start: str, end: str,
                           api_key: str, secret_key: str) -> pd.DataFrame:
    """
    通过 Alpaca Market Data API 获取美股历史数据
    需要先 pip install alpaca-py
    """
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    from datetime import datetime

    client = StockHistoricalDataClient(api_key, secret_key)
    request = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Day,
        start=datetime.strptime(start, '%Y-%m-%d'),
        end=datetime.strptime(end, '%Y-%m-%d'),
    )
    bars = client.get_stock_bars(request).df

    if bars.empty:
        return pd.DataFrame()

    bars = bars.reset_index()
    bars.rename(columns={
        'timestamp': 'date',
        'open':  'open',
        'high':  'high',
        'low':   'low',
        'close': 'close',
        'volume':'volume',
    }, inplace=True)

    bars['date'] = pd.to_datetime(bars['date']).dt.strftime('%Y-%m-%d')
    bars['p_change'] = bars['close'].pct_change() * 100
    bars['code'] = symbol

    return bars[['date', 'code', 'open', 'high', 'low', 'close', 'volume', 'p_change']].dropna()
