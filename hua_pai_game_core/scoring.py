"""
花牌游戏 - 胡数计算模块
围绕物理牌计算各牌型的胡数。
"""

from .melds import (
    MeldType, is_red, is_black, is_jing, is_red_jing, is_black_jing,
    is_hua, is_pi, is_wild, normalize, RED_JING, BLACK_JING,
    JING_CHARS, WILD_TARGETS, HUA_CHARS,
)


def _count_jing(cards, target_char=None):
    """
    统计一组物理牌中精牌的数量。
    返回: {flower: 花精数, skin: 皮精数, wild: 赖子数}
    """
    flower = 0
    skin = 0
    wild = 0
    for c in cards:
        if c.is_wild:
            wild += 1
        elif c.is_hua:
            flower += 1
        elif c.is_pi:
            skin += 1
    return {"flower": flower, "skin": skin, "wild": wild}


def _get_char(cards):
    """从一组物理牌中获取字面（跳过赖子）"""
    for c in cards:
        if not c.is_wild:
            return c.name
    return '三'  # 全赖子默认当三


# ============================================================
# 顺子胡数
# ============================================================

def calc_sequence(cards, zhu_jing=None):
    """
    顺子胡数。
    纯红顺子(上大人、可知礼): 基础1胡
    精牌加胡: 红花+2, 红皮+1, 黑花+1
    主精翻倍
    """
    base = 0
    bonus = 0

    # 判断是否为纯红顺子
    all_red = all(c.is_red for c in cards)
    has_jing = any(c.is_jing for c in cards)
    if all_red and not has_jing:
        base = 1

    for c in cards:
        if c.is_wild:
            bonus += 1
        elif c.is_red_jing:
            bonus += 2 if c.is_hua else 1
        elif c.is_black_jing and c.is_hua:
            bonus += 1

    total = base + bonus
    if zhu_jing and any(c.name == zhu_jing or (c.is_wild and zhu_jing in WILD_TARGETS) for c in cards):
        total *= 2
    return total


# ============================================================
# 碰牌胡数
# ============================================================

def calc_pen(cards, zhu_jing=None):
    """碰牌胡数"""
    base = 1 if any(c.is_red and not c.is_wild for c in cards) else 0
    bonus = 0
    for c in cards:
        if c.is_wild:
            bonus += 1
        elif c.is_red_jing:
            bonus += 2 if c.is_hua else 1
        elif c.is_black_jing and c.is_hua:
            bonus += 1
    total = base + bonus
    if zhu_jing and any(c.name == zhu_jing or (c.is_wild and zhu_jing in WILD_TARGETS) for c in cards):
        total *= 2
    return total


# ============================================================
# 坎牌胡数
# ============================================================

def calc_triplet(cards, zhu_jing=None):
    """坎牌胡数"""
    char = _get_char(cards)
    j = _count_jing(cards)

    if char in RED_JING:
        f, s, w = j["flower"], j["skin"], j["wild"]
        if f == 0 and s == 3 and w == 0:
            score = 5
        elif f == 1 and s == 2 and w == 0:
            score = 6
        elif f == 2 and s == 1 and w == 0:
            score = 7
        elif f == 2 and w == 1:
            score = 9
        elif f == 1 and w == 2:
            score = 12
        elif w >= 3:
            score = 12
        else:
            score = 7
        if zhu_jing == char:
            score *= 2
        return score

    elif char in BLACK_JING:
        f, s = j["flower"], j["skin"]
        if f == 0 and s == 3:
            return 1
        elif f == 1 and s == 2:
            return 2
        elif f == 2 and s == 1:
            return 3
        return 1

    else:
        return 2 if cards[0].is_red else 1


# ============================================================
# 招牌胡数
# ============================================================

