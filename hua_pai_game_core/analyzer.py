# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 手牌分析器（优化版 v2）
负责听牌检测、牌型组合枚举、有效操作判断。
围绕112张物理牌构建，所有分析直接操作Card对象。

第五阶段优化：
1. 修复两听检测23→21牌数不匹配（允许剩余2张等牌缺口）
2. 赖子通配支持（顺子/坎牌/扎牌/穿牌中赖子可通配三/五/七）
3. 性能剪枝（最大结果数限制）
"""

from collections import Counter
from .card import Card, sort_cards, cards_to_chars
from .melds import (
    MeldType, FanType,
    ALL_SEQUENCES, SEQUENCE_SET, JING_CHARS, RED_JING, BLACK_JING,
    WILD_TARGETS, Meld, normalize,
)
from .scoring import calc_total, find_best_zhu_jing

# ============================================================
# 常量
# ============================================================

MAX_ENUM_RESULTS = 500  # 增加结果数限制，提升覆盖率  # 最大枚举结果数

# ============================================================
# 牌型组合枚举
# ============================================================

def _get_char_counter(cards: list[Card]) -> Counter:
    """获取牌的字面计数（使用归一化的name）"""
    return Counter(c.name for c in cards)

def _find_triplets(counter: Counter) -> list[tuple[str, int]]:
    """找出所有可能的坎牌（>=3张相同字面）"""
    return [(char, count) for char, count in counter.items() if count >= 3]

def _find_sequences(counter: Counter, wild_count: int = 0) -> list[tuple]:
    """找出所有可能的顺子（含赖子通配）"""
    sequences = []
    for seq in ALL_SEQUENCES:
        chars_needed = list(set(seq))
        missing = sum(1 for c in chars_needed if counter.get(c, 0) <= 0)
        if missing <= wild_count:
            # 检查缺的字面是否都能用赖子通配
            ok = True
            for c in chars_needed:
                if counter.get(c, 0) <= 0 and c not in WILD_TARGETS:
                    ok = False
                    break
            if ok:
                sequences.append(seq)
    return sequences

def _can_form_melds(cards: list[Card], num_melds_needed: int,
                    allow_remainder: bool = False,
                    max_remainder: int = 0) -> list[list[Meld]]:
    """
    尝试将牌组合成指定数量的牌型。
    返回所有可能的牌型组合列表。
    """
    results = []
    counter = _get_char_counter(cards)
    wild_count = counter.get('赖', 0)
    _enum_melds(counter, [], num_melds_needed, cards, results,
                allow_remainder, max_remainder, wild_count)
    return results

def _enum_melds(counter: Counter, current_melds: list, needed: int,
                all_cards: list[Card], results: list,
                allow_remainder: bool, max_remainder: int,
                wild_count: int):
    """
    递归枚举所有可能的牌型组合。
    策略：每层只处理第一个可用字面（顺序不影响结果），
    但为该字面尝试所有可能的牌型（顺子/坎牌/扎牌/穿牌）。
    """
    if len(results) >= MAX_ENUM_RESULTS:
        return

    if needed == 0:
        if allow_remainder:
            remaining = sum(v for v in counter.values())
            if remaining <= max_remainder:
                results.append(current_melds[:])
        else:
            if all(v == 0 for v in counter.values()):
                results.append(current_melds[:])
        return

    if needed < 0:
        return

    # 剪枝
    remaining_total = sum(v for v in counter.values())
    min_needed = needed * 3
    if remaining_total < min_needed:
        return
    if not allow_remainder and remaining_total != min_needed:
        return

    available = [(c, n) for c, n in counter.items() if n > 0]
    if not available:
        return

    # 遍历所有可用字面，跳过无法组成任何牌型的字面
    # 这对 allow_remainder 模式至关重要（缺口牌可能无法组成牌型）
    for char, count in available:
        # 检查该字面是否能组成至少一种牌型
        can_form_any = False
        
        # 检查顺子
        for seq in ALL_SEQUENCES:
            if char in seq:
                seq_unique = list(set(seq))
                missing = [c for c in seq_unique if counter.get(c, 0) <= 0]
                if len(missing) <= wild_count and all(
                    c in WILD_TARGETS for c in missing
                ):
                    can_form_any = True
                    break
        
        # 检查坎牌/扎牌/穿牌
        if not can_form_any and char != '赖':
            if count >= 3:
                can_form_any = True
            elif count >= 2 and char in WILD_TARGETS and wild_count >= 1:
                can_form_any = True  # 赖子补足到3张
            elif count >= 1 and char in WILD_TARGETS and wild_count >= 2:
                can_form_any = True  # 赖子补足到3张
        
        if not can_form_any:
            continue  # 跳过无法组成牌型的字面（可能是缺口牌）

        # ---- 尝试顺子 ----
        for seq in ALL_SEQUENCES:
            if char in seq:
                seq_unique = list(set(seq))
                missing = [c for c in seq_unique if counter.get(c, 0) <= 0]
                if len(missing) <= wild_count and all(
                    c in WILD_TARGETS for c in missing
                ):
                    used_wild = 0
                    for c in seq_unique:
                        if counter.get(c, 0) > 0:
                            counter[c] -= 1
                        else:
                            counter['赖'] -= 1
                            used_wild += 1

                    meld = Meld(MeldType.SEQUENCE, seq[0], [])
                    current_melds.append(meld)
                    _enum_melds(counter, current_melds, needed - 1, all_cards,
                               results, allow_remainder, max_remainder,
                               wild_count - used_wild)
                    current_melds.pop()

                    for c in seq_unique:
                        if c in missing:
                            counter['赖'] += 1
                        else:
                            counter[c] += 1

        # ---- 尝试坎牌/扎牌/穿牌（含赖子通配） ----
        if char != '赖':
            # 穿牌: 5张
            actual = count
            wild_needed = 5 - actual
            if 0 < wild_needed <= wild_count and char in WILD_TARGETS:
                counter[char] -= actual
                counter['赖'] -= wild_needed
                meld = Meld(MeldType.CHUAN, char, [])
                current_melds.append(meld)
                _enum_melds(counter, current_melds, needed - 1, all_cards,
                           results, allow_remainder, max_remainder,
                           wild_count - wild_needed)
                current_melds.pop()
                counter[char] += actual
                counter['赖'] += wild_needed
            elif actual >= 5:
                counter[char] -= 5
                meld = Meld(MeldType.CHUAN, char, [])
                current_melds.append(meld)
                _enum_melds(counter, current_melds, needed - 1, all_cards,
                           results, allow_remainder, max_remainder, wild_count)
                current_melds.pop()
                counter[char] += 5

            # 扎牌: 4张
            actual = count
            wild_needed = 4 - actual
            if 0 < wild_needed <= wild_count and char in WILD_TARGETS:
                counter[char] -= actual
                counter['赖'] -= wild_needed
                meld = Meld(MeldType.ZHA, char, [])
                current_melds.append(meld)
                _enum_melds(counter, current_melds, needed - 1, all_cards,
                           results, allow_remainder, max_remainder,
                           wild_count - wild_needed)
                current_melds.pop()
                counter[char] += actual
                counter['赖'] += wild_needed
            elif actual >= 4:
                counter[char] -= 4
                meld = Meld(MeldType.ZHA, char, [])
                current_melds.append(meld)
                _enum_melds(counter, current_melds, needed - 1, all_cards,
                           results, allow_remainder, max_remainder, wild_count)
                current_melds.pop()
                counter[char] += 4

            # 坎牌: 3张
            actual = count
            wild_needed = 3 - actual
            if 0 < wild_needed <= wild_count and char in WILD_TARGETS:
                counter[char] -= actual
                counter['赖'] -= wild_needed
                meld = Meld(MeldType.TRIPLET, char, [])
                current_melds.append(meld)
                _enum_melds(counter, current_melds, needed - 1, all_cards,
                           results, allow_remainder, max_remainder,
                           wild_count - wild_needed)
                current_melds.pop()
                counter[char] += actual
                counter['赖'] += wild_needed
            elif actual >= 3:
                counter[char] -= 3
                meld = Meld(MeldType.TRIPLET, char, [])
                current_melds.append(meld)
                _enum_melds(counter, current_melds, needed - 1, all_cards,
                           results, allow_remainder, max_remainder, wild_count)
                current_melds.pop()
                counter[char] += 3
        
        # 尝试多个起始字面以提升覆盖率
        # 但限制尝试次数避免组合爆炸
        # 对于 needed <= 3 的情况，多尝试几个起始点很有帮助
        if needed <= 3:
            # 继续尝试下一个字面
            pass
        else:
            break  # needed > 3 时只尝试第一个字面避免爆炸

# ============================================================
# 听牌检测
# ============================================================

def check_ting(cards: list[Card]) -> dict:
    """
    检测是否满足听牌条件。

    返回:
    {
        "is_ting": bool,
        "ting_type": str | None,
        "best_score": int,
        "zhu_jing": str | None,
        "best_melds": list,
    }

    听牌条件:
    - 撂听: 8个完整牌型 + 1张独张 (25张)
    - 两听: 7个完整牌型 + 2张眼 + 2张等牌缺口 (25张)
    - 总胡数 >= 17
    """
    total_cards = len(cards)
    if total_cards < 24 or total_cards > 26:
        return {"is_ting": False, "ting_type": None, "best_score": 0,
                "zhu_jing": None, "best_melds": []}

    best_result = {
        "is_ting": False, "ting_type": None, "best_score": 0,
        "zhu_jing": None, "best_melds": []
    }

    if total_cards == 25:
        _check_liao_ting(cards, best_result)
        _check_liang_ting(cards, best_result)

    return best_result

def _check_liao_ting(cards: list[Card], best_result: dict):
    """撂听检测: 8个牌型(24张) + 1张独张 = 25张"""
    for i, card in enumerate(cards):
        remaining = [c for j, c in enumerate(cards) if j != i]
        melds_list = _can_form_melds(remaining, 8)
        for melds in melds_list:
            zj, score = find_best_zhu_jing(melds)
            if score >= 17 and score > best_result["best_score"]:
                best_result.update({
                    "is_ting": True, "ting_type": "撂听",
                    "best_score": score, "zhu_jing": zj,
                    "best_melds": melds
                })

def _check_liang_ting(cards: list[Card], best_result: dict):
    """
    两听检测: 7个牌型(21张) + 2张眼 + 2张等牌缺口 = 25张
    修复: 去掉眼后23张, 组成7组型牌(21张), 允许剩余2张作为等牌缺口
    """
    counter = _get_char_counter(cards)
    pairs = [(c, n) for c, n in counter.items() if n >= 2]

    for pair_char, pair_count in pairs:
        remaining_cards = []
        removed = 0
        for c in cards:
            if c.name == pair_char and removed < 2:
                removed += 1
                continue
            remaining_cards.append(c)

        melds_list = _can_form_melds(remaining_cards, 7,
                                     allow_remainder=True, max_remainder=2)
        for melds in melds_list:
            zj, score = find_best_zhu_jing(melds)
            if score >= 17 and score > best_result["best_score"]:
                best_result.update({
                    "is_ting": True, "ting_type": "两听",
                    "best_score": score, "zhu_jing": zj,
                    "best_melds": melds
                })

# ============================================================
# 有效操作判断
# ============================================================

def can_pen(hand_cards: list[Card], discarded_char: str) -> bool:
    """判断是否可以碰牌（对牌）"""
    if discarded_char == '赖':
        return False
    count = sum(1 for c in hand_cards if c.name == discarded_char)
    return count >= 2

def can_zhao(hand_cards: list[Card], hidden_melds: list[Meld],
             discarded_char: str) -> bool:
    """判断是否可以招牌（坎牌+旁家打出相同字面）"""
    if discarded_char == '赖':
        return False
    count = sum(1 for c in hand_cards if c.name == discarded_char)
    for meld in hidden_melds:
        if meld.char == discarded_char and meld.meld_type in (
            MeldType.TRIPLET, MeldType.ZHA, MeldType.CHUAN
        ):
            count += len(meld.cards)
    return count >= 3

def can_fan_from_discard(hidden_melds: list[Meld],
                         discarded_char: str) -> bool:
    """判断泛牌情形一：扎牌+旁家打出相同字面"""
    if discarded_char == '赖':
        return False
    for meld in hidden_melds:
        if (meld.char == discarded_char and
                meld.meld_type in (MeldType.ZHA, MeldType.CHUAN)):
            return True
    return False

def can_fan_from_hand(hand_cards: list[Card], open_melds: list[Meld]) -> bool:
    """判断泛牌情形二：招牌+手中有相同字面"""
    for meld in open_melds:
        if meld.meld_type == MeldType.ZHAO:
            zhao_char = meld.char
            if zhao_char in ('三', '五', '七'):
                has_extra = any(
                    c.name == zhao_char and c.id not in {mc.id for mc in meld.cards}
                    for c in hand_cards
                )
                if has_extra:
                    return True
    return False

def get_zha_opportunities(hand_cards: list[Card],
                          hidden_melds: list[Meld]) -> list[str]:
    """获取当前可以执行扎牌的字面列表"""
    counter = _get_char_counter(hand_cards)
    opportunities = []
    for char, count in counter.items():
        total = count
        for meld in hidden_melds:
            if meld.char == char and meld.meld_type == MeldType.TRIPLET:
                total += len(meld.cards)
        if total >= 4:
            has_zha_or_chuan = any(
                m.char == char and m.meld_type in (MeldType.ZHA, MeldType.CHUAN)
                for m in hidden_melds
            )
            if not has_zha_or_chuan:
                opportunities.append(char)
    return opportunities

def get_chuan_opportunities(hand_cards: list[Card],
                            hidden_melds: list[Meld]) -> list[str]:
    """获取当前可以执行穿牌的字面列表"""
    counter = _get_char_counter(hand_cards)
    opportunities = []
    for char, count in counter.items():
        total = count
        for meld in hidden_melds:
            if meld.char == char and meld.meld_type == MeldType.ZHA:
                total += len(meld.cards)
        if total >= 5:
            has_chuan = any(
                m.char == char and m.meld_type == MeldType.CHUAN
                for m in hidden_melds
            )
            if not has_chuan:
                opportunities.append(char)
    return opportunities

def get_swap_zha_opportunities(hand_cards: list[Card],
                               hidden_melds: list[Meld]) -> list[dict]:
    """获取换扎机会"""
    counter = _get_char_counter(hand_cards)
    opportunities = []
    existing_zha = {}
    for meld in hidden_melds:
        if meld.meld_type in (MeldType.ZHA, MeldType.CHUAN):
            existing_zha[meld.char] = meld
    if not existing_zha:
        return opportunities
    for char, count in counter.items():
        if count >= 4 and char not in existing_zha:
            for old_char in existing_zha:
                opportunities.append({
                    "old_char": old_char,
                    "new_char": char,
                })
    return opportunities

# ============================================================
# 胡牌检测
# ============================================================

def check_hu_with_card(hand_cards: list[Card], new_card: Card) -> dict:
    """检查加入新牌后是否可以胡牌（捉统判定）"""
    all_cards = hand_cards + [new_card]
    return check_hu_direct(all_cards)

def check_hu_direct(cards: list[Card], melds_needed: int = 8) -> dict:
    """
    检查是否真正胡牌。
    条件：手牌必须完整组成 melds_needed 组型牌 + 1对眼。
    melds_needed: 还需要组成的牌组数（明牌碰/招/泛已占一部分）
    """
    total = len(cards)
    # 需要的牌数 = melds_needed * 3 + 2(眼)
    needed = melds_needed * 3 + 2
    if total != needed:
        return {"is_ting": False, "ting_type": None, "best_score": 0,
                "zhu_jing": None, "best_melds": []}

    counter = _get_char_counter(cards)
    pairs = [(c, n) for c, n in counter.items() if n >= 2]

    best_result = {
        "is_ting": False, "ting_type": None, "best_score": 0,
        "zhu_jing": None, "best_melds": []
    }

    for pair_char, pair_count in pairs:
        remaining_cards = []
        removed = 0
        for c in cards:
            if c.name == pair_char and removed < 2:
                removed += 1
                continue
            remaining_cards.append(c)

        melds_list = _can_form_melds(remaining_cards, melds_needed)
        for melds in melds_list:
            zj, score = find_best_zhu_jing(melds)
            if score >= 17 and score > best_result["best_score"]:
                best_result.update({
                    "is_ting": True, "ting_type": "胡牌",
                    "best_score": score, "zhu_jing": zj,
                    "best_melds": melds
                })

    return best_result
