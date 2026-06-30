"""
花牌游戏 - 牌型定义模块
定义所有牌型枚举、顺子表、字面属性常量。
围绕112张物理牌构建，所有常量与实际牌面一一对应。
"""

from enum import Enum

# ============================================================
# 枚举定义
# ============================================================

class MeldType(Enum):
    """牌型"""
    SEQUENCE = "sequence"   # 顺子（3张）
    TRIPLET = "triplet"     # 坎牌/刻子（3张相同）
    PEN = "pen"             # 碰牌（明牌，3张）
    ZHAO = "zhao"           # 招牌（明牌，4张）
    ZHA = "zha"             # 扎牌（暗牌，4张）
    CHUAN = "chuan"         # 穿牌（暗牌，5张）
    FAN = "fan"             # 泛牌（明牌，5张）

class FanType(Enum):
    """泛牌触发情形"""
    FROM_DISCARD = "from_discard"  # 情形一：扎牌+旁家出牌
    FROM_HAND = "from_hand"        # 情形二：招牌+手中牌


class WinType(Enum):
    """胡牌方式"""
    TIAN_HU = "tian_hu"
    DI_HU = "di_hu"
    ZI_MO = "zi_mo"
    ZHUO_TONG = "zhuo_tong"
    HUANG_ZHUANG = "huang"

# ============================================================
# 112张物理牌的字面体系
# ============================================================

# 所有字面（22种）
ALL_CHARS = [
    '上', '大', '人', '可', '知', '礼',   # 红牌 6种×5张=30张
    '三', '五', '七',                       # 红精 3种×5张=15张
    '化', '千', '孔', '已',                 # 黑牌 4种×5张=20张
    '二', '四', '六', '八', '十', '子', '土', # 黑牌 7种×5张=35张
    '乙', '九',                              # 黑精 2种×5张=10张
    '赖',                                    # 赖子 2张
]

# 花精字面（描金版本）
HUA_CHARS = {'壹': '乙', '叁': '三', '伍': '五', '柒': '七', '玖': '九'}

# 皮精字面
PI_CHARS = {'乙', '三', '五', '七', '九'}

# 精牌集合
JING_CHARS = {'乙', '三', '五', '七', '九'}
RED_JING = {'三', '五', '七'}
BLACK_JING = {'乙', '九'}

# 红牌（非精）
RED_NON_JING = {'上', '大', '人', '可', '知', '礼'}
# 黑牌（非精）
BLACK_NON_JING = {'化', '千', '孔', '已', '二', '四', '六', '八', '十', '子', '土'}

# 赖子可通配的字面
WILD_TARGETS = {'三', '五', '七'}

# ============================================================
# 14种顺子定义
# ============================================================

FIXED_SEQUENCES = [
    ('上', '大', '人'),
    ('可', '知', '礼'),
    ('化', '千', '三'),
    ('孔', '乙', '已'),
    ('七', '十', '土'),
    ('八', '九', '子'),
]

NUM_SEQ = ['乙', '二', '三', '四', '五', '六', '七', '八', '九', '十']

NUM_SEQUENCES = [tuple(NUM_SEQ[i:i + 3]) for i in range(len(NUM_SEQ) - 2)]

ALL_SEQUENCES = FIXED_SEQUENCES + NUM_SEQUENCES
SEQUENCE_SET = {frozenset(s) for s in ALL_SEQUENCES}

# ============================================================
# 字面属性判断函数
# ============================================================

def is_red(char):
    return char in RED_NON_JING or char in RED_JING or char == '赖'

def is_black(char):
    return char in BLACK_NON_JING or char in BLACK_JING

def is_jing(char):
    return char in JING_CHARS

def is_red_jing(char):
    return char in RED_JING

def is_black_jing(char):
    return char in BLACK_JING

def is_hua(char):
    return char in HUA_CHARS

def is_pi(char):
    return char in PI_CHARS

def is_wild(char):
    return char == '赖'

def normalize(char):
    """花精名统一为皮精名"""
    return HUA_CHARS.get(char, char)

def can_wild_represent(wild_char, target_char):
    if wild_char != '赖':
        return False
    return target_char in WILD_TARGETS

# ============================================================
# 牌型组合类
# ============================================================

class Meld:
    """牌型组合——围绕物理牌构建"""

    def __init__(self, meld_type, char, cards, is_open=False, fan_type=None):
        self.meld_type = meld_type
        self.char = char
        self.cards = cards
        self.is_open = is_open
        self.fan_type = fan_type

    @property
    def count(self):
        return len(self.cards)

    def __repr__(self):
        return f"Meld({self.meld_type.value}, {self.char}, {self.count}张)"

# ============================================================
# tname→name映射（兼容LHP现有牌面体系）
# ============================================================

TNAME_TO_NAME = {}
for hua, pi in HUA_CHARS.items():
    TNAME_TO_NAME[hua] = pi
for c in ALL_CHARS:
    if c not in HUA_CHARS and c != '赖':
        TNAME_TO_NAME[c] = c
TNAME_TO_NAME['赖'] = '赖'

def tname_to_name(tname):
    return TNAME_TO_NAME.get(tname, tname)
