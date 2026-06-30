# -*- coding: utf-8 -*-
"""
湖北公安花牌 - AI分析模块
功能：断句(分块)、计胡、听牌分析、出牌推荐
"""

# 6个固定顺子
FIXED_SENTENCES = [
    ['上', '大', '人'],
    ['可', '知', '礼'],
    ['孔', '乙', '已'],
    ['化', '三', '千'],
    ['七', '十', '土'],
    ['八', '九', '子'],
]

# 8个数字顺子
NUM_SENTENCES = [
    ['乙', '二', '三'],
    ['二', '三', '四'],
    ['三', '四', '五'],
    ['四', '五', '六'],
    ['五', '六', '七'],
    ['六', '七', '八'],
    ['七', '八', '九'],
    ['八', '九', '十'],
]

ALL_SENTENCES = FIXED_SENTENCES + NUM_SENTENCES  # 共14种顺子
NUM_SEQ = ['乙', '二', '三', '四', '五', '六', '七', '八', '九', '十']

card_key = ['上', '大', '人', '可', '知', '礼', '孔', '乙', '已',
            '化', '三', '千', '二', '四', '五', '六', '七', '八',
            '九', '十', '子', '土', '赖']

HUA_TO_PI = {'壹': '乙', '叁': '三', '伍': '五', '柒': '七', '玖': '九'}
PI_TO_HUA = {'乙': '壹', '三': '叁', '五': '伍', '七': '柒', '九': '玖'}
RED_CHARS = {'壹', '叁', '伍', '柒', '玖'}
PI_CHARS = {'乙', '三', '五', '七', '九'}
ALL_JING = {'乙', '三', '五', '七', '九', '壹', '叁', '伍', '柒', '玖'}
LAI = '赖'


def normalize_name(name):
    return HUA_TO_PI.get(name, name)


def is_jing(name):
    return name in ALL_JING or normalize_name(name) in PI_CHARS


def is_red(name):
    return name in RED_CHARS


def is_pi(name):
    return name in PI_CHARS


def is_lai(name):
    return name == LAI


