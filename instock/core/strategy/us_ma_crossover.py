#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
美股策略示例：均线金叉策略
复用现有策略模板，MA5 上穿 MA20 产生买入信号
"""

import numpy as np
import talib as tl

__author__ = 'quant'
__date__ = '2024/1/1'


def check_ma_crossover(code_name, data, date=None, threshold=60):
    """
    均线金叉选股：MA5 上穿 MA20

    :param code_name: [date, code_name]
    :param data:      历史行情 DataFrame
    :param date:      指定截止日期（回测用）
    :param threshold: 最少需要的历史数据条数
    :return: True 表示出现买入信号
    """
    if date is None:
        end_date = code_name[0]
    else:
        end_date = date.strftime('%Y-%m-%d')

    if end_date is not None:
        data = data.loc[data['date'] <= end_date].copy()

    if len(data) < threshold:
        return False

    close = data['close'].values.astype(float)
    ma5  = tl.MA(close, timeperiod=5)
    ma20 = tl.MA(close, timeperiod=20)

    # 过滤掉 NaN
    if np.isnan(ma5[-1]) or np.isnan(ma5[-2]):
        return False
    if np.isnan(ma20[-1]) or np.isnan(ma20[-2]):
        return False

    # 金叉：前一天 MA5 < MA20，今天 MA5 > MA20
    cross_up = (ma5[-2] < ma20[-2]) and (ma5[-1] > ma20[-1])
    return cross_up


def check_rsi_oversold(code_name, data, date=None, threshold=30):
    """
    RSI 超卖反弹策略：RSI(14) < 30 后回升，视为买入信号
    """
    if date is None:
        end_date = code_name[0]
    else:
        end_date = date.strftime('%Y-%m-%d')

    if end_date is not None:
        data = data.loc[data['date'] <= end_date].copy()

    if len(data) < threshold:
        return False

    close = data['close'].values.astype(float)
    rsi = tl.RSI(close, timeperiod=14)

    if np.isnan(rsi[-1]) or np.isnan(rsi[-2]):
        return False

    # 前一天超卖（RSI < 30），今天回升
    was_oversold = rsi[-2] < 30
    recovering   = rsi[-1] > rsi[-2]
    return was_oversold and recovering


def check_breakout(code_name, data, date=None, threshold=60):
    """
    价格突破 60 日最高价策略（海龟法则美股版）
    """
    if date is None:
        end_date = code_name[0]
    else:
        end_date = date.strftime('%Y-%m-%d')

    if end_date is not None:
        data = data.loc[data['date'] <= end_date].copy()

    if len(data) < threshold:
        return False

    data = data.tail(threshold)
    max_close  = data['close'].iloc[:-1].max()   # 前 59 天最高
    last_close = data['close'].iloc[-1]           # 今天收盘

    return last_close >= max_close
