from MyCard import Card
from MyPlayer import Player
import pygame
import random

card_value=('上','上','上','上','上','大','大','大','大','大','人','人','人','人','人',\
            '可','可','可','可','可','知','知','知','知','知','礼','礼','礼','礼','礼',\
            '孔','孔','孔','孔','孔','乙','乙','乙','壹','壹','已','已','已','已','已',\
            '化','化','化','化','化','三','三','三','叁','叁','千','千','千','千','千',\
            '二','二','二','二','二' ,'四','四','四','四','四','五','五','五','伍','伍',\
            '六','六','六','六','六','七','七','七','柒','柒','八','八','八','八','八',\
            '九','九','九','玖','玖','十','十','十','十','十','子','子','子','子','子',\
            '土','土','土','土','土','赖','赖','别')

card_name=('上','上','上','上','上','大','大','大','大','大','人','人','人','人','人',\
            '可','可','可','可','可','知','知','知','知','知','礼','礼','礼','礼','礼',\
            '孔','孔','孔','孔','孔','乙','乙','乙','乙','乙','已','已','已','已','已',\
            '化','化','化','化','化','三','三','三','三','三','千','千','千','千','千',\
            '二','二','二','二','二' ,'四','四','四','四','四','五','五','五','五','五',\
            '六','六','六','六','六','七','七','七','七','七','八','八','八','八','八',\
            '九','九','九','九','九','十','十','十','十','十','子','子','子','子','子',\
            '土','土','土','土','土','赖','赖','别')

player_pos={'Zplayer':(160, 660, 850, 100), 'Xplayer':(1050, 60, 100, 700), 'Splayer':(20, 60, 100, 700),
            'Dearcard':(160, 60, 850, 100),'Unlesscard':(285, 180, 600, 160), 'Zplayer_1':(285, 530, 600, 100),
            'Xplayer_1':(910, 180, 100,450), 'Splayer_1':(160, 180, 100, 450)}

player_stat={'Gamestat1':(285, 360, 285, 160),'Gamestat2':(600, 360, 285, 160)}
player_order = {'Zplayer':'Xplayer','Xplayer':'Splayer','Splayer':'Zplayer'}
player_reorder = {'Splayer':'Xplayer','Xplayer':'Zplayer','Zplayer':'Splayer'}
card_parent=['庄家','上家','下家','牌池','弃牌','庄固','上固','下固']
the_unless_card = None

#---------------------------------------游戏界面类----------------------------------------------------------
class GameModule():      #初始化

    def __init__(self):
        self.player =[Player() for i in range(7)]
        self.player[0].next_player = self.player[1]         #顺序
        self.player[1].next_player = self.player[2]
        self.player[2].next_player = self.player[0]
        self.player[0].re_next_player = self.player[2]    #逆序
        self.player[2].re_next_player = self.player[1]
        self.player[1].re_next_player = self.player[0]
        self.first_zha = False
        self.discard = None

    def game_first_discard(self):        #牌区初始化
        player_name = [x for x in player_pos]
        for i in range(7):
            self.player[i].card = []
            self.player[i].name = player_name[i]
        self.img = [pygame.image.load("./mylhpico_20/kmpcard/card_normal/" + str(i + 1) + ".png") for i in range(112)]
        self.bimg = [pygame.image.load("./mylhpico_20/kmpcard/card_hightlight/" + str(i + 1) + ".png") for i in range(112)]
        self.cards = [Card() for i in range(112)]

        for i in range(112):
            self.cards[i].tname = card_value[i]
            self.cards[i].name = card_name[i]
            self.cards[i].tindex = i
            self.cards[i].parent = 4
            self.cards[i].img = self.img[i]
            self.cards[i].bimg = self.bimg[i]

        random.shuffle(self.cards)  # 洗牌

        for i in range(112):
            self.cards[i].sindex = i
        for i in range(75):
            self.cards[i].parent = card_parent[i % 3]
        for i in range(76,112):
            self.cards[i].parent = card_parent[3]

    def deal_card_before(self):   #第一轮发牌
        for i in range(25):     #每家发25张牌
            self.player[2].card.append(self.cards[i*3+2])
            self.player[0].card.append(self.cards[i*3])
            self.player[1].card.append(self.cards[i*3+1] )
        self.player[0].card.append(self.cards[75])   #庄家补齐第26张牌

        #每家牌面排序
        self.player[2].card.sort(key=lambda obj: obj.tindex)
        self.player[0].card.sort(key=lambda obj: obj.tindex)
        self.player[1].card.sort(key=lambda obj: obj.tindex)
        #余牌区加载并显示
        for i in range(76, 112):
            self.player[3].card.append(self.cards[i])
        for i in range(3):
            self.player[i].free_card = self.player[i].card

        a = self.player[0].the_first_zha = self.player[0].count_card()
        b = self.player[2].the_first_zha = self.player[2].count_card()
        c = self.player[1].the_first_zha = self.player[1].count_card()
        if any([a,b,c]):    # first_zha=[a[0],b[0],c[0]]
            self.first_zha = True    #如果三家有任意一家有扎，全局有扎操作待确认
        else:
            self.first_zha = False
        return self.player[0], self.player[1], self.player[2], self.player[3], self.first_zha

    def player_show_card(self, scr):     #显示每个玩家的手牌
        for x in self.player:
            x.card_show(x.name, scr)
            x.card_pos()

