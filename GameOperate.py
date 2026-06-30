# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 游戏操作主循环
"""
from GameGui import GameGui
import pygame
import sys

PLAYER_MAP = {'Zplayer': 0, 'Xplayer': 1, 'Splayer': 2}
PLAYER_ORDER = ['Zplayer', 'Xplayer', 'Splayer']


class GameOperate:
    """游戏操作控制器"""

    def __init__(self):
        self.Operate_index = 0
        self.game_is_over = False
        self.game = None
        self.CurrenPlayer = None
        self.first_zha = False
        self.round_count = 0
        self.discard_pool = []

    def game_star(self):
        """游戏初始化"""
        self.game = GameGui()
        self.game.get_ready()
        self.CurrenPlayer = self.game.deck.player[2]
        self.first_zha = self.game.deck.discard[4]
        self.game.deck.player[0].link_prior()
        self.game.deck.player[0].Is_Curren = True

        for p in self.game.deck.player[:3]:
            p.game_ref = self.game.deck

    def game_run(self):
        """游戏主循环"""
        while not self.game_is_over:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

            if self.first_zha:
                self.go_first_zha()
            else:
                self._normal_game_flow()

    # ----------------------------------------------------------------
    # 首轮扎牌
    # ----------------------------------------------------------------

    def go_first_zha(self):
        """首轮扎牌处理"""
        for player in [self.game.deck.player[2], self.game.deck.player[1],
                       self.game.deck.player[0]]:
            if player.zha_num >= 1:
                self.play_zha(player)
                player.mouse_and_card(self.game.screen)

        self.first_zha = False
        print("首轮扎牌完毕，进入正常游戏流程")

    def play_zha(self, gamer):
        """执行扎牌"""
        if gamer.zha_num >= 1 and gamer.will_zha:
            gamer.p_zha_card(self.game.deck.player[3].card)
            gamer.count_card()

    # ----------------------------------------------------------------
    # 正常游戏流程
    # ----------------------------------------------------------------

    def _normal_game_flow(self):
        """正常游戏流程"""
        current = self.CurrenPlayer

        if current.name == 'Zplayer' and current.Is_Win:
            self.game_over(current, None, '天胡')
            return

        if current.Is_Curren:
            discard_card = current.auto_dis_card()
            if discard_card is None:
                return

            self.discard_pool.append(discard_card)
            self.game.deck.player[4].card.append(discard_card)

            hu_player = self._check_hu_in_order(discard_card)
            if hu_player:
                self.game_over(hu_player, discard_card, '接炮胡')
                return

            zhao_player = self._check_zhao_in_order(discard_card)
            if zhao_player:
                self._execute_zhao(zhao_player, discard_card)
                return

            dui_player = self._check_dui_in_order(discard_card)
            if dui_player:
                self._execute_dui(dui_player, discard_card)
                return

            self._next_turn()

    # ----------------------------------------------------------------
    # 旁家响应判断
    # ----------------------------------------------------------------

    def _check_hu_in_order(self, card):
        """按顺序判断旁家是否能胡牌"""
        next_name = PLAYER_ORDER[(PLAYER_ORDER.index(self.CurrenPlayer.name) + 1) % 3]
        next_idx = PLAYER_MAP[next_name]
        next_player = self.game.deck.player[next_idx]

        next_player.player_operate(card)
        if next_player.can_hu:
            next_player.will_hu = True
            if next_player.pan_hu():
                return next_player

        prev_name = PLAYER_ORDER[(PLAYER_ORDER.index(self.CurrenPlayer.name) + 2) % 3]
        prev_idx = PLAYER_MAP[prev_name]
        prev_player = self.game.deck.player[prev_idx]

        prev_player.player_operate(card)
        if prev_player.can_hu:
            prev_player.will_hu = True
            if prev_player.pan_hu():
                return prev_player

        return None

    def _check_zhao_in_order(self, card):
        """按顺序判断旁家是否能招牌"""
        next_name = PLAYER_ORDER[(PLAYER_ORDER.index(self.CurrenPlayer.name) + 1) % 3]
        next_idx = PLAYER_MAP[next_name]
        next_player = self.game.deck.player[next_idx]

        next_player.player_operate(card)
        if next_player.can_zhao:
            next_player.will_zhao = True
            return next_player

        prev_name = PLAYER_ORDER[(PLAYER_ORDER.index(self.CurrenPlayer.name) + 2) % 3]
        prev_idx = PLAYER_MAP[prev_name]
        prev_player = self.game.deck.player[prev_idx]

        prev_player.player_operate(card)
        if prev_player.can_zhao:
            prev_player.will_zhao = True
            return prev_player

        return None

    def _check_dui_in_order(self, card):
        """按顺序判断旁家是否能碰牌"""
        next_name = PLAYER_ORDER[(PLAYER_ORDER.index(self.CurrenPlayer.name) + 1) % 3]
        next_idx = PLAYER_MAP[next_name]
        next_player = self.game.deck.player[next_idx]

        next_player.player_operate(card)
        if next_player.can_dui:
            next_player.will_dui = True
            return next_player

        prev_name = PLAYER_ORDER[(PLAYER_ORDER.index(self.CurrenPlayer.name) + 2) % 3]
        prev_idx = PLAYER_MAP[prev_name]
        prev_player = self.game.deck.player[prev_idx]

        prev_player.player_operate(card)
        if prev_player.can_dui:
            prev_player.will_dui = True
            return prev_player

        return None

    # ----------------------------------------------------------------
    # 执行操作
    # ----------------------------------------------------------------

    def _execute_zhao(self, player, card):
        """执行招牌操作"""
        print(f"{player.name} 执行招牌: {card.tname}")
        is_hu = player.p_zhao_card(card, self.game.deck.player[3].card)
        if is_hu:
            self.game_over(player, card, '招牌胡')
            return True

        self.CurrenPlayer = player
        player.Is_Curren = True
        return False

    def _execute_dui(self, player, card):
        """执行碰牌操作"""
        print(f"{player.name} 执行碰牌: {card.tname}")
        player.p_dui_card(card)

        self.CurrenPlayer = player
        player.Is_Curren = True

    def _next_turn(self):
        """轮到下一家"""
        current_idx = PLAYER_ORDER.index(self.CurrenPlayer.name)
        next_idx = (current_idx + 1) % 3
        next_name = PLAYER_ORDER[next_idx]

        self.CurrenPlayer.Is_Curren = False
        self.CurrenPlayer = self.game.deck.player[PLAYER_MAP[next_name]]
        self.CurrenPlayer.Is_Curren = True

        card = self.CurrenPlayer.dear_card(self.game.deck.player[3].card, from_top=True)
        if card is None:
            self.game_over(None, None, '流局')
            return

        self.round_count += 1
        print(f"第{self.round_count}轮: {self.CurrenPlayer.name} 摸牌")

    # ----------------------------------------------------------------
    # 游戏结束
    # ----------------------------------------------------------------

    def game_over(self, winner, card, reason):
        """游戏结束处理"""
        self.game_is_over = True
        if winner:
            hu_points = winner.get_hu_points()
            print(f"=== 游戏结束 ===")
            print(f"赢家: {winner.name}")
            print(f"方式: {reason}")
            print(f"胡数: {hu_points}")
            print(f"手牌: {[c.tname for c in winner.card]}")
        else:
            print(f"=== 游戏结束 - 流局 ===")

        for i in range(3):
            p = self.game.deck.player[i]
            print(f"{p.name} 手牌: {[c.tname for c in p.card]}")

    # ----------------------------------------------------------------
    # 兼容旧接口
    # ----------------------------------------------------------------

    def play_in_order(self):
        pass

    def x_s_player_panzhao(self, card):
        return self._check_zhao_in_order(card)

    def x_s_player_pandui(self, card):
        return self._check_dui_in_order(card)

    def x_s_player_panhu_in_order(self, card):
        return self._check_hu_in_order(card)

    def fquit(self, event):
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

    def mouse_in_card(self):
        for x in self.game.deck.player[0].card:
            if hasattr(x, 'collidepoint') and x.collidepoint(pygame.mouse.get_pos()):
                x.img.blit()

    def thefirstzha(self, s, x, z):
        pass

    def playzha(self, i, p):
        pass

    def deal_order_card(self):
        card = None
        if len(self.game.deck.player[3].card) > 0:
            card = self.game.deck.player[3].card[0]
            self.game.deck.player[3].card.pop(0)
            return card
        else:
            self.game_is_over = True
            return None

    def deal_reorder_card(self):
        card = None
        if len(self.game.deck.player[3].card) > 0:
            card = self.game.deck.player[3].card[-1]
            self.game.deck.player[3].card.pop()
            return card
        else:
            self.game_is_over = True
            return None

    def move_card(self):
        dragging = False
        x = None
        for event in pygame.event.get():
            self.fquit(event)
            if event.type == pygame.MOUSEBUTTONDOWN:
                if self.game.deck.player[0].rect and \
                   self.game.deck.player[0].rect.collidepoint(event.pos) and \
                   self.game.deck.player[0].Is_Curren:
                    for card in self.game.deck.player[0].card:
                        if card.rect and card.rect.collidepoint(event.pos):
                            dragging = True
                            x = card
                            break
            elif event.type == pygame.MOUSEBUTTONUP:
                dragging = False
            if dragging and x:
                x.rect.center = pygame.mouse.get_pos()
                self.game.screen.blit(x.img, x.rect)
                pygame.display.flip()

    def dis_card(self):
        click_count = 0
        click_timer = 0
        DOUBLE_CLICK_TIME = 250

        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if click_timer == 0:
                            click_count += 1
                            click_timer = pygame.time.get_ticks()
                        else:
                            if pygame.time.get_ticks() - click_timer < DOUBLE_CLICK_TIME:
                                click_count = 0
                                for x in self.game.deck.player[0].card:
                                    if x.rect and x.rect.collidepoint(event.pos):
                                        self.game.deck.player[0].dis_card(x.pos_in_hand)
                                        return
                            click_timer = 0