def calc_zhao(cards, zhu_jing=None):
    """招牌胡数"""
    char = _get_char(cards)
    j = _count_jing(cards)

    if char in RED_JING:
        f, s, w = j["flower"], j["skin"], j["wild"]
        if f == 1 and s == 3:
            score = 12
        elif f == 2 and s == 2:
            score = 14
        elif w >= 1:
            eff_f = f + w
            score = 14 if eff_f >= 2 else 12
        else:
            score = 12
        if zhu_jing == char:
            score *= 2
        return score

    elif char in BLACK_JING:
        f, s = j["flower"], j["skin"]
        if f == 1 and s == 3:
            return 3
        elif f == 2 and s == 2:
            return 4
        return 3

    else:
        return 4 if cards[0].is_red else 2


# ============================================================
# 扎牌胡数
# ============================================================

def calc_zha(cards, zhu_jing=None):
    """扎牌胡数"""
    char = _get_char(cards)
    j = _count_jing(cards)

    if char in RED_JING:
        f, s, w = j["flower"], j["skin"], j["wild"]
        eff_f = f + w
        if s >= 3 and eff_f <= 1:
            score = 12
        elif s == 2 and eff_f == 2:
            score = 14
        elif s == 1 and eff_f == 3:
            score = 18
        elif eff_f >= 4:
            score = 24
        else:
            score = 14
        if zhu_jing == char:
            score *= 2
        return score

    elif char in BLACK_JING:
        f, s = j["flower"], j["skin"]
        if f == 1 and s == 3:
            return 3
        elif f == 2 and s == 2:
            return 4
        return 3

    else:
        return 4 if cards[0].is_red else 2


# ============================================================
# 穿牌胡数
# ============================================================

def calc_chuan(cards, zhu_jing=None):
    """穿牌胡数"""
    char = _get_char(cards)
    j = _count_jing(cards)

    if char in RED_JING:
        f, s, w = j["flower"], j["skin"], j["wild"]
        eff_f = f + w
        if s == 3 and eff_f == 2:
            score = 56
        elif s == 2 and eff_f == 3:
            score = 72
        elif s == 1 and eff_f == 4:
            score = 96
        elif eff_f >= 5:
            score = 96
        else:
            score = 56
        if zhu_jing == char:
            score *= 2
        return score

    elif char in BLACK_JING:
        return 6

    else:
        return 8 if cards[0].is_red else 4


# ============================================================
# 泛牌胡数
# ============================================================

def calc_fan(cards, zhu_jing=None):
    """泛牌胡数"""
    char = _get_char(cards)
    if char in RED_JING:
        score = 28
        if zhu_jing == char:
            score *= 2
        return score
    elif char in BLACK_JING:
        return 6
    else:
        return 8 if cards[0].is_red else 4


# ============================================================
# 统一计算入口
# ============================================================

CALCULATORS = {
    MeldType.SEQUENCE: calc_sequence,
    MeldType.TRIPLET: calc_triplet,
    MeldType.PEN: calc_pen,
    MeldType.ZHAO: calc_zhao,
    MeldType.ZHA: calc_zha,
    MeldType.CHUAN: calc_chuan,
    MeldType.FAN: calc_fan,
}

def calc_meld(meld, zhu_jing=None):
    """计算单个牌型的胡数"""
    fn = CALCULATORS.get(meld.meld_type)
    if fn:
        return fn(meld.cards, zhu_jing)
    return 0

def calc_total(melds, zhu_jing=None):
    """计算总胡数"""
    return sum(calc_meld(m, zhu_jing) for m in melds)

def find_best_zhu_jing(melds):
    """
    找出最优主精（三五七中选使胡数最大的）
    返回: (zhu_jing, score)
    """
    base = calc_total(melds, None)
    best_char = None
    best_score = base

    for zj in ['三', '五', '七']:
        score = calc_total(melds, zj)
        if score > best_score:
            best_score = score
            best_char = zj

    return best_char, best_score


# ============================================================
# 胡数→得分转换
# ============================================================

def hu_score_to_points(hu_score):
    """
    胡数转得分:
    17-21胡 → 3分
    22-26胡 → 4分
    27-31胡 → 5分
    每多5胡 +1分
    """
    if hu_score <= 21:
        return 3
    return 3 + (hu_score - 21 - 1) // 5 + 1
