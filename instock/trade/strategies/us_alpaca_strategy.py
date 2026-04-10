#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
美股 Alpaca 实盘/模拟交易策略
继承现有 StrategyTemplate，替换交易接口为 Alpaca API

使用前提：
  1. 在 https://alpaca.markets/ 注册账号（免费）
  2. 在 Dashboard 获取 API Key 和 Secret Key
  3. 模拟盘 base_url = 'https://paper-api.alpaca.markets'
     实盘    base_url = 'https://api.alpaca.markets'
  4. pip install alpaca-trade-api yfinance talib-binary pandas
"""

import os
import datetime as dt
import logging
from dateutil import tz

# Alpaca 交易 SDK
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

# 复用现有策略模板
from instock.trade.robot.infrastructure.strategy_template import StrategyTemplate
from instock.trade.robot.infrastructure.default_handler import DefaultLogHandler

# 复用现有美股数据和策略
from instock.core.crawling.stock_us_alpaca import fetch_us_stock_hist
from instock.core.strategy.us_ma_crossover import check_ma_crossover

__author__ = 'quant'
__date__ = '2024/1/1'

# -----------------------------------------------------------------------
# 配置区域（实际使用时建议放到环境变量或配置文件）
# -----------------------------------------------------------------------
ALPACA_API_KEY    = os.environ.get('ALPACA_API_KEY', 'YOUR_API_KEY')
ALPACA_SECRET_KEY = os.environ.get('ALPACA_SECRET_KEY', 'YOUR_SECRET_KEY')
PAPER_TRADING     = True   # True=模拟盘  False=实盘

# 监控的股票池
WATCH_LIST = ['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'NVDA', 'META', 'AMZN']

# 每只股票最大仓位（美元）
MAX_POSITION_USD = 1000

# -----------------------------------------------------------------------


class UsAlpacaStrategy(StrategyTemplate):
    """
    美股均线金叉策略（Alpaca 接入）
    每天收盘后（美东时间 16:05）运行一次选股，次日开盘下单
    """
    name = 'us_alpaca_ma_crossover'

    def init(self):
        # 初始化 Alpaca 交易客户端
        self.trading_client = TradingClient(
            api_key=ALPACA_API_KEY,
            secret_key=ALPACA_SECRET_KEY,
            paper=PAPER_TRADING,
        )
        self.logger = logging.getLogger(self.name)

        # 注册定时触发：美东 16:05（收盘后 5 分钟扫描信号）
        # 注意：需要根据你的服务器时区调整
        moment = dt.time(16, 5, 0, tzinfo=tz.gettz('America/New_York'))
        self.clock_engine.register_moment(self.name, moment)

        self.log.info(f'[{self.name}] 策略初始化完成，监控股票: {WATCH_LIST}')

    def strategy(self):
        """核心策略逻辑：扫描信号 → 下单"""
        self.log.info(f'[{self.name}] 开始扫描选股信号...')

        end_date   = dt.date.today().strftime('%Y-%m-%d')
        start_date = (dt.date.today() - dt.timedelta(days=120)).strftime('%Y-%m-%d')

        buy_signals  = []
        sell_signals = []

        for symbol in WATCH_LIST:
            try:
                data = fetch_us_stock_hist(symbol, start_date, end_date)
                if data.empty:
                    continue

                code_name = [end_date, symbol]

                # 检查买入信号（均线金叉）
                if check_ma_crossover(code_name, data):
                    buy_signals.append(symbol)
                    self.log.info(f'[{self.name}] 买入信号: {symbol}')

            except Exception as e:
                self.log.error(f'[{self.name}] 处理 {symbol} 出错: {e}')

        # 检查现有持仓是否需要卖出（简单示例：盈利 10% 或亏损 5% 止损）
        positions = self._get_positions()
        for pos in positions:
            pnl_pct = float(pos.unrealized_plpc) * 100
            if pnl_pct >= 10 or pnl_pct <= -5:
                sell_signals.append((pos.symbol, int(float(pos.qty))))
                self.log.info(f'[{self.name}] 卖出信号: {pos.symbol} 盈亏={pnl_pct:.1f}%')

        # 执行卖出（先卖后买，释放资金）
        for symbol, qty in sell_signals:
            self._place_market_order(symbol, qty, OrderSide.SELL)

        # 执行买入
        account = self.trading_client.get_account()
        cash    = float(account.cash)
        for symbol in buy_signals:
            if cash < MAX_POSITION_USD:
                self.log.warn(f'[{self.name}] 资金不足，跳过买入 {symbol}')
                break
            # 计算可买股数（取整）
            price = self._get_last_price(symbol)
            if price and price > 0:
                qty = int(MAX_POSITION_USD / price)
                if qty > 0:
                    self._place_market_order(symbol, qty, OrderSide.BUY)
                    cash -= qty * price

        self.log.info(f'[{self.name}] 本轮扫描完成')

    def _place_market_order(self, symbol: str, qty: int, side: OrderSide):
        """提交市价单"""
        try:
            req = MarketOrderRequest(
                symbol=symbol,
                qty=qty,
                side=side,
                time_in_force=TimeInForce.DAY,
            )
            order = self.trading_client.submit_order(req)
            self.log.info(f'[{self.name}] 下单成功: {side.value} {qty}股 {symbol}, 订单ID={order.id}')
        except Exception as e:
            self.log.error(f'[{self.name}] 下单失败 {symbol}: {e}')

    def _get_positions(self):
        """获取当前所有持仓"""
        try:
            return self.trading_client.get_all_positions()
        except Exception:
            return []

    def _get_last_price(self, symbol: str) -> float:
        """获取最新价格（用于计算可买数量）"""
        try:
            import yfinance as yf
            ticker = yf.Ticker(symbol)
            info = ticker.fast_info
            return info.last_price
        except Exception:
            return 0.0

    def clock(self, event):
        if event.data.clock_event == self.name:
            self.strategy()

    def log_handler(self):
        cpath_current = os.path.dirname(os.path.dirname(__file__))
        cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
        log_filepath = os.path.join(cpath, 'log', f'{self.name}.log')
        return DefaultLogHandler(self.name, log_type='file', filepath=log_filepath)

    def shutdown(self):
        self.log.info(f'[{self.name}] 策略关闭，保存状态...')
