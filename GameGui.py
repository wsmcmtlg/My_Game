# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 图形界面
"""
import pygame
from GameModule import GameModule

player_pos = {'Zplayer': (140, 470, 1000, 300), 'Xplayer': (1160, 20, 100, 750),
              'Splayer': (20, 20, 100, 750), 'Dearcard': (140, 20, 1000, 100),
              'Unlesscard': (260, 140, 760, 100), 'Zplayer_1': (260, 340, 760, 100),
              'Xplayer_1': (1040, 140, 100, 300), 'Splayer_1': (140, 140, 100, 300)}
player_stat = {'Gamestat1': (260, 250, 370, 80), 'Gamestat2': (650, 250, 370, 80)}
player_text = ['庄家手牌区', '下家手牌区', '上家手牌区', '余牌区', '弃牌区',
               '庄家明牌区', '下家明牌区', '上家明牌区', '游戏状态区', '玩家状态区']
player_text_pos = [(640, 730), (1230, 595), (90, 595), (640, 90), (640, 210),
                   (640, 410), (1110, 225), (150, 225), (510, 300), (670, 300)]
operatebtn = {'过': 0, '对': 1, '招': 2, '扎': 3, '胡': 4}


class GameGui:
    """图形界面"""

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((1300, 800))
        try:
            self.icon = pygame.image.load("./mylhpico_20/kmpcard/card/PYG03-flower.png")
            pygame.display.set_icon(self.icon)
        except Exception:
            pass
        pygame.display.set_caption("湖北公安花牌")
        self.screen.fill((255, 255, 255))
        self.GOLD = 255, 251, 0
        self.RED = pygame.Color('red')
        self.WHITE = 255, 255, 255
        pygame.time.Clock().tick(60)
        pygame.display.flip()

    def get_ready(self):
        """游戏准备"""
        self.deck = GameModule()
        self.deck.game_first_discard()
        self.deck.discard = self.deck.deal_card_before()
        self.player_rect = []
        self.game_stat = []
        self.Create_PlayerZone()
        self.deck.player_show_card(self.screen)
        self.show_player_text()
        # 显示庄家操作按钮
        oper_list = self.deck.player[0].player_first_operate()
        self.deck.player[0].game_operate_btn(oper_list, self.screen)

    def Create_PlayerZone(self):
        """创建牌区"""
        def player_zone(x, y, w, d):
            xzone = pygame.draw.rect(self.screen, self.RED, (x, y, w, d), 1)
            pygame.display.flip()
            return xzone

        self.player_rect = [
            player_zone(player_pos[x][0], player_pos[x][1],
                        player_pos[x][2], player_pos[x][3])
            for x in player_pos
        ]
        self.game_stat = [
            player_zone(player_stat[x][0], player_stat[x][1],
                        player_stat[x][2], player_stat[x][3])
            for x in player_stat
        ]
        for i in range(3):
            self.deck.player[i].rect = self.player_rect[i]

    def show_player_text(self):
        """显示玩家标签"""
        my_font = None
        try:
            my_font = pygame.font.Font("mylhpico_20/kmpcard/card/gfnf.ttf", 20)
        except Exception:
            my_font = pygame.font.Font(None, 20)

        for i in range(10):
            text_surface = my_font.render(player_text[i], True, (0, 0, 0), (255, 255, 255))
            x = player_text_pos[i][0]
            y = player_text_pos[i][1]

            if i == 2 or i == 7:
                rotated_surface = pygame.transform.rotate(text_surface, -90)
            elif i == 1 or i == 6:
                rotated_surface = pygame.transform.rotate(text_surface, 90)
            else:
                rotated_surface = text_surface

            self.screen.blit(rotated_surface, (x, y))
