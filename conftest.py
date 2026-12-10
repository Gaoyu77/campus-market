import os

import pytest


def pytest_sessionstart(session):
    if not os.environ.get('MARKET_DB_NAME', '').startswith('CampusMarket_Test_'):
        raise pytest.UsageError('请先初始化 CampusMarket_Test_ 开头的隔离库，并设置 MARKET_DB_NAME 后运行测试。')
