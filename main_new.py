# -*- coding: utf-8 -*-
"""
湖北公安花牌 - AI单机版
使用核心引擎 + Pygame UI 桥接层
"""

import sys
import os

# 确保核心引擎可导入
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from GameBridge import GameBridge

if __name__ == "__main__":
    game = GameBridge()
    game.run()
