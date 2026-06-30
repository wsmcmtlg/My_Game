# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 增强AI决策模块
三级AI决策引擎：新手(保守)/大师(均衡)/老千(激进+记牌)
围绕112张物理牌构建，所有分析直接操作Card对象。
"""

import random
from collections import Counter
from .card import Card, sort_cards
from .melds import (
    MeldType, ALL_SEQUENCES, SEQUENCE_SET,
    JING_CHARS, RED_JING, BLACK_JING, WILD_TARGETS, Meld,
)
from .scoring import calc_total, find_best_zhu_jing
from .player import Player
from .analyzer import (
    check_ting, check_hu_direct, _get_char_counter,
    _can_form_melds, _enum_melds,
)


# ============================================================
# 手牌强度评估
# ============================================================

class HandStrengthEvaluator:
    """手牌强度评估器"""

    @staticmethod
    def evaluate(cards: list[Card], hidden_melds: list[Meld],
                 open_melds: list[Meld]) -> float:
        """
        评估手牌强度（0.0 ~ 1.0）。
        基于：已成型牌型数、缺口数、胡数潜力、精牌质量。
        """
        all_cards = cards[:]
        for m in hidden_melds:
            all_cards.extend(m.cards)
        for m in open_melds:
            all_cards.extend(m.cards)

        total = len(all_cards)
        if total < 3:
            return 0.0

        # 已成型牌型数
        formed = len(hidden_melds) + len(open_melds)

        # 手牌缺口评估
        counter = _get_char_counter(cards)
        total_pairs = sum(1 for c, n in counter.items() if n >= 2)
        total_trips = sum(1 for c, n in counter.items() if n >= 3)

        # 顺子潜力
        seq_potential = 0
        for seq in ALL_SEQUENCES:
            chars_in_seq = [c for c in cards if c.name in seq]
            if len(chars_in_seq) >= 2:
                seq_potential += 1

        # 精牌质量
        jing_score = 0
        for c in cards:
            if c.is_wild:
                jing_score += 3
            elif c.is_red_jing:
                jing_score += 2 if c.is_hua else 1
            elif c.is_black_jing:
                jing_score += 1 if c.is_hua else 0

        # 综合评分
        hand_size = len(cards)
        if hand_size == 0:
            return 0.0

        score = (
            formed * 0.15 +
            total_pairs * 0.10 +
            total_trips * 0.15 +
            min(seq_potential * 0.05, 0.3) +
            min(jing_score * 0.05, 0.3)
        )

        # 归一化到 0~1
        return min(score, 1.0)


# ============================================================
# 听牌分析器
# ============================================================

class TingAnalyzer:
    """听牌分析器：评估出某张牌后是否能听牌"""

    @staticmethod
    def analyze_after_discard(cards: list[Card], discard_card: Card,
                               hidden_melds: list[Meld],
                               open_melds: list[Meld]) -> dict:
        """
        分析打出某张牌后是否能听牌。
        返回: {"can_ting": bool, "ting_type": str, "ting_count": int, "score": int}
        """
        # 模拟出牌
        remaining = [c for c in cards if c.id != discard_card.id]

        # 加上暗牌和明牌组合
        all_for_analysis = remaining[:]
        for m in hidden_melds:
            all_for_analysis.extend(m.cards)
        for m in open_melds:
            all_for_analysis.extend(m.cards)

        # 检查听牌
        result = check_ting(all_for_analysis)
        return {
            "can_ting": result["is_ting"],
            "ting_type": result["ting_type"],
            "score": result["best_score"],
            "zhu_jing": result["zhu_jing"],
        }

    @staticmethod
    def find_best_ting_discard(cards: list[Card],
                                hidden_melds: list[Meld],
                                open_melds: list[Meld]) -> list[dict]:
        """
        找出所有能听牌的出牌选择，按听牌质量排序。
        返回: [{"card": Card, "ting_type": str, "score": int, "quality": float}, ...]
        """
        results = []
        for card in cards:
            analysis = TingAnalyzer.analyze_after_discard(
                cards, card, hidden_melds, open_melds
            )
            if analysis["can_ting"]:
                # 听牌质量：胡数越高越好
                quality = analysis["score"] / 100.0
                results.append({
                    "card": card,
                    "ting_type": analysis["ting_type"],
                    "score": analysis["score"],
                    "quality": quality,
                })

        # 按质量降序
        results.sort(key=lambda r: r["quality"], reverse=True)
        return results


# ============================================================
# 危险度评估
# ============================================================

class DangerEvaluator:
    """出牌危险度评估器"""

    @staticmethod
    def evaluate(card: Card, players: list, current_player_idx: int,
                 draw_pile_count: int) -> float:
        """
        评估打出某张牌的危险度（0.0 ~ 1.0）。
        基于：旁家手牌中该字面数量、剩余牌数、游戏阶段。
        """
        danger = 0.0
        current = players[current_player_idx]

        for other in players:
            if other.id == current_player_idx:
                continue

            # 旁家手牌中该字面的数量
            same_in_other = sum(1 for c in other.hand_cards
                               if c.name == card.name)

            # 旁家明牌中该字面的数量
            same_in_open = 0
            for meld in other.open_melds:
                if meld.char == card.name:
                    same_in_open += len(meld.cards)

            # 如果旁家已有2张，打出可能被碰
            if same_in_other >= 2:
                danger += 0.3

            # 如果旁家已有3张（坎牌），打出可能被招
            if same_in_other >= 3 or (same_in_other >= 1 and
                any(m.char == card.name and m.meld_type == MeldType.TRIPLET
                    for m in other.hidden_melds)):
                danger += 0.4

            # 如果旁家手牌+明牌>=3，可能胡牌
            if same_in_other + same_in_open >= 3:
                danger += 0.5

        # 赖子永远不危险
        if card.is_wild:
            danger = 0.0

        # 红精危险度较低（旁家不太可能打出）
        if card.is_red_jing:
            danger *= 0.5

        # 游戏阶段：余牌越少，危险度越高（后期点炮风险大）
        phase_factor = max(0.5, 1.0 - draw_pile_count / 36.0)
        danger *= phase_factor

        return min(danger, 1.0)


# ============================================================
# 对手行为追踪
# ============================================================

class OpponentTracker:
    """对手行为追踪器（老千级专用）"""

    def __init__(self):
        self.discard_history: dict[int, list[str]] = {}  # player_idx -> [chars]
        self.pen_history: dict[int, list[str]] = {}      # player_idx -> [chars]
        self.zhao_history: dict[int, list[str]] = {}     # player_idx -> [chars]
        self.zha_history: dict[int, list[str]] = {}      # player_idx -> [chars]
        self.remaining_counts: dict[str, int] = {}       # char -> remaining in deck

    def record_discard(self, player_idx: int, char: str):
        """记录出牌"""
        if player_idx not in self.discard_history:
            self.discard_history[player_idx] = []
        self.discard_history[player_idx].append(char)

    def record_pen(self, player_idx: int, char: str):
        """记录碰牌"""
        if player_idx not in self.pen_history:
            self.pen_history[player_idx] = []
        self.pen_history[player_idx].append(char)

    def record_zhao(self, player_idx: int, char: str):
        """记录招牌"""
        if player_idx not in self.zhao_history:
            self.zhao_history[player_idx] = []
        self.zhao_history[player_idx].append(char)

    def record_zha(self, player_idx: int, char: str):
        """记录扎牌"""
        if player_idx not in self.zha_history:
            self.zha_history[player_idx] = []
        self.zha_history[player_idx].append(char)

    def update_remaining(self, all_chars: list[str]):
        """更新剩余牌计数"""
        self.remaining_counts = Counter(all_chars)

    def get_dangerous_chars(self, player_idx: int) -> set[str]:
        """
        获取某玩家可能需要的字面（他还没打出的字面）。
        老千级利用此信息规避点炮。
        """
        # 已打出的字面 = 安全
        safe = set(self.discard_history.get(player_idx, []))

        # 已碰/招的字面 = 还需要更多
        needed = set()
        for ch in self.pen_history.get(player_idx, []):
            needed.add(ch)
        for ch in self.zhao_history.get(player_idx, []):
            needed.add(ch)

        return needed - safe

    def estimate_hand_chars(self, player_idx: int) -> set[str]:
        """
        估算某玩家手牌中可能有的字面。
        基于：他还没打出的字面 - 已明牌的字面。
        """
        all_chars = set(JING_CHARS | {'上', '大', '人', '可', '知', '礼',
                                       '化', '千', '孔', '已',
                                       '二', '四', '六', '八', '十', '子', '土'})
        discarded = set(self.discard_history.get(player_idx, []))
        return all_chars - discarded


# ============================================================
# 增强AI决策器
# ============================================================

class EnhancedAIDecider:
    """增强AI决策器"""

    def __init__(self):
        self.tracker = OpponentTracker()
        self.hand_eval = HandStrengthEvaluator()
        self.ting_analyzer = TingAnalyzer()
        self.danger_eval = DangerEvaluator()

    def reset(self):
        """重置追踪状态（新一局时调用）"""
        self.tracker = OpponentTracker()

    # ---------- 出牌决策 ----------

    def choose_discard(self, player: Player, engine, cfg: dict) -> Card:
        """
        选择出哪张牌（三级AI）。
        新手：孤张优先，低评分
        大师：评分排序，听牌分析
        老千：全局最优，点炮规避，听牌判断
        """
        cards = player.hand_cards
        if not cards:
            return None

        level_name = cfg.get("name", "大师")

        # 第一步：听牌分析（大师/老千级）
        if cfg.get("discard_use_ting", False):
            ting_results = self.ting_analyzer.find_best_ting_discard(
                cards, player.hidden_melds, player.open_melds
            )
            if ting_results:
                # 有能听牌的出法，选听牌质量最高的
                return ting_results[0]["card"]

        # 第二步：评分排序
        candidates = []
        for card in cards:
            score = self._score_discard(card, player, engine, cfg)
            candidates.append((score, card))

        # 按分数升序（分数越低越该出）
        candidates.sort(key=lambda x: x[0])

        # 新手级：有一定随机性
        if level_name == "新手":
            # 在前3名中随机选
            top_n = min(3, len(candidates))
            idx = random.randint(0, top_n - 1)
            return candidates[idx][1]

        # 大师/老千级：选分数最低的
        return candidates[0][1]

    def _score_discard(self, card: Card, player: Player,
                       engine, cfg: dict) -> float:
        """
        对一张牌给出出牌评分（分数越低越该出）。
        综合：顺子价值、坎牌价值、精牌价值、危险度、听牌潜力。
        """
        score = 0.0

        # 1. 顺子价值
        in_sequences = 0
        for seq in SEQUENCE_SET:
            if card.name in seq:
                other_chars = [c for c in seq if c != card.name]
                has_others = sum(1 for c in player.hand_cards
                               if c.name in other_chars and c.id != card.id)
                if has_others >= len(other_chars):
                    in_sequences += 1
        score -= in_sequences * 8  # 能组成顺子的牌保留价值高

        # 2. 坎牌价值
        same_count = sum(1 for c in player.hand_cards
                       if c.name == card.name and c.id != card.id)
        if same_count >= 2:
            score -= 12  # 能组成坎牌，高保留
        elif same_count == 1:
            score -= 5   # 有对子，保留
        elif same_count == 0:
            score += 3   # 孤张，优先出

        # 3. 精牌价值
        if card.is_wild:
            score -= 20  # 赖子最高保留
        elif card.is_red_jing:
            score -= 8   # 红精高保留
        elif card.is_black_jing:
            score -= 3   # 黑精适当保留

        # 4. 危险度（老千级重点考虑）
        if cfg.get("discard_use_ting", False):
            danger = self.danger_eval.evaluate(
                card, engine.players, player.id, len(engine.draw_pile)
            )
            score += danger * 15  # 危险牌加分=降低出牌优先级

            # 老千级：利用对手追踪
            if cfg.get("name") == "老千":
                for other in engine.players:
                    if other.id != player.id:
                        dangerous = self.tracker.get_dangerous_chars(other.id)
                        if card.name in dangerous:
                            score += 10  # 对手可能需要的牌，不出

        # 5. 听牌潜力（大师/老千级）
        if cfg.get("discard_use_ting", False):
            # 简单评估：打出后是否离听牌更近
            remaining_after = [c for c in player.hand_cards if c.id != card.id]
            counter = _get_char_counter(remaining_after)
            pairs = sum(1 for c, n in counter.items() if n >= 2)
            if pairs >= 2:
                score -= 3  # 对子多，听牌潜力大

        return score

    # ---------- 扎牌决策 ----------

    def should_zha(self, player: Player, char: str, cfg: dict) -> bool:
        """判断是否应该扎牌"""
        prob = cfg["zha_prob"]

        # 评估扎牌收益
        benefit = self._estimate_zha_benefit(player, char)

        # 新手：低概率
        # 大师：中等概率+收益评估
        # 老千：高概率+收益评估
        if cfg.get("name") == "老千":
            if benefit > 0:
                prob = min(prob + 0.2, 1.0)
        elif cfg.get("name") == "大师":
            if benefit > 0:
                prob = min(prob + 0.1, 1.0)

        return random.random() < prob

    def _estimate_zha_benefit(self, player: Player, char: str) -> int:
        """估算扎牌收益（胡数增量）"""
        # 简单评估：扎牌后胡数
        # 如果是精牌扎牌，收益高
        if char in RED_JING:
            return 10
        elif char in BLACK_JING:
            return 3
        # 普通牌扎牌
        for c in player.hand_cards:
            if c.name == char:
                if c.is_red:
                    return 4
                return 2
        return 1

    # ---------- 碰牌决策 ----------

    def should_pen(self, player: Player, discarded_char: str,
                   cfg: dict) -> bool:
        """判断是否应该碰牌"""
        prob = cfg["pen_prob"]

        # 评估碰牌对牌型的影响
        counter = _get_char_counter(player.hand_cards)
        pairs = sum(1 for c, n in counter.items() if n >= 2)

        # 如果碰了会破坏顺子，降低概率
        in_sequence = False
        for seq in ALL_SEQUENCES:
            if discarded_char in seq:
                other_chars = [c for c in seq if c != discarded_char]
                has_others = sum(1 for c in player.hand_cards
                               if c.name in other_chars)
                if has_others >= len(other_chars):
                    in_sequence = True
                    break

        if in_sequence:
            prob *= 0.3  # 破坏顺子时不太可能碰

        # 对子多时碰牌收益高
        if pairs >= 3:
            prob = min(prob + 0.2, 1.0)

        return random.random() < prob

    # ---------- 穿牌/换扎决策 ----------

    def should_chuan(self, cfg: dict) -> bool:
        """判断是否应该穿牌"""
        return random.random() < cfg["chuan_prob"]

    def should_swap_zha(self, cfg: dict) -> bool:
        """判断是否应该换扎"""
        return random.random() < cfg["swap_zha_prob"]

    # ---------- 游戏阶段感知 ----------

    @staticmethod
    def get_game_phase(draw_pile_count: int) -> str:
        """
        获取游戏阶段。
        发展期：余牌 > 20
        过渡期：10 < 余牌 <= 20
        冲刺期：余牌 <= 10
        """
        if draw_pile_count > 20:
            return "发展期"
        elif draw_pile_count > 10:
            return "过渡期"
        return "冲刺期"

    @staticmethod
    def get_phase_factor(draw_pile_count: int) -> dict:
        """
        获取阶段因子。
        发展期：攻击性强，安全要求低
        过渡期：均衡
        冲刺期：安全优先，听牌优先
        """
        phase = EnhancedAIDecider.get_game_phase(draw_pile_count)
        factors = {
            "发展期": {"agg": 1.2, "safe": 0.6, "ting_weight": 0.5},
            "过渡期": {"agg": 1.0, "safe": 1.0, "ting_weight": 1.0},
            "冲刺期": {"agg": 0.7, "safe": 1.5, "ting_weight": 1.5},
        }
        return factors.get(phase, factors["过渡期"])
