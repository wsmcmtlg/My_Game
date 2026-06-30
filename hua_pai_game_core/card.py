"""
花牌游戏 - 牌面定义模块
Card类围绕112张物理牌构建，每个Card对象对应一张实际牌面。
与LHP现有MyCard.py的Card对象通过tname/name双向映射。
"""

from .melds import (
    is_red, is_black, is_jing, is_red_jing, is_black_jing,
    is_hua, is_pi, is_wild, normalize, can_wild_represent,
    HUA_CHARS, PI_CHARS, JING_CHARS, RED_JING, BLACK_JING,
    WILD_TARGETS, tname_to_name,
)


class Card:
    """
    单张物理牌。
    每张牌对应一个唯一的物理牌面（图片），通过tname区分花皮精。
    """

    __slots__ = ('id', 'tname', 'name', 'img', 'bimg', 'rect',
                 'pos_in_hand', 'prior', 'parent', 'tag')

    def __init__(self, id_, tname, img=None, bimg=None):
        """
        id_: 唯一标识（0-111）
        tname: 区分花皮精的牌名（如'壹'、'三'）
        img: 正常牌面图片（Pygame Surface）
        bimg: 高亮牌面图片（Pygame Surface）
        """
        self.id = id_
        self.tname = tname
        self.name = tname_to_name(tname)  # 不区分花皮精
        self.img = img
        self.bimg = bimg
        self.tag = ""  # 操作标记：碰/招/泛/铳
        self.rect = None
        self.pos_in_hand = -1
        self.prior = 0
        self.parent = '牌池'

    # ---- 属性快捷方法 ----

    @property
    def char(self):
        """字面（同name，不区分花皮精）"""
        return self.name

    @property
    def is_red(self):
        return is_red(self.name)

    @property
    def is_black(self):
        return is_black(self.name)

    @property
    def is_jing(self):
        return is_jing(self.name)

    @property
    def is_red_jing(self):
        return is_red_jing(self.name)

    @property
    def is_black_jing(self):
        return is_black_jing(self.name)

    @property
    def is_hua(self):
        """是否为花精（描金）"""
        return self.tname in HUA_CHARS

    @property
    def is_pi(self):
        """是否为皮精（非描金）"""
        return self.name in PI_CHARS and self.tname not in HUA_CHARS

    @property
    def is_wild(self):
        return self.name == '赖'

    def can_represent(self, target_char):
        """赖子能否通配目标字面"""
        return can_wild_represent(self.name, target_char)

    # ---- 显示 ----

    def show(self, scr, x, y):
        """在Pygame屏幕上显示牌面"""
        if scr and self.img:
            scr.blit(self.img, (x, y))

    def show_highlight(self, scr, x, y):
        """显示高亮牌面"""
        if scr and self.bimg:
            scr.blit(self.bimg, (x, y))

    # ---- 输出 ----

    def __repr__(self):
        hua_str = "花" if self.is_hua else ""
        jing_str = f"[{hua_str}精]" if self.is_jing else ""
        wild_str = "[赖]" if self.is_wild else ""
        return f"Card({self.id}:{self.tname}{jing_str}{wild_str})"

    def __eq__(self, other):
        if isinstance(other, Card):
            return self.id == other.id
        return NotImplemented

    def __hash__(self):
        return self.id

    def to_dict(self):
        return {"id": self.id, "tname": self.tname, "name": self.name}


# ============================================================
# 牌组管理
# ============================================================

def create_deck(img_list=None, bimg_list=None):
    """
    生成112张物理牌。

    参数:
        img_list: 112张正常牌面图片列表（Pygame Surface）
        bimg_list: 112张高亮牌面图片列表

    返回:
        list[Card]: 112张Card对象
    """
    # 112张牌的tname序列（与LHP GameModule.card_value一致）
    card_tnames = [
        '上','上','上','上','上',
        '大','大','大','大','大',
        '人','人','人','人','人',
        '可','可','可','可','可',
        '知','知','知','知','知',
        '礼','礼','礼','礼','礼',
        '孔','孔','孔','孔','孔',
        '乙','乙','乙','壹','壹',
        '已','已','已','已','已',
        '化','化','化','化','化',
        '三','三','三','叁','叁',
        '千','千','千','千','千',
        '二','二','二','二','二',
        '四','四','四','四','四',
        '五','五','五','伍','伍',
        '六','六','六','六','六',
        '七','七','七','柒','柒',
        '八','八','八','八','八',
        '九','九','九','玖','玖',
        '十','十','十','十','十',
        '子','子','子','子','子',
        '土','土','土','土','土',
        '赖','赖',
    ]

    assert len(card_tnames) == 112, f"牌数应为112，实际{len(card_tnames)}"

    deck = []
    for i in range(112):
        img = img_list[i] if img_list and i < len(img_list) else None
        bimg = bimg_list[i] if bimg_list and i < len(bimg_list) else None
        card = Card(i, card_tnames[i], img, bimg)
        deck.append(card)

    return deck


def sort_cards(cards):
    """按字面顺序排序"""
    order = {c: i for i, c in enumerate([
        '上', '大', '人', '可', '知', '礼',
        '三', '五', '七',
        '化', '千', '孔', '乙', '已',
        '二', '四', '六', '八', '九',
        '十', '子', '土', '赖',
    ])}
    return sorted(cards, key=lambda c: order.get(c.name, 99))


def cards_to_chars(cards):
    """获取牌的字面列表"""
    return [c.name for c in cards]


def cards_to_tnames(cards):
    """获取牌的tname列表"""
    return [c.tname for c in cards]
