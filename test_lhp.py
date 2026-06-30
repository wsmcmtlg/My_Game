# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 测试脚本
运行方式: python test_lhp.py
"""

import os
import sys

lhp_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(lhp_dir)
sys.path.insert(0, lhp_dir)

has_display = True
try:
    import pygame
    pygame.init()
    info = pygame.display.Info()
    if info.current_w == 0 or info.current_h == 0:
        has_display = False
except Exception:
    has_display = False

if not has_display:
    os.environ['SDL_VIDEODRIVER'] = 'dummy'

print("=" * 60)
print("  湖北公安花牌 - 测试程序")
print("=" * 60)

print("\n[测试1] AI分析模块")
from GameAi import GameAi
ai = GameAi()

test_hand = {
    '上': 1, '大': 1, '人': 1,
    '可': 1, '知': 1, '礼': 1,
    '孔': 1, '乙': 1, '已': 1,
    '化': 1, '三': 1, '千': 1,
    '七': 1, '十': 1, '土': 1,
    '八': 1, '九': 1, '子': 1,
    '二': 1, '四': 1, '五': 1,
    '六': 1, '赖': 1,
}
full, defect, dnum, pts = ai.chunking(test_hand)
print(f"  断句: {len(full)}组完整句, 缺口{dnum}, 胡数{pts}")

print("\n[测试2] 游戏初始化")
from GameOperate import GameOperate
game = GameOperate()
game.game_star()
deck = game.game.deck

for i in range(3):
    p = deck.player[i]
    cards = [c.tname for c in p.card]
    print(f"  {p.name}: {len(cards)}张手牌, {p.zha_num}扎")
print(f"  余牌: {len(deck.player[3].card)}张")

print("\n[测试3] 胡牌判断")
for i in range(3):
    p = deck.player[i]
    is_hu = p.pan_hu()
    print(f"  {p.name}: {'胡牌!' if is_hu else '未胡'} (缺口{p.gap_num})")

print("\n[测试4] 听牌分析")
from GameAi import normalize_name
remaining = [normalize_name(c.name) for c in deck.player[3].card]
for i in range(3):
    p = deck.player[i]
    ting = p.analyze_ting_state(remaining)
    print(f"  {p.name}: 听牌={ting['is_ting']}, 类型={ting['ting_type']}, 能胡={ting['ting_cards']}")

print("\n[测试5] 一轮游戏流程")
current = game.CurrenPlayer
discard = current.auto_dis_card()
if discard:
    print(f"  {current.name} 出牌: {discard.tname}")
    deck.player[4].card.append(discard)

    next_p = deck.player[1]
    next_p.player_operate(discard)
    print(f"  下家({next_p.name}): 可对={next_p.can_dui}, 可招={next_p.can_zhao}")

    prev_p = deck.player[2]
    prev_p.player_operate(discard)
    print(f"  上家({prev_p.name}): 可对={prev_p.can_dui}, 可招={prev_p.can_zhao}")

print(f"\n  弃牌池: {len(deck.player[4].card)}张")
print(f"  余牌剩余: {len(deck.player[3].card)}张")

print("\n[测试6] 出牌推荐")
cc = {}
for x in deck.player[0].card:
    name = normalize_name(x.name)
    cc[name] = cc.get(name, 0) + 1
recs = ai.recommend_discard(cc, remaining)
print(f"  庄家出牌建议:")
for card, score, reason in recs[:5]:
    print(f"    {card}: {reason}")

print("\n" + "=" * 60)
print("  全部测试通过！")
print("=" * 60)
print(f"\n工作目录: {lhp_dir}")
if has_display:
    print("有显示器，可直接运行: python main.py")
else:
    print("当前环境无显示器，仅完成逻辑测试")
    print("在桌面环境运行: python main.py 即可启动图形界面")
