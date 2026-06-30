# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 核心引擎
围绕112张物理牌构建，所有数据结构、事件驱动围绕这112个物理牌来构造。
"""

from .melds import (
    MeldType, FanType, WinType, Meld,
    ALL_SEQUENCES, FIXED_SEQUENCES, NUM_SEQUENCES, SEQUENCE_SET,
    is_red, is_black, is_jing, is_red_jing, is_black_jing,
    is_hua, is_pi, is_wild, normalize, can_wild_represent,
    HUA_CHARS, PI_CHARS, JING_CHARS, RED_JING, BLACK_JING, WILD_TARGETS,
    tname_to_name,
)

from .card import Card, create_deck, sort_cards, cards_to_chars, cards_to_tnames

from .scoring import (
    calc_sequence, calc_pen, calc_triplet, calc_zhao, calc_zha,
    calc_chuan, calc_fan, calc_meld, calc_total,
    find_best_zhu_jing, hu_score_to_points,
)

from .analyzer import (
    check_ting, check_hu_direct, check_hu_with_card,
    can_pen, can_zhao, can_fan_from_discard, can_fan_from_hand,
    get_zha_opportunities, get_chuan_opportunities, get_swap_zha_opportunities,
)

from .ai_enhanced import EnhancedAIDecider

from .player import Player

from .engine import GameEngine, GameState, AILevel

__all__ = [
    # melds
    "MeldType", "FanType", "WinType", "Meld",
    "ALL_SEQUENCES", "FIXED_SEQUENCES", "NUM_SEQUENCES", "SEQUENCE_SET",
    "is_red", "is_black", "is_jing", "is_red_jing", "is_black_jing",
    "is_hua", "is_pi", "is_wild", "normalize", "can_wild_represent",
    "HUA_CHARS", "PI_CHARS", "JING_CHARS", "RED_JING", "BLACK_JING", "WILD_TARGETS",
    "tname_to_name",
    # card
    "Card", "create_deck", "sort_cards", "cards_to_chars", "cards_to_tnames",
    # scoring
    "calc_sequence", "calc_pen", "calc_triplet", "calc_zhao", "calc_zha",
    "calc_chuan", "calc_fan", "calc_meld", "calc_total",
    "find_best_zhu_jing", "hu_score_to_points",
    # analyzer
    "check_ting", "check_hu_direct", "check_hu_with_card",
    "can_pen", "can_zhao", "can_fan_from_discard", "can_fan_from_hand",
    "get_zha_opportunities", "get_chuan_opportunities", "get_swap_zha_opportunities",
    # player
    "Player",
    # ai_enhanced
    "EnhancedAIDecider",
    # engine
    "GameEngine", "GameState", "AILevel",
]
