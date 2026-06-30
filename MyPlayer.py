# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 玩家类
"""
import pygame
import sys
from GameAi import GameAi, normalize_name, is_jing, card_key, NUM_SEQ

card_value = ['上', '大', '人', '可', '知', '礼', '孔', '乙', '壹', '已',
              '化', '三', '叁', '千', '七', '柒', '十', '土', '八', '九',
              '玖', '子', '二', '四', '五', '伍', '六', '赖']
card_key = ['上', '大', '人', '可', '知', '礼', '孔', '乙', '已',
            '化', '三', '千', '七', '十', '土', '八', '九', '子',
            '二', '四', '五', '六', '赖']
sentence = (['上', '大', '人'], ['可', '知', '礼'], ['孔', '乙', '已'],
            ['化', '三', '千'], ['七', '十', '土'], ['八', '九', '子'],
            ['乙', '二', '三', '四', '五', '六', '七', '八', '九', '十', '赖'])
player_pos = {'Zplayer': (140, 470, 1000, 500), 'Xplayer': (1160, 20, 100, 750),
              'Splayer': (20, 20, 100, 750), 'Dearcard': (140, 20, 1000, 100),
              'Unlesscard': (260, 140, 760, 100), 'Zplayer_1': (260, 340, 760, 100),
              'Xplayer_1': (1040, 140, 100, 300), 'Splayer_1': (140, 140, 100, 300)}


class Player:
    """玩家类"""

    def __init__(self):
        self.name = ''
        self.card = []          # 手牌（含自由牌和固定牌）
        self.free_card = []     # 自由牌（可操作）
        self.fixed_card = []    # 固定牌（碰/扎/招）
        self.point = []         # 胡数记录
        self.the_first_zha = []
        self.dui_card = []      # 碰牌记录
        self.zha_card = []      # 扎牌记录
        self.zhao_card = []     # 招牌记录
        self.hu_card = []       # 胡牌记录
        self.discard = None
        self.Is_Curren = False
        self.Is_Win = False
        self.zha_num = 0
        self.can_dui = False
        self.can_zhao = False
        self.can_hu = False
        self.will_zha = False
        self.will_zhao = False
        self.will_dui = False
        self.will_hu = False
        self.will_guo = False
        self.rect = None
        self.hand_card_pos = None
        self.oper_rect = None
        self.next_player = None
        self.re_next_player = None
        self.card_num = None
        self.tcard_num = None
        self.operate_list = []
        self.card_eff = {}
        self.least_useful_card = []
        self.gap_num = 0
        self.gap = []
        self.ai = GameAi()  # AI分析器

    # ----------------------------------------------------------------
    # 手牌显示
    # ----------------------------------------------------------------

    def active_card(self):
        """激活手牌至可双击出牌"""
        for x in self.card:
            x.set_state()

    def card_show(self, player_name, scr):
        """手牌显示（牌面32x44，适配缩放后的图片）"""
        CARD_W, CARD_H = 32, 44
        GAP_H, GAP_V = 34, 46  # 水平间距34px，垂直间距46px
        player = list(player_pos.keys())
        if player_name == player[0]:  # 庄家
            for i, x in enumerate(self.card):
                px = player_pos[player_name][0] + 10 + GAP_H * (i % 26)
                py = player_pos[player_name][1] + 10 + GAP_V * (i // 26)
                x.show(scr, 0, px, py)
                x.pos_in_hand = i
                x.rect = pygame.Rect(px, py, CARD_W, CARD_H)
        elif player_name == player[3]:  # 余牌池
            for i, x in enumerate(self.card):
                px = player_pos[player_name][0] + 10 + GAP_H * (i % 26)
                py = player_pos[player_name][1] + 5 + GAP_V * (i // 26)
                x.show(scr, 0, px, py)
                x.rect = pygame.Rect(px, py, CARD_W, CARD_H)
        elif player_name in (player[1], player[2]):  # 上家或下家
            for i, x in enumerate(self.card):
                px = player_pos[player_name][0] + 10 + GAP_V * (i // 15)
                py = player_pos[player_name][1] + 5 + GAP_H * (i % 15)
                x.show(scr, 0, px, py)
                x.pos_in_hand = i
                x.rect = pygame.Rect(px, py, CARD_W, CARD_H)
        elif player_name == player[4]:  # 弃牌池
            for i, x in enumerate(self.card):
                px = player_pos[player_name][0] + 10 + GAP_H * (i % 20)
                py = player_pos[player_name][1] + 5 + GAP_V * (i // 20)
                x.show(scr, 0, px, py)
                x.pos_in_hand = i
                x.rect = pygame.Rect(px, py, CARD_W, CARD_H)
        elif player_name in (player[5], player[6], player[7]):  # 明牌池
            for i, x in enumerate(self.card):
                px = player_pos[player_name][0] + 10 + GAP_H * (i % 6)
                py = player_pos[player_name][1] + 5 + GAP_V * (i // 6)
                x.show(scr, 0, px, py)
                x.pos_in_hand = i
                x.rect = pygame.Rect(px, py, CARD_W, CARD_H)
        else:
            print(f'card_show: 未知玩家名 {player_name}')

    def outer(self, name_type):
        """中间检查函数"""
        if name_type == 'name':
            return [x.name for x in self.free_card]
        elif name_type == 'tname':
            return [x.tname for x in self.free_card]
        return []

    # ----------------------------------------------------------------
    # 牌型统计
    # ----------------------------------------------------------------

    def count_card(self):
        """对手中牌进行统计，分析出扎牌"""
        m = 0

        def mcs():
            """对三五七进行分析，确定是否有精扎情况"""
            za = 0
            a = max([ff2['三'], ff2['五'], ff2['七']])
            if 3 >= a >= 2 and ff2['赖'] >= 1:
                za += (ff2['赖'] + a - 3)
            return za

        ff1 = {}.fromkeys(card_value, 0)
        ff2 = {}.fromkeys(card_key, 0)
        for key in ff1:
            ff1[key] = self.outer('tname').count(key)
        for key in ff2:
            ff2[key] = self.outer('name').count(key)

        self.zha_num = 0
        self.zha_card = []

        for count in ff2:
            if ff2[count] >= 4:
                self.zha_num += ff2[count] - 3
                for i in self.card:
                    if i.name == count:
                        self.zha_card.append(i)

        m = mcs()
        self.zha_num += m
        self.card_structure = ff2
        self.tcard_structure = ff1

        print(f'{self.name} 玩家手中牌结构为：\n{self.card_structure}')
        print(f'精的最大扎数是：{m}!')
        f = [y.tname for y in self.zha_card]
        print(f'zha Is:{f}')
        print(f'zha su is: {self.zha_num}')
        print('-' * 40)
        return self.zha_num

    # ----------------------------------------------------------------
    # 摸牌
    # ----------------------------------------------------------------

    def dear_card(self, card_deck, from_top=True):
        """
        摸牌

        参数:
            card_deck: 余牌列表（引用）
            from_top: True=从牌顶摸(顺序), False=从牌底摸(倒序/扎牌)

        返回:
            card: 摸到的牌对象，无牌可摸返回None
        """
        if not card_deck:
            print(f"{self.name} 摸牌：余牌已空！")
            return None

        if from_top:
            card = card_deck.pop(0)
        else:
            card = card_deck.pop()

        self.card.append(card)
        self.free_card = self.card
        self.card.sort(key=lambda obj: obj.tindex)
        # 重新定位
        self.card_pos()
        print(f"{self.name} 摸到: {card.tname}")
        return card

    # ----------------------------------------------------------------
    # 出牌
    # ----------------------------------------------------------------

    def dis_card(self, pos):
        """
        出牌

        参数:
            pos: 牌在手中的位置编号

        返回:
            打出的牌对象
        """
        if not self.Is_Curren:
            return None

        target = None
        for x in self.card:
            if x.pos_in_hand == pos:
                target = x
                break

        if target:
            self.card.remove(target)
            self.free_card = self.card
            self.card_pos()
            print(f"{self.name} 出牌: {target.tname}")
            return target
        return None

    def auto_dis_card(self):
        """
        自动出牌（AI推荐）

        返回:
            打出的牌对象
        """
        # 构建手牌计数
        cc = {}
        for x in self.card:
            name = normalize_name(x.name)
            cc[name] = cc.get(name, 0) + 1

        # 获取余牌列表（用于听牌分析）
        remaining = []
        if hasattr(self, 'game_ref') and self.game_ref:
            remaining = [normalize_name(c.name) for c in self.game_ref.player[3].card]

        # 获取固定牌组
        fixed_melds = []
        for meld_list in [self.dui_card, self.zha_card, self.zhao_card]:
            if meld_list:
                name = normalize_name(meld_list[0].name)
                fixed_melds.append((name, len(meld_list)))

        recs = self.ai.recommend_discard(cc, remaining, fixed_melds)

        if recs:
            worst_card_name = recs[-1][0]  # 推荐度最低的牌
            # 找到对应牌对象
            for x in self.card:
                if normalize_name(x.name) == worst_card_name:
                    self.card.remove(x)
                    self.free_card = self.card
                    self.card_pos()
                    print(f"{self.name} AI出牌: {x.tname} (理由: {recs[-1][2]})")
                    return x

        # 兜底：出最后一张
        if self.card:
            x = self.card[-1]
            self.card.remove(x)
            self.free_card = self.card
            self.card_pos()
            print(f"{self.name} 兜底出牌: {x.tname}")
            return x
        return None

    # ----------------------------------------------------------------
    # 扎牌操作
    # ----------------------------------------------------------------

    def choice_zha(self):
        """
        选择扎牌：从可扎的牌中选择一张

        返回:
            选中的牌对象
        """
        if not self.zha_card:
            return None

        # 统计各牌名的数量
        name_count = {}
        for c in self.zha_card:
            name_count[c.name] = name_count.get(c.name, 0) + 1

        # 选择数量最多的牌名对应的第一张牌
        best_name = max(name_count, key=name_count.get)
        for c in self.zha_card:
            if c.name == best_name:
                return c

        return self.zha_card[0]

    def p_zha_card(self, card_deck):
        """
        扎牌操作

        参数:
            card_deck: 余牌列表

        返回:
            打出的牌对象
        """
        if self.zha_num >= 1 and self.will_zha:
            xc = self.choice_zha()
            if xc is None:
                return None

            # 从牌底摸牌
            yc = self.dear_card(card_deck, from_top=False)
            if yc is None:
                return None

            # 移除扎牌
            m = 0
            to_remove = []
            for x in self.card:
                if x.name == xc.name and m < 4:
                    to_remove.append(x)
                    m += 1
            for x in to_remove:
                self.card.remove(x)
                self.zha_card.append(x)

            self.zha_num -= 1
            self.free_card = self.card
            self.count_card()

            # 递归处理多轮扎牌
            if self.zha_num >= 1 and self.will_zha:
                return self.p_zha_card(card_deck)

        # 扎牌完毕，出牌
        return self.auto_dis_card()

    # ----------------------------------------------------------------
    # 招牌操作
    # ----------------------------------------------------------------

    def p_zhao_card(self, xc, card_deck):
        """
        招牌操作

        参数:
            xc: 旁家出的牌对象
            card_deck: 余牌列表

        返回:
            True=胡牌, False=未胡
        """
        if self.will_zhao:
            # 从牌顶摸牌
            yc = self.dear_card(card_deck, from_top=True)
            if yc is None:
                return False

            # 加入旁家出的牌
            self.card.append(xc)

            # 移除4张进行招牌
            m = 0
            to_remove = []
            for x in self.card:
                if x.name == xc.name and m < 4:
                    to_remove.append(x)
                    m += 1
            for x in to_remove:
                self.card.remove(x)
                self.zhao_card.append(x)

            self.free_card = self.card

            # 判断胡牌
            self.Is_Win = self.pan_hu()
            if self.Is_Win:
                return True

            # 重新统计
            self.count_card()

            # 扎牌处理
            if self.zha_num >= 1:
                if self.will_zha:
                    self.p_zha_card(card_deck)
                else:
                    self.auto_dis_card()

        return False

    # ----------------------------------------------------------------
    # 碰牌操作
    # ----------------------------------------------------------------

    def p_dui_card(self, xc):
        """
        碰牌操作

        参数:
            xc: 旁家出的牌对象
        """
        if self.will_dui:
            self.dui_card.append(xc)
            m = 0
            to_remove = []
            for x in self.card:
                if x.name == xc.name and m < 2:
                    to_remove.append(x)
                    m += 1
            for x in to_remove:
                self.card.remove(x)
                self.dui_card.append(x)

            self.free_card = self.card
            self.count_card()

    # ----------------------------------------------------------------
    # 胡牌判断
    # ----------------------------------------------------------------

    def pan_hu(self):
        """
        判断是否胡牌

        使用AI分析器进行断句，缺口数为0即胡牌
        """
        cc = {}
        for x in self.card:
            name = normalize_name(x.name)
            cc[name] = cc.get(name, 0) + 1

        fixed_melds = []
        for meld_list in [self.dui_card, self.zha_card, self.zhao_card]:
            if meld_list:
                name = normalize_name(meld_list[0].name)
                fixed_melds.append((name, len(meld_list)))

        full_sets, defect_sets, defect_num, hu_points = self.ai.chunking(cc, fixed_melds)

        self.gap_num = defect_num
        self.Is_Win = (defect_num == 0)

        if self.Is_Win:
            print(f"{self.name} 胡牌！胡数: {hu_points}")
            print(f"  牌型: {full_sets}")

        return self.Is_Win

    def get_hu_points(self):
        """获取当前胡数"""
        cc = {}
        for x in self.card:
            name = normalize_name(x.name)
            cc[name] = cc.get(name, 0) + 1

        fixed_melds = []
        for meld_list in [self.dui_card, self.zha_card, self.zhao_card]:
            if meld_list:
                name = normalize_name(meld_list[0].name)
                fixed_melds.append((name, len(meld_list)))

        _, _, _, hu_points = self.ai.chunking(cc, fixed_melds)
        return hu_points

    # ----------------------------------------------------------------
    # 听牌分析
    # ----------------------------------------------------------------

    def analyze_ting_state(self, remaining_cards):
        """分析听牌状态"""
        cc = {}
        for x in self.card:
            name = normalize_name(x.name)
            cc[name] = cc.get(name, 0) + 1

        fixed_melds = []
        for meld_list in [self.dui_card, self.zha_card, self.zhao_card]:
            if meld_list:
                name = normalize_name(meld_list[0].name)
                fixed_melds.append((name, len(meld_list)))

        return self.ai.analyze_ting(cc, remaining_cards, fixed_melds)

    # ----------------------------------------------------------------
    # 操作按钮
    # ----------------------------------------------------------------

    def player_operate(self, x):
        """对于旁家打出的牌的操作判断"""
        z = sum(1 for c in self.card if c.name == x.name)
        self.can_dui = (z >= 2)
        self.can_zhao = (z >= 3)

    def player_first_operate(self):
        """确定玩家过对扎招胡按钮参数"""
        if any([self.can_dui, self.can_zhao, self.zha_num, self.can_hu]):
            self.will_guo = True
        self.operate_list = [
            bool(self.dui_card),
            bool(self.zhao_card),
            bool(self.zha_num),
            bool(self.hu_card),
            self.will_guo
        ]
        return self.operate_list

    def game_operate_btn(self, oper_list, scr):
        """显示操作按钮"""
        operate_btn_img = []
        operate_btn_position = []

        self.timg = [pygame.image.load("./mylhpico_20/operate/A0" + str(i + 1) + ".png") for i in range(5)]
        self.fimg = [pygame.image.load("./mylhpico_20/operate/C0" + str(i + 1) + ".png") for i in range(5)]

        for i, x in enumerate(oper_list):
            if x:
                operate_btn_img.append(self.timg[i])

        for i, image in enumerate(operate_btn_img):
            rect = image.get_rect()
            rect.topleft = (800 + i * 55, 715)
            operate_btn_position.append(rect)
            scr.blit(image, operate_btn_position[i])

        pygame.display.flip()

    # ----------------------------------------------------------------
    # 辅助方法
    # ----------------------------------------------------------------

    def card_pos(self):
        """对手中牌进行定位"""
        for i, x in enumerate(self.card):
            x.pos_in_hand = i + 1

    def card_pos_out(self):
        """输出牌位信息"""
        self.hand_card_pos = [(x.pos_in_hand, x.sindex, x.name, x.rect) for x in self.card]
        return self.hand_card_pos

    def link_prior(self):
        """计算优先级"""
        pp = self.card
        ff = self.card_structure
        for k, x in enumerate(pp):
            for i, y in enumerate(sentence):
                for j, z in enumerate(y):
                    if ff.get(x.name, 0) > 0:
                        if x.name in y:
                            pp[k].prior = int((i + 1 + j / 10 + k / 100) * 100) / 100
                    else:
                        pp[k].prior = i
        p = [f'{x.name}:{x.prior}' for x in pp]
        print(p)

    def mouse_and_card(self, scr):
        """鼠标与牌的交互"""
        if self.Is_Curren:
            for x in self.free_card:
                x.check_mouse_events(scr)

    def click_on_card(self):
        """点击牌面事件"""
        for x in self.card:
            rect = x.img.get_rect()
            print(x.tname)
            while True:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        pygame.quit()
                        sys.exit()
                    elif event.type == pygame.MOUSEBUTTONDOWN:
                        if rect.collidepoint(pygame.mouse.get_pos()):
                            print('****6****')
                            pygame.Rect.inflate_ip(20, 30)

    def card_eff_anay(self):
        """分析手中牌面结构"""
        self.card_eff = {}.fromkeys(card_value, 0)

    def card_eff_count(self):
        """牌效统计"""
        pass

    def show_zhacard_btn(self):
        """显示扎牌按钮"""
        pass