class GameAi:
    """牌型AI分析器"""

    def __init__(self):
        self.full_sets = []
        self.defect_sets = []
        self.defect_num = 0
        self.hu_points = 0
        self.best_partition = None
        self.ting_cards = []

    def reset(self):
        self.full_sets = []
        self.defect_sets = []
        self.defect_num = 0
        self.hu_points = 0
        self.best_partition = None
        self.ting_cards = []

    # ==================================================================
    # 断句分析（核心算法）
    # ==================================================================

    def chunking(self, card_count, fixed_melds=None):
        """
        断句分块：将手牌划分为若干完整句 + 缺口句

        参数:
            card_count: dict, 牌名->数量（不区分花皮精）
            fixed_melds: list of (牌名, 数量), 已固定的碰/扎/招牌组

        返回:
            (full_sets, defect_sets, defect_num, hu_points)
        """
        self.reset()
        cc = dict(card_count)

        if fixed_melds:
            for meld_name, count in fixed_melds:
                self.full_sets.append([meld_name] * count)

        best_result = self._search_partition(cc, [], 0)

        if best_result:
            self.full_sets.extend(best_result['full'])
            self.defect_sets = best_result['defect']
            self.defect_num = best_result['defect_num']
            self.best_partition = best_result
            self.hu_points = self.count_point(
                self.full_sets, self.defect_sets, card_count
            )

        return self.full_sets, self.defect_sets, self.defect_num, self.hu_points

    def _search_partition(self, cc, current_full, depth, max_depth=12):
        """递归搜索最佳分块方案"""
        if depth > max_depth:
            return None

        total = sum(cc.values())

        if total <= 2:
            defect = []
            for name, cnt in sorted(cc.items()):
                if cnt > 0:
                    defect.extend([name] * cnt)
            defect_num = self._calc_defect_num(defect)
            return {
                'full': list(current_full),
                'defect': defect,
                'defect_num': defect_num,
            }

        best = None

        # 策略1: 提取固定顺子
        for sent in FIXED_SENTENCES:
            a, b, c = sent
            if cc.get(a, 0) >= 1 and cc.get(b, 0) >= 1 and cc.get(c, 0) >= 1:
                new_cc = dict(cc)
                new_cc[a] -= 1
                new_cc[b] -= 1
                new_cc[c] -= 1
                self._clean_cc(new_cc)
                new_full = list(current_full) + [sent]
                result = self._search_partition(new_cc, new_full, depth + 1, max_depth)
                if result and (best is None or result['defect_num'] < best['defect_num']):
                    best = result

        # 策略2: 提取数字顺子
        for sent in NUM_SENTENCES:
            a, b, c = sent
            if cc.get(a, 0) >= 1 and cc.get(b, 0) >= 1 and cc.get(c, 0) >= 1:
                new_cc = dict(cc)
                new_cc[a] -= 1
                new_cc[b] -= 1
                new_cc[c] -= 1
                self._clean_cc(new_cc)
                new_full = list(current_full) + [sent]
                result = self._search_partition(new_cc, new_full, depth + 1, max_depth)
                if result and (best is None or result['defect_num'] < best['defect_num']):
                    best = result

        # 策略3: 提取刻子（三张相同）
        for name in sorted(cc.keys()):
            if cc.get(name, 0) >= 3:
                new_cc = dict(cc)
                new_cc[name] -= 3
                self._clean_cc(new_cc)
                new_full = list(current_full) + [[name, name, name]]
                result = self._search_partition(new_cc, new_full, depth + 1, max_depth)
                if result and (best is None or result['defect_num'] < best['defect_num']):
                    best = result

        # 策略4: 剩余牌数少时提取对子（眼）
        if total <= 5:
            for name in sorted(cc.keys()):
                if cc.get(name, 0) >= 2:
                    new_cc = dict(cc)
                    new_cc[name] -= 2
                    self._clean_cc(new_cc)
                    new_full = list(current_full) + [[name, name]]
                    result = self._search_partition(new_cc, new_full, depth + 1, max_depth)
                    if result and (best is None or result['defect_num'] < best['defect_num']):
                        best = result

        # 策略5: 以上都不行，剩余牌作为缺口
        if best is None:
            defect = []
            for name, cnt in sorted(cc.items()):
                if cnt > 0:
                    defect.extend([name] * cnt)
            defect_num = self._calc_defect_num(defect)
            best = {
                'full': list(current_full),
                'defect': defect,
                'defect_num': defect_num,
            }

        return best

    @staticmethod
    def _clean_cc(cc):
        to_del = [k for k, v in cc.items() if v <= 0]
        for k in to_del:
            del cc[k]

    @staticmethod
    def _calc_defect_num(defect_cards):
        """计算缺口数"""
        if len(defect_cards) == 0:
            return 0
        elif len(defect_cards) == 1:
            return 2
        elif len(defect_cards) == 2:
            a, b = defect_cards[0], defect_cards[1]
            if a == b:
                return 1  # 对子，缺1张成刻子
            if a in NUM_SEQ and b in NUM_SEQ:
                try:
                    ia, ib = NUM_SEQ.index(a), NUM_SEQ.index(b)
                    if abs(ia - ib) == 1:
                        return 1  # 半顺子（口）
                except ValueError:
                    pass
            for sent in FIXED_SENTENCES:
                if a in sent and b in sent and a != b:
                    return 1
            return 2
        else:
            return len(defect_cards)

    # ==================================================================
    # 计胡系统
    # ==================================================================

    def count_point(self, full_sets, defect_sets, card_count, main_jing=None):
        """计胡：分析每组成句的胡数"""
        if main_jing is None:
            main_jing = self._choose_main_jing(full_sets, card_count)

        total = 0
        for meld in full_sets:
            total += self._calc_meld_points(meld, main_jing, card_count)
        return total

    def _choose_main_jing(self, full_sets, card_count):
        """自动选择主精：遍历所有可能的精牌，选择使胡数最大的方案"""
        candidates = []
        for n in PI_CHARS:
            if card_count.get(n, 0) > 0:
                candidates.append(n)
            hua = PI_TO_HUA.get(n, '')
            if hua and card_count.get(hua, 0) > 0:
                candidates.append(n)
        if not candidates:
            candidates = list(PI_CHARS)

        best_points = -1
        best_main = '三'
        for main in candidates:
            pts = 0
            for meld in full_sets:
                pts += self._calc_meld_points(meld, main, card_count)
            if pts > best_points:
                best_points = pts
                best_main = main
        return best_main

    def _calc_meld_points(self, meld, main_jing, card_count):
        """计算一组牌的胡数"""
        if len(meld) < 2:
            return 0

        if len(meld) == 3 and meld[0] == meld[1] == meld[2]:
            return self._calc_pung_points(meld[0], main_jing)
        if len(meld) == 2 and meld[0] == meld[1]:
            return self._calc_pair_points(meld[0], main_jing)
        if len(meld) == 3:
            return self._calc_sequence_points(meld, main_jing)
        if len(meld) >= 4:
            return self._calc_kong_points(meld[0], main_jing)
        return 0

    def _calc_pung_points(self, card_name, main_jing):
        """刻子计胡"""
        base = normalize_name(card_name)
        is_main = (base == main_jing)

        if card_name in RED_CHARS:
            pts = 7
        elif is_jing(card_name):
            pts = 1 + (1 if card_name in RED_CHARS else 0)
        else:
            pts = 0

        if is_main:
            pts *= 2
        return pts

    def _calc_pair_points(self, card_name, main_jing):
        """对子（眼）计胡"""
        base = normalize_name(card_name)
        is_main = (base == main_jing)

        if base in ('乙', '九'):
            return 0
        if base in ('三', '五', '七'):
            pts = 1
        elif is_jing(card_name):
            pts = 2
        else:
            return 0

        if is_main:
            pts *= 2
        return pts

    def _calc_sequence_points(self, meld, main_jing):
        """顺子计胡"""
        pts = 0
        for card in meld:
            base = normalize_name(card)
            if is_jing(card) or is_jing(base):
                card_pts = 1
                if card in RED_CHARS:
                    card_pts += 1
                if base == main_jing:
                    card_pts *= 2
                pts += card_pts
        return pts

    def _calc_kong_points(self, card_name, main_jing):
        """杠子（扎牌/招牌）计胡"""
        base = normalize_name(card_name)
        is_main = (base == main_jing)

        if card_name in RED_CHARS:
            pts = 10
        elif is_jing(card_name):
            pts = 4
        else:
            pts = 2

        if is_main:
            pts *= 2
        return pts

    # ==================================================================
    # 听牌分析
    # ==================================================================

    def analyze_ting(self, card_count, remaining_cards, fixed_melds=None):
        """分析听牌状态"""
        full_sets, defect_sets, defect_num, hu_points = self.chunking(
            card_count, fixed_melds
        )

        result = {
            'is_ting': False,
            'ting_type': None,
            'ting_cards': [],
            'ting_details': {},
            'defect_num': defect_num,
            'hu_points': hu_points,
        }

        if defect_num == 0:
            result['is_ting'] = True
            result['ting_type'] = '胡牌'
            return result

        if defect_num == 1:
            result['is_ting'] = True
            result['ting_type'] = '两听' if len(full_sets) <= 7 else '摞听'
            if defect_sets:
                result['ting_cards'] = self._find_ting_cards(
                    defect_sets, card_count, remaining_cards
                )
                for card in result['ting_cards']:
                    result['ting_details'][card] = {
                        'after_hu': hu_points + self._calc_hu_add(card),
                    }

        return result

    def _find_ting_cards(self, defect_sets, card_count, remaining_cards):
        """根据缺口牌组，找出能胡的牌"""
        if not defect_sets:
            return []

        candidates = set()
        for d in defect_sets:
            base = normalize_name(d)
            if base in card_key:
                candidates.add(base)
            if base in NUM_SEQ:
                idx = NUM_SEQ.index(base)
                if idx > 0:
                    candidates.add(NUM_SEQ[idx - 1])
                if idx < len(NUM_SEQ) - 1:
                    candidates.add(NUM_SEQ[idx + 1])

        if remaining_cards:
            remaining_set = set(remaining_cards)
            candidates = candidates & remaining_set

        return sorted(candidates)

    def _calc_hu_add(self, card_name, main_jing=None):
        """计算胡某张牌后增加的胡数"""
        if main_jing is None:
            main_jing = '三'
        base = normalize_name(card_name)
        if is_jing(card_name) or is_jing(base):
            pts = 1
            if card_name in RED_CHARS:
                pts += 1
            if base == main_jing:
                pts *= 2
            return pts
        return 0

    # ==================================================================
    # 出牌推荐
    # ==================================================================

    def recommend_discard(self, card_count, remaining_cards, fixed_melds=None):
        """推荐出牌"""
        recommendations = []

        for card in sorted(card_count.keys()):
            if card_count[card] <= 0:
                continue

            new_cc = dict(card_count)
            new_cc[card] -= 1
            self._clean_cc(new_cc)

            full_sets, defect_sets, defect_num, hu_points = self.chunking(
                new_cc, fixed_melds
            )

            score = -defect_num * 10

            if defect_num == 1:
                score += 50
                ting_cards = self._find_ting_cards(defect_sets, new_cc, remaining_cards)
                score += len(ting_cards) * 5

            if is_jing(card):
                score -= 3
            if card_count[card] == 1:
                score += 2

            reason = self._get_discard_reason(defect_num, card)
            recommendations.append((card, score, reason))

        recommendations.sort(key=lambda x: -x[1])
        return recommendations

    @staticmethod
    def _get_discard_reason(defect_num, card):
        if defect_num == 0:
            return f"打出{card}后胡牌"
        elif defect_num == 1:
            return f"打出{card}后听牌"
        elif defect_num <= 3:
            return f"打出{card}，缺口{defect_num}"
        else:
            return f"打出{card}（孤张）"

    # ==================================================================
    # 兼容旧接口
    # ==================================================================

    def make_sets(self, a, b, c, x, y, z):
        """句型分析（兼容旧接口）"""
        self.full_sets = []
        self.defect_sets = []
        self.defect_num = 0

        if min(x, y, z) >= 3:
            self.full_sets.append([a, b, c])
            x = y = z = 0
        else:
            for obj, count in [(a, x), (b, y), (c, z)]:
                full_count, defect_count = divmod(count, 3)
                for _ in range(full_count):
                    self.full_sets.append([obj, obj, obj])
                if obj == a:
                    x = defect_count
                elif obj == b:
                    y = defect_count
                else:
                    z = defect_count

        while x > 0 and y > 0 and z > 0:
            self.full_sets.append([a, b, c])
            x -= 1
            y -= 1
            z -= 1

        remaining = [x, y, z]
        non_zero = [v for v in remaining if v > 0]
        if len(non_zero) == 0:
            self.defect_num += 0
        elif len(non_zero) == 2:
            if non_zero[0] == non_zero[1] == 1:
                self.defect_num += 1
            elif sum(non_zero) == 2:
                self.defect_num += 1
            elif sum(non_zero) == 4:
                self.defect_num += 2
            elif sum(non_zero) == 3:
                self.defect_num += 3
        elif len(non_zero) == 1:
            if non_zero[0] == 1:
                self.defect_num += 2
            elif non_zero[0] == 2:
                self.defect_num += 1

        defect_cards = []
        for obj, cnt in [(a, x), (b, y), (c, z)]:
            if cnt > 0:
                defect_cards.extend([obj] * cnt)
        self.defect_sets = defect_cards

        return self.full_sets, self.defect_sets, self.defect_num

    def is_suitable(self, sent, target_str, n):
        """判断手牌原型句是否能适配成型句型（兼容旧接口）"""
        mlist = list(target_str)
        tlist = list(sent)
        dd = {k: mlist.count(k) for k in tlist}
        d = {k: mlist.count(k) % 3 for k in tlist}
        return d


if __name__ == "__main__":
    ai = GameAi()

    full, defect, defect_num = ai.make_sets('上', '大', '人', 3, 1, 3)
    print("=== make_sets 测试 ===")
    print("Full sets:", full)
    print("Defect sets:", defect)
    print("Defect num:", defect_num)

    print("\n=== chunking 测试 ===")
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
    print(f"Full sets ({len(full)}): {full}")
    print(f"Defect: {defect}")
    print(f"Defect num: {dnum}")
    print(f"Hu points: {pts}")

    print("\n=== 出牌推荐测试 ===")
    recs = ai.recommend_discard(test_hand, ['上', '大', '人'])
    for card, score, reason in recs[:5]:
        print(f"  {card}: score={score}, {reason}")
