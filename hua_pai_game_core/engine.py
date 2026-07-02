# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 游戏引擎模块
核心调度器，管理游戏状态流转和操作处理。
围绕112张物理牌构建，所有操作直接操作Card对象。
"""

import random
from enum import Enum
from .card import Card, create_deck, sort_cards
from .player import Player
from .melds import MeldType, WinType, FanType
from .analyzer import check_ting, check_hu_direct, can_pen, can_zhao, can_fan_from_discard, SEQUENCE_SET
from .ai_enhanced import EnhancedAIDecider


class AILevel:
    """AI难度等级配置"""
    NOVICE = "novice"      # 新手：保守，低碰低扎
    MASTER = "master"       # 大师：均衡，中等概率
    CHEATER = "cheater"     # 老千：激进，高碰高扎，记牌规避

    @staticmethod
    def get_config(level: str) -> dict:
        """获取AI等级配置"""
        configs = {
            AILevel.NOVICE: {
                "name": "新手",
                "zha_prob": 0.4,       # 扎牌概率
                "pen_prob": 0.3,        # 碰牌概率
                "chuan_prob": 0.5,      # 穿牌概率
                "swap_zha_prob": 0.1,   # 换扎概率
                "discard_use_ting": False,  # 出牌是否用听牌分析
                "zha_priority": "low",     # 扎牌优先级
            },
            AILevel.MASTER: {
                "name": "大师",
                "zha_prob": 0.7,
                "pen_prob": 0.6,
                "chuan_prob": 0.7,
                "swap_zha_prob": 0.3,
                "discard_use_ting": True,
                "zha_priority": "medium",
            },
            AILevel.CHEATER: {
                "name": "老千",
                "zha_prob": 0.9,
                "pen_prob": 0.8,
                "chuan_prob": 0.9,
                "swap_zha_prob": 0.5,
                "discard_use_ting": True,
                "zha_priority": "high",
            },
        }
        return configs.get(level, configs[AILevel.MASTER])


class GameState(Enum):
    """游戏状态"""
    INIT = "init"
    SHUFFLE = "shuffle"
    DEAL = "deal"
    ZHA_PHASE = "zha_phase"
    DEALER_CHECK_HU = "dealer_check_hu"
    DEALER_DISCARD = "dealer_discard"
    PLAYER_RESPONSE = "player_response"
    DRAW_CARD = "draw_card"
    SELF_CHECK = "self_check"
    PLAYER_DISCARD = "player_discard"
    PEN_DISCARD = "pen_discard"
    GAME_OVER = "game_over"
    SETTLE = "settle"


class GameEngine:
    """花牌游戏引擎"""

    ACTION_TIMEOUT = 20
    HU_TIMEOUT = 30

    def __init__(self):
        self.state = GameState.INIT
        self.players: list[Player] = []
        self.draw_pile: list[Card] = []
        self.round_number: int = 0
        self.current_player_idx: int = 0
        self.dealer_idx: int = 0
        self.human_idx: int = 0
        self.last_discard: Card | None = None
        self.last_discard_player: int = -1
        self.winner: Player | None = None
        self.win_type: WinType | None = None
        self.game_log: list[dict] = []
        self.ai_levels: dict[int, str] = {}  # player_idx -> AILevel
        self.ai_decider = EnhancedAIDecider()

    def set_ai_level(self, player_idx: int, level: str):
        """设置AI难度等级"""
        self.ai_levels[player_idx] = level

    def get_ai_config(self, player_idx: int) -> dict:
        """获取AI配置"""
        level = self.ai_levels.get(player_idx, AILevel.MASTER)
        return AILevel.get_config(level)

    # ============================================================
    # 游戏初始化
    # ============================================================

    def init_game(self, player_names: list[str] | None = None,
                  ai_players: list[int] | None = None) -> dict:
        """
        初始化游戏。
        player_names: 3个玩家名称
        ai_players: AI玩家索引列表
        """
        self.game_log = []
        if player_names is None:
            player_names = ["玩家1", "玩家2", "玩家3"]
        if ai_players is None:
            ai_players = [1, 2]

        self.players = []
        for i in range(3):
            p = Player(i, player_names[i], is_ai=(i in ai_players))
            self.players.append(p)

        return self._log_action("init", {"players": player_names, "ai": ai_players})

    def start_round(self) -> dict:
        """
        开始新一局。
        1. 洗牌
        2. 掷骰子定庄（首轮）或连庄/换庄
        3. 发牌
        """
        self.state = GameState.SHUFFLE
        self.ai_decider.reset()
        self.winner = None
        self.win_type = None
        self.last_discard = None
        self.discard_log = []
        # 重置所有牌的操作标签
        for p in self.players:
            for c in p.hand_cards:
                c.tag = ""
            for m in p.hidden_melds:
                for c in m.cards:
                    c.tag = ""
            for m in p.open_melds:
                for c in m.cards:
                    c.tag = ""
            for c in p.discard_pile:
                c.tag = ""
        for c in self.draw_pile:
            c.tag = ""
        if self.last_discard:
            self.last_discard.tag = ""

        # 重置玩家状态
        for p in self.players:
            p.hand_cards = []
            p.open_melds = []
            p.hidden_melds = []
            p.discard_pile = []
            p.is_active = False
            p.hu_eligible = True

        # 创建并洗牌（112张物理牌）
        deck = create_deck()
        random.shuffle(deck)

        # 首轮掷骰定庄
        if self.round_number == 0:
            dice = [random.randint(1, 6) for _ in range(3)]
            total = sum(dice)
            self.dealer_idx = total % 3

        # 设置座位（固定不变：player[0]=底部庄家位, player[1]=右侧下家, player[2]=左侧上家）
        self.players[0].seat_index = 0  # 人类玩家（底部）
        self.players[1].seat_index = 1  # 下家（右侧）
        self.players[2].seat_index = 2  # 上家（左侧）
        self.players[self.dealer_idx].is_dealer = True

        # 发牌：庄家26张，上家/下家各25张
        hands = self._deal_cards(deck)
        for i, p in enumerate(self.players):
            p.receive_cards(hands[i])

        # 余牌池
        dealt_count = 26 + 25 + 25  # = 76
        self.draw_pile = deck[dealt_count:]

        self.round_number += 1
        self.state = GameState.ZHA_PHASE

        result = {
            "round": self.round_number,
            "dealer": self.dealer_idx,
            "dice": [random.randint(1, 6) for _ in range(3)] if self.round_number == 1 else None,
            "hands": {i: len(h) for i, h in hands.items()},
            "draw_pile_count": len(self.draw_pile),
        }
        self._log_action("start_round", result)
        return result

    def _deal_cards(self, deck: list[Card]) -> dict[int, list[Card]]:
        """
        发牌：庄家26张，上家/下家各25张。
        发牌顺序：庄家→下家→上家 循环。
        """
        dealer = self.dealer_idx
        xiajia = (dealer + 1) % 3
        shangjia = (dealer + 2) % 3
        hands = {dealer: [], xiajia: [], shangjia: []}
        # 前25轮：每轮3家各1张
        for i in range(25):
            hands[dealer].append(deck[i * 3])
            hands[xiajia].append(deck[i * 3 + 1])
            hands[shangjia].append(deck[i * 3 + 2])
        # 第26张给庄家
        hands[dealer].append(deck[75])
        return hands

    # ============================================================
    # 反向扎牌阶段
    # ============================================================

    def zha_phase(self) -> dict:
        """
        反向扎牌阶段（上家→下家→庄家）。
        每个玩家可选择是否扎牌。
        """
        self.state = GameState.ZHA_PHASE
        order = self._get_reverse_order()
        results = []

        for pidx in order:
            player = self.players[pidx]
            opportunities = player.get_valid_actions_on_draw()
            zha_actions = [a for a in opportunities if a["action"] == "zha"]

            for action in zha_actions:
                if player.is_ai:
                    should_zha = self._ai_should_zha(player, action["char"])
                    if should_zha:
                        meld = player.execute_zha(action["char"])
                        if meld:
                            if self.draw_pile:
                                card = self.draw_pile.pop()  # 取最后一张
                                player.draw_card(card)
                            results.append({
                                "player": pidx, "action": "zha",
                                "char": action["char"],
                            })
                            self._log_action("zha", {
                                "player": pidx, "char": action["char"],
                            })

        self.state = GameState.DEALER_CHECK_HU
        return {"actions": results}

    def _ai_should_zha(self, player: Player, char: str) -> bool:
        """AI扎牌决策（基于增强AI决策器）"""
        cfg = self.get_ai_config(player.id)
        return self.ai_decider.should_zha(player, char, cfg)
    def dealer_check_hu(self) -> dict:
        """庄家天胡判定"""
        self.state = GameState.DEALER_CHECK_HU
        dealer = self.players[self.dealer_idx]
        hu_result = check_hu_direct(dealer.get_hand_for_analysis())

        if hu_result["is_ting"]:
            self.winner = dealer
            self.win_type = WinType.TIAN_HU
            self.state = GameState.GAME_OVER
            self._log_action("tian_hu", {
                "player": self.dealer_idx,
                "score": hu_result["best_score"],
            })
            return {
                "hu": True, "type": "天胡",
                "player": self.dealer_idx,
                "score": hu_result["best_score"],
                "zhu_jing": hu_result["zhu_jing"],
            }

        self.state = GameState.DEALER_DISCARD
        return {"hu": False}

    # ============================================================
    # 出牌处理
    # ============================================================

    def dealer_discard(self, card_id: int) -> dict:
        """庄家出牌"""
        dealer = self.players[self.dealer_idx]
        card = dealer.discard(card_id)
        self.last_discard = card
        self.last_discard_player = self.dealer_idx
        self.discard_log.append(card)
        self.state = GameState.PLAYER_RESPONSE
        self._log_action("discard", {
            "player": self.dealer_idx, "card": card.tname, "card_id": card_id,
        })
        return self._resolve_player_response(card)

    def player_discard(self, card_id: int) -> dict:
        """当前玩家出牌"""
        player = self.players[self.current_player_idx]
        card = player.discard(card_id)
        self.last_discard = card
        self.last_discard_player = self.current_player_idx
        self.discard_log.append(card)
        self.state = GameState.PLAYER_RESPONSE
        self._log_action("discard", {
            "player": self.current_player_idx,
            "card": card.tname, "card_id": card_id,
        })
        return self._resolve_player_response(card)

    # ============================================================
    # 旁家响应判定
    # ============================================================

    def _resolve_player_response(self, discarded_card: Card) -> dict:
        """
        解析旁家对出牌的响应。
        按优先级: 胡 > 泛 > 招 > 对
        多家可同时对时，按逆时针顺序（下家优先）。
        """
        discard_player = self.last_discard_player
        xiajia = (discard_player + 1) % 3
        shangjia = (discard_player + 2) % 3
        response_order = [xiajia, shangjia]

        all_responses = []
        for pidx in response_order:
            player = self.players[pidx]
            if not player.hu_eligible:
                continue
            actions = player.get_valid_actions_on_discard(discarded_card)
            if actions:
                all_responses.append((pidx, actions))

        if not all_responses:
            return self._next_turn()

        # 检查人类玩家是否有操作
        for pidx, actions in all_responses:
            player = self.players[pidx]
            if not player.is_ai:
                self.current_player_idx = pidx
                self.state = GameState.PLAYER_RESPONSE
                return {"action": "wait_human", "player": pidx, "actions": actions}

        # 处理AI响应（按优先级）
        for pidx, actions in all_responses:
            for action in actions:
                if action["action"] == "hu":
                    return self._handle_hu_declare(
                        pidx, WinType.ZHUO_TONG,
                        action.get("score", 0))

        for pidx, actions in all_responses:
            for action in actions:
                if action["action"] == "fan":
                    return self._handle_fan(pidx, discarded_card, action)

        for pidx, actions in all_responses:
            for action in actions:
                if action["action"] == "zhao":
                    return self._handle_zhao(pidx, discarded_card)

        # 对牌（拦对）是可选操作
        pen_candidates = []
        for pidx, actions in all_responses:
            for action in actions:
                if action["action"] == "pen":
                    pen_candidates.append((pidx, action))

        if pen_candidates:
            for pidx, action in pen_candidates:
                player = self.players[pidx]
                if player.is_ai:
                    cfg = self.get_ai_config(pidx)
                if self.ai_decider.should_pen(self.players[pidx], discarded_card.name, cfg):
                        return self._handle_pen(pidx, discarded_card)

        return self._next_turn()

    # ============================================================
    # 操作处理
    # ============================================================

    def _handle_hu_declare(self, player_idx: int, win_type: WinType,
                           score: int) -> dict:
        """处理胡牌声明"""
        self.winner = self.players[player_idx]
        self.win_type = win_type
        self.state = GameState.GAME_OVER
        # 捉铳：从出牌者弃牌池移除被胡的牌，标记铳牌
        if win_type == WinType.ZHUO_TONG and self.last_discard:
            discarder = self.players[self.last_discard_player]
            discarder.discard_pile = [c for c in discarder.discard_pile if c.id != self.last_discard.id]
            self.last_discard.tag = "铳" 

        self._log_action("hu", {
            "player": player_idx, "type": win_type.value,
            "score": score,
            "discard": self.last_discard.tname if self.last_discard else None,
        })
        return {
            "action": "hu", "player": player_idx,
            "type": win_type.value, "score": score,
            "game_over": True,
        }

    def handle_player_response_pass(self) -> dict:
        """人类玩家点击'过'后，继续处理AI响应"""
        if self.state != GameState.PLAYER_RESPONSE:
            return {"error": "Not in response state"}

        discarded_card = self.last_discard
        if discarded_card is None:
            return self._next_turn()

        discard_player = self.last_discard_player
        xiajia = (discard_player + 1) % 3
        shangjia = (discard_player + 2) % 3
        response_order = [xiajia, shangjia]

        all_responses = []
        for pidx in response_order:
            player = self.players[pidx]
            if not player.is_ai:
                continue
            if not player.hu_eligible:
                continue
            actions = player.get_valid_actions_on_discard(discarded_card)
            if actions:
                all_responses.append((pidx, actions))

        # 人类玩家点击"过"，重置其 hu_eligible
        for pidx in response_order:
            player = self.players[pidx]
            if not player.is_ai:
                player.hu_eligible = True

        if not all_responses:
            return self._next_turn()

        for pidx, actions in all_responses:
            player = self.players[pidx]
            if not player.is_ai:
                continue
            for action in actions:
                if action["action"] == "hu":
                    return self._handle_hu_declare(
                        pidx, WinType.ZHUO_TONG,
                        action.get("score", 0))

        for pidx, actions in all_responses:
            player = self.players[pidx]
            if not player.is_ai:
                continue
            for action in actions:
                if action["action"] == "fan":
                    return self._handle_fan(pidx, discarded_card, action)

        for pidx, actions in all_responses:
            player = self.players[pidx]
            if not player.is_ai:
                continue
            for action in actions:
                if action["action"] == "zhao":
                    return self._handle_zhao(pidx, discarded_card)

        for pidx, actions in all_responses:
            player = self.players[pidx]
            if not player.is_ai:
                continue
            for action in actions:
                if action["action"] == "pen":
                    cfg = self.get_ai_config(pidx)
                if self.ai_decider.should_pen(self.players[pidx], discarded_card.name, cfg):
                        return self._handle_pen(pidx, discarded_card)

        return self._next_turn()

    def _handle_fan(self, player_idx: int, discarded_card: Card,
                    action: dict) -> dict:
        """处理泛牌"""
        player = self.players[player_idx]
        if action.get("fan_type") == "from_discard":
            meld = player.execute_fan_type1(discarded_card)
            # 从出牌者弃牌池移除被泛的牌，标记为泛
            discarder = self.players[self.last_discard_player]
            discarder.discard_pile = [c for c in discarder.discard_pile if c.id != discarded_card.id]
            discarded_card.tag = "泛" 
        else:
            meld = player.execute_fan_type2()

        if meld is None:
            return self._next_turn()

        if not self.draw_pile:
            return self._handle_huang_zhuang()
        if action.get("fan_type") == "from_discard":
            card = self.draw_pile.pop(0)  # 第一张
        else:
            card = self.draw_pile.pop()   # 最后一张
        player.draw_card(card)

        self.current_player_idx = player_idx
        self.state = GameState.SELF_CHECK
        self._log_action("fan", {
            "player": player_idx, "char": meld.char,
            "fan_type": action.get("fan_type"),
        })
        return self._check_self_hu(player_idx)

    def _handle_zhao(self, player_idx: int, discarded_card: Card) -> dict:
        """处理招牌"""
        player = self.players[player_idx]
        meld = player.execute_zhao(discarded_card)

        # 从出牌者弃牌池移除被招的牌，标记为招
        discarder = self.players[self.last_discard_player]
        discarder.discard_pile = [c for c in discarder.discard_pile if c.id != discarded_card.id]
        discarded_card.tag = "招" 

        if not self.draw_pile:
            return self._handle_huang_zhuang()
        card = self.draw_pile.pop(0)
        player.draw_card(card)

        self.current_player_idx = player_idx
        self.state = GameState.SELF_CHECK
        self._log_action("zhao", {
            "player": player_idx, "char": meld.char,
        })
        return self._check_self_hu(player_idx)

    def _handle_pen(self, player_idx: int, discarded_card: Card) -> dict:
        """处理对牌"""
        player = self.players[player_idx]
        meld = player.execute_pen(discarded_card)

        # 从出牌者弃牌池移除被碰的牌，标记为碰
        discarder = self.players[self.last_discard_player]
        discarder.discard_pile = [c for c in discarder.discard_pile if c.id != discarded_card.id]
        discarded_card.tag = "碰" 

        self.current_player_idx = player_idx
        self.state = GameState.PEN_DISCARD
        self._log_action("pen", {
            "player": player_idx, "char": meld.char,
        })

        return {
            "action": "pen", "player": player_idx,
            "char": meld.char,
            "must_discard": True,
        }

    def handle_pen_discard(self, card_id: int) -> dict:
        """对牌后出牌"""
        return self.player_discard(card_id)

    # ============================================================
    # 摸牌和自检
    # ============================================================

    def _next_turn(self) -> dict:
        """转移到下一个玩家摸牌"""
        if not self.draw_pile:
            return self._handle_huang_zhuang()

        next_player = (self.last_discard_player + 1) % 3
        self.current_player_idx = next_player
        self.state = GameState.DRAW_CARD

        card = self.draw_pile.pop(0)
        self.players[next_player].draw_card(card)

        self._log_action("draw", {
            "player": next_player, "card_id": card.id,
            "draw_pile_count": len(self.draw_pile),
        })

        return self._check_self_hu(next_player)

    def _check_self_hu(self, player_idx: int) -> dict:
        """自摸胡牌检查（考虑已有牌组）"""
        player = self.players[player_idx]
        if not player.hu_eligible:
            self.state = GameState.PLAYER_DISCARD
            return {"action": "no_hu", "player": player_idx,
                    "must_discard": True}

        # 计算已有牌组数（明牌碰/招/泛 + 暗牌扎/穿）
        pre_formed = len(player.open_melds) + sum(
            1 for m in player.hidden_melds
            if m.meld_type in (MeldType.ZHA, MeldType.CHUAN)
        )
        # 需要从手牌中组成的句数
        melds_needed = 8 - pre_formed
        # 传手牌和需要的句数给胡牌检测
        hu_result = check_hu_direct(player.hand_cards, melds_needed)
        if hu_result["is_ting"]:
            if player.is_ai:
                return self._handle_hu_declare(
                    player_idx, WinType.ZI_MO, hu_result["best_score"])
            else:
                self.state = GameState.SELF_CHECK
                return {
                    "action": "can_hu", "player": player_idx,
                    "score": hu_result["best_score"],
                    "zhu_jing": hu_result["zhu_jing"],
                    "wait_hu_decision": True,
                }

        # 自摸不胡，检查是否有扎牌/穿牌机会
        actions = player.get_valid_actions_on_draw()
        zha_chuan = [a for a in actions if a["action"] in ("zha", "chuan")]
        if zha_chuan:
            self.state = GameState.SELF_CHECK
            return {"action": "can_zha_chuan", "player": player_idx,
                    "actions": zha_chuan}

        self.state = GameState.PLAYER_DISCARD
        return {"action": "no_hu", "player": player_idx,
                "must_discard": True}

    def handle_zha_or_chuan(self, player_idx: int, action: str,
                            char: str) -> dict:
        """处理扎牌/穿牌操作"""
        player = self.players[player_idx]
        if action == "zha":
            meld = player.execute_zha(char)
        elif action == "chuan":
            meld = player.execute_chuan(char)
        else:
            return {"error": f"Unknown action: {action}"}

        if meld is None:
            return {"error": f"Cannot execute {action} for {char}"}

        if not self.draw_pile:
            return self._handle_huang_zhuang()
        card = self.draw_pile.pop()
        player.draw_card(card)

        self._log_action(action, {"player": player_idx, "char": char})

        return self._check_self_hu(player_idx)

    def handle_hu_pass(self, player_idx: int) -> dict:
        """玩家放弃胡牌"""
        player = self.players[player_idx]
        player.hu_eligible = False
        self._log_action("hu_pass", {"player": player_idx})
        return {"action": "no_hu", "player": player_idx,
                "must_discard": True}

    def handle_swap_zha(self, player_idx: int, old_char: str,
                        new_char: str) -> dict:
        """处理换扎"""
        player = self.players[player_idx]
        success = player.execute_swap_zha(old_char, new_char)
        if success:
            if self.draw_pile:
                card = self.draw_pile.pop()
                player.draw_card(card)
            self._log_action("swap_zha", {
                "player": player_idx,
                "old_char": old_char, "new_char": new_char,
            })
            return {"action": "swap_zha", "success": True}
        return {"action": "swap_zha", "success": False, "error": "换扎失败"}

    # ============================================================
    # 黄庄处理
    # ============================================================

    def _handle_huang_zhuang(self) -> dict:
        """黄庄"""
        self.win_type = WinType.HUANG_ZHUANG
        self.state = GameState.GAME_OVER
        self._log_action("huang_zhuang", {})
        return {
            "action": "huang_zhuang",
            "game_over": True, "type": "黄庄",
        }

    # ============================================================
    # 结算
    # ============================================================

    def settle(self) -> dict:
        """本局结算（连庄规则：庄家胡牌连庄，旁家胡牌下庄，黄庄不变）"""
        self.state = GameState.SETTLE

        # 确定下一局庄家
        if self.winner:
            if self.winner.id == self.dealer_idx:
                # 庄家胡牌 → 连庄
                next_dealer = self.dealer_idx
            else:
                # 旁家胡牌 → 下庄（逆时针轮换）
                next_dealer = (self.dealer_idx + 1) % 3
        else:
            # 黄庄 → 庄家不变
            next_dealer = self.dealer_idx

        self.dealer_idx = next_dealer

        result = {
            "round": self.round_number,
            "win_type": self.win_type.value if self.win_type else "黄庄",
            "winner": self.winner.id if self.winner else None,
            "scores": {},
            "next_dealer": next_dealer,
        }

        if self.winner:
            score = self._calculate_game_score(self.winner)
            result["scores"][self.winner.id] = score

        self._log_action("settle", result)
        return result

    def _calculate_game_score(self, winner: Player) -> int:
        """计算游戏得分"""
        hu_result = check_hu_direct(winner.get_hand_for_analysis())
        hu_score = hu_result.get("best_score", 17)

        if hu_score <= 21:
            points = 3
        else:
            points = 3 + (hu_score - 21 - 1) // 5 + 1
        return points

    # ============================================================
    # AI操作
    # ============================================================

    def ai_turn(self) -> dict:
        """AI执行当前回合操作"""
        player = self.players[self.current_player_idx]
        if not player.is_ai:
            return {"error": "Current player is not AI"}

        if self.state == GameState.SELF_CHECK:
            return self._ai_self_check(player)
        elif self.state == GameState.PEN_DISCARD:
            return self._ai_discard(player)

        return {"error": "AI cannot act in current state"}

    def _ai_self_check(self, player: Player) -> dict:
        """AI自检阶段（基于等级配置）"""
        cfg = self.get_ai_config(player.id)
        actions = player.get_valid_actions_on_draw()

        for action in actions:
            if action["action"] == "hu":
                return self._handle_hu_declare(
                    self.current_player_idx, WinType.ZI_MO,
                    action["score"])

        for action in actions:
            if action["action"] in ("chuan", "zha"):
                prob = cfg["chuan_prob"] if action["action"] == "chuan" else cfg["zha_prob"]
                if self.ai_decider.should_chuan(cfg) if action["action"] == "chuan" else random.random() < prob:
                    return self.handle_zha_or_chuan(
                        self.current_player_idx, action["action"], action["char"])

        for action in actions:
            if action["action"] == "swap_zha":
                if self.ai_decider.should_swap_zha(cfg):
                    return self.handle_swap_zha(
                        self.current_player_idx,
                        action["old_char"], action["new_char"])

        return self._ai_discard(player)

    def _ai_discard(self, player: Player) -> dict:
        """AI出牌决策"""
        if not player.hand_cards:
            return {"error": "No cards to discard"}

        card = self._ai_choose_discard(player)
        return self.player_discard(card.id)

    def _ai_choose_discard(self, player: Player) -> Card:
        """AI出牌决策（基于增强AI决策器）"""
        cfg = self.get_ai_config(player.id)
        return self.ai_decider.choose_discard(player, self, cfg)
    def _get_reverse_order(self) -> list[int]:
        """获取反向顺序（上家→下家→庄家），上家/下家相对庄家而言"""
        shangjia = (self.dealer_idx + 2) % 3  # 庄家顺时针=上家
        xiajia = (self.dealer_idx + 1) % 3    # 庄家逆时针=下家
        return [shangjia, xiajia, self.dealer_idx]

    def get_next_player(self) -> int:
        """获取下一个玩家（逆时针方向）"""
        return (self.current_player_idx + 1) % 3

    def is_game_over(self) -> bool:
        return self.state == GameState.GAME_OVER

    def get_game_state(self) -> dict:
        """获取当前游戏状态（用于前端显示）"""
        return {
            "state": self.state.value,
            "round": self.round_number,
            "dealer": self.dealer_idx,
            "current_player": self.current_player_idx,
            "draw_pile_count": len(self.draw_pile),
            "last_discard": self.last_discard.to_dict() if self.last_discard else None,
            "players": [p.to_dict() for p in self.players],
            "game_over": self.is_game_over(),
            "winner": self.winner.id if self.winner else None,
            "win_type": self.win_type.value if self.win_type else None,
        }

    def _log_action(self, action: str, data: dict) -> dict:
        """记录操作日志"""
        entry = {"action": action, "data": data}
        self.game_log.append(entry)
        # 对手行为追踪（增强AI决策器）
        if action == "discard":
            self.ai_decider.tracker.record_discard(data["player"], data["card"])
        elif action == "pen":
            self.ai_decider.tracker.record_pen(data["player"], data["char"])
        elif action == "zhao":
            self.ai_decider.tracker.record_zhao(data["player"], data["char"])
        elif action == "zha":
            self.ai_decider.tracker.record_zha(data["player"], data["char"])
        elif action == "draw":
            # 更新剩余牌计数
            chars = [c.name for c in self.draw_pile]
            for p in self.players:
                chars.extend(c.name for c in p.hand_cards)
            self.ai_decider.tracker.update_remaining(chars)
        return entry

    def get_game_log(self) -> list[dict]:
        """获取完整对局日志"""
        return self.game_log[:]

    def __repr__(self):
        return (f"GameEngine(state={self.state.value}, round={self.round_number}, "
                f"dealer={self.dealer_idx}, "
                f"draw_pile={len(self.draw_pile)})")
