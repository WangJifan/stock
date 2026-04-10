#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
美股策略回测脚本
对 WATCH_LIST 中的股票，用历史数据验证策略胜率和收益

运行：python us_backtest.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import datetime as dt
import pandas as pd

from instock.core.crawling.stock_us_alpaca import fetch_us_stock_hist
from instock.core.strategy.us_ma_crossover import check_ma_crossover

# 回测参数
WATCH_LIST   = ['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'NVDA', 'META', 'AMZN', 'SPY', 'QQQ']
START_DATE   = '2022-01-01'
END_DATE     = '2024-01-01'
HOLD_DAYS    = 10          # 买入后持有天数
WIN_THRESHOLD = 0.0        # 盈利阈值（0 = 只要涨就算赢）


def backtest_strategy(strategy_fn, symbols, start, end, hold_days=10):
    """
    通用回测框架
    逻辑：在每个交易日检查是否有买入信号 → 记录 N 天后的涨幅 → 统计胜率
    """
    results = []

    for symbol in symbols:
        print(f'回测 {symbol}...')
        data = fetch_us_stock_hist(symbol, start, end)
        if data.empty or len(data) < 60:
            print(f'  {symbol} 数据不足，跳过')
            continue

        dates = data['date'].values

        for i in range(60, len(dates) - hold_days):
            current_date = dates[i]
            code_name    = [current_date, symbol]

            # 检查买入信号
            signal = strategy_fn(code_name, data, threshold=60)
            if not signal:
                continue

            # 计算 hold_days 后的收益率
            entry_price = data.iloc[i]['close']
            exit_price  = data.iloc[i + hold_days]['close']
            pnl_pct     = (exit_price - entry_price) / entry_price * 100

            results.append({
                'symbol':       symbol,
                'date':         current_date,
                'entry_price':  round(entry_price, 2),
                'exit_price':   round(exit_price, 2),
                'pnl_pct':      round(pnl_pct, 2),
                'win':          pnl_pct > WIN_THRESHOLD,
            })

    return pd.DataFrame(results)


def print_report(df: pd.DataFrame, strategy_name: str):
    if df.empty:
        print('没有产生任何买入信号')
        return

    total      = len(df)
    wins       = df['win'].sum()
    win_rate   = wins / total * 100
    avg_pnl    = df['pnl_pct'].mean()
    best       = df['pnl_pct'].max()
    worst      = df['pnl_pct'].min()

    print(f'\n{"="*50}')
    print(f'策略：{strategy_name}')
    print(f'回测区间：{START_DATE} ~ {END_DATE}，持有 {HOLD_DAYS} 天')
    print(f'{'='*50}')
    print(f'信号总数：{total}')
    print(f'胜率：    {win_rate:.1f}%')
    print(f'平均收益：{avg_pnl:.2f}%')
    print(f'最大盈利：{best:.2f}%')
    print(f'最大亏损：{worst:.2f}%')
    print(f'{'='*50}')

    # 按股票分组统计
    print('\n各股票表现：')
    group = df.groupby('symbol').agg(
        信号数=('win', 'count'),
        胜率=('win', lambda x: f'{x.mean()*100:.1f}%'),
        平均收益=('pnl_pct', lambda x: f'{x.mean():.2f}%'),
    )
    print(group.to_string())

    # 输出明细
    output_file = f'backtest_{strategy_name}_{START_DATE[:4]}.csv'
    df.to_csv(output_file, index=False)
    print(f'\n明细已保存到：{output_file}')


if __name__ == '__main__':
    print('开始美股策略回测...')
    print(f'股票池: {WATCH_LIST}')

    df = backtest_strategy(
        strategy_fn=check_ma_crossover,
        symbols=WATCH_LIST,
        start=START_DATE,
        end=END_DATE,
        hold_days=HOLD_DAYS,
    )

    print_report(df, '均线金叉(MA5_MA20)')
