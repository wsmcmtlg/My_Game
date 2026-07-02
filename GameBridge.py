# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 游戏桥接层
将核心引擎(GameEngine)与Pygame UI对接。
围绕112张物理牌构建，所有渲染操作直接使用Card对象的img/bimg。
"""

import pygame
import sys
import os

from hua_pai_game_core import (
    Card as CoreCard, create_deck, sort_cards,
    MeldType, FanType, WinType, Meld,
    Player as CorePlayer, GameEngine, GameState, AILevel,
)

# ============================================================
# 音效管理
# ============================================================

class SoundManager:
    """游戏音效管理，加载并播放操作音效和方言语音"""
    
    # 字面到语音文件名的映射（拼音）
    CHAR_SOUND_MAP = {
        '上': 'shang', '大': 'da', '人': 'ren', '可': 'ke', '知': 'zhi',
        '礼': 'li', '孔': 'kong', '乙': 'yi', '已': 'yii', '化': 'hua',
        '三': 'san', '千': 'qian', '二': 'er', '四': 'si', '五': 'wu',
        '六': 'liu', '七': 'qi', '八': 'ba', '九': 'jiu', '十': 'shi',
        '子': 'zi', '土': 'tu', '赖': 'lai',
    }
    
    def __init__(self, sounds_dir="sounds"):
        self.sounds_dir = sounds_dir
        self.sounds = {}  # name -> Sound对象
        self.voice_sounds = {}  # name -> Sound对象
        self.enabled = True
        self._load_sounds()
    
    def _load_sounds(self):
        """加载所有音效"""
        import os
        sd = self.sounds_dir
        if not os.path.isdir(sd):
            self.enabled = False
            return
        
        try:
            import pygame
            # 操作音效
            wav_files = {
                'click': 'click.wav', 'discard': 'discard.wav',
                'draw': 'draw.wav', 'pen': 'pen.wav', 'zhao': 'zhao.wav',
                'zha': 'zha.wav', 'chuan': 'chuan.wav', 'fan': 'fan.wav',
                'hu': 'hu.wav', 'zimo': 'zimo.wav', 'ting': 'ting.wav',
                'liuju': 'liuju.wav',
            }
            for name, fname in wav_files.items():
                path = os.path.join(sd, fname)
                if os.path.isfile(path):
                    try:
                        self.sounds[name] = pygame.mixer.Sound(path)
                    except Exception:
                        pass
            
            # 方言语音（v_前缀的mp3）
            for fname in os.listdir(sd):
                if fname.startswith('v_') and fname.endswith('.mp3'):
                    path = os.path.join(sd, fname)
                    try:
                        s = pygame.mixer.Sound(path)
                        # 去掉v_前缀和_v2后缀
                        key = fname[2:-4]  # v_xxx.mp3 -> xxx
                        if key.endswith('_v2'):
                            key = key[:-3]
                        self.voice_sounds[key] = s
                    except Exception:
                        pass
        except Exception:
            self.enabled = False
    
    def play(self, name):
        """播放操作音效"""
        if not self.enabled:
            return
        s = self.sounds.get(name)
        if s:
            try:
                s.play()
            except Exception:
                pass
    
    def play_voice(self, name):
        """播放方言语音"""
        if not self.enabled:
            return
        s = self.voice_sounds.get(name)
        if s:
            try:
                s.play()
            except Exception:
                pass
    
    def play_card_voice(self, char):
        """播放牌字方言语音"""
        key = self.CHAR_SOUND_MAP.get(char)
        if key:
            # 优先v2版本
            s = self.voice_sounds.get(f'{key}_v2')
            if not s:
                s = self.voice_sounds.get(f'play_{key}')
            if s:
                try:
                    s.play()
                except Exception:
                    pass
    
    def play_action_voice(self, action, char=None):
        """播放操作方言语音"""
        key = action
        # 优先v2版本
        s = self.voice_sounds.get(f'{key}_v2')
        if not s:
            s = self.voice_sounds.get(key)
        if s:
            try:
                s.play()
            except Exception:
                pass
        # 如果有牌字，同时播放牌字语音
        if char:
            self.play_card_voice(char)

# ============================================================
# 常量
# ============================================================

PLAYER_NAMES = ['Zplayer', 'Xplayer', 'Splayer']
PLAYER_LABELS = ['大玩家', '马克思', '马斯克']

PLAYER_POS = {
    'Zplayer':     (140, 560, 1020, 230),   # 庄家手牌区（底部）
    'Xplayer':     (1160, 20, 100, 750),    # 上家区域（右侧，保留用于_get_card_at_pos）
    'Splayer':     (20, 20, 100, 750),      # 下家区域（左侧，保留用于_get_card_at_pos）
    'Dearcard':    (300, 200, 700, 260),    # 弃牌区（中央）
    'Unlesscard':  (210, 12, 160, 60),      # 余牌区（顶部中央，紧凑）
    'Zplayer_1':   (200, 490, 760, 56),     # 庄家明牌区
    'Xplayer_1':   (1140, 195, 34, 400),    # 上家明牌区
    'Splayer_1':   (80, 195, 34, 400),      # 下家明牌区
}

CARD_W, CARD_H = 32, 44
GAP_H, GAP_V = 34, 46


class GameCard(CoreCard):
    """带Pygame图片的物理牌"""

    def __init__(self, id_, tname, img=None, bimg=None):
        super().__init__(id_, tname, img, bimg)
        self.rect = None
        self.pos_in_hand = -1
        self.parent = '牌池'

    def show(self, scr, x, y, show_label=False):
        if scr and self.img:
            scr.blit(self.img, (x, y))
        # 牌面文字标签（默认隐藏，按L键切换）
        if show_label and hasattr(self, '_label_surf') and self._label_surf:
            scr.blit(self._label_surf, (x + 1, y + 30))
        # 操作标记（碰/招/泛/铳）
        if self.tag and hasattr(self, '_tag_surfs'):
            ts = self._tag_surfs.get(self.tag)
            if ts:
                scr.blit(ts, (x + 2, y + 2))

    def show_highlight(self, scr, x, y, show_label=False):
        if scr and self.bimg:
            scr.blit(self.bimg, (x, y))
        # 牌面文字标签
        if show_label and hasattr(self, '_label_surf') and self._label_surf:
            scr.blit(self._label_surf, (x + 1, y + 30))
        # 操作标记（碰/招/泛/铳）
        if self.tag and hasattr(self, '_tag_surfs'):
            ts = self._tag_surfs.get(self.tag)
            if ts:
                scr.blit(ts, (x + 2, y + 2))


class GameBridge:
    """游戏桥接层"""

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((1300, 800))
        try:
            icon = pygame.image.load("./mylhpico_20/kmpcard/card/PYG03-flower.png")
            pygame.display.set_icon(icon)
        except Exception:
            pass
        pygame.display.set_caption("湖北公安花牌 - AI单机版")
        self.clock = pygame.time.Clock()

        # 字体
        self.font_small = None
        self.font_medium = None
        self.font_large = None
        self._init_fonts()

        # 核心引擎
        self.engine = GameEngine()
        self.running = False
        self.game_over_flag = False

        # 渲染状态
        self.buttons = []
        self.human_waiting = False
        self.human_actions = []
        self.human_response_card = None
        self.ai_acting = False
        self.showing_menu = False
        # AI等级（默认大师），双击旁家头像切换
        self.selected_levels = [AILevel.MASTER, AILevel.MASTER]
        self.last_click_ai_time = 0
        self.last_click_ai_idx = -1

        # 牌背图片
        self.card_back = None
        self._load_card_back()

        # 牌面图片缓存
        self.card_images = None
        self.card_bimages = None

        # 双击检测
        self.last_click_time = 0
        self.last_click_card_id = -1
        self.double_click_threshold = 500

        # 选中牌
        self.selected_card_id = -1
        # 最后摸到的牌（高亮用）
        self.last_drawn_card_id = -1
        # 扎牌阶段标志（开局反向扎牌时人类玩家待操作）
        self.human_zha_pending = False
        # 音效管理
        self.sound_mgr = SoundManager()
        # 初始化混音器
        try:
            pygame.mixer.init()
        except Exception:
            pass
        # 卡牌文字标签开关（默认隐藏）
        self.show_card_labels = False
        # 结算/听牌面板
        self.show_settle = False
        self.settle_data = None
        self.show_ting_info = False
        self.ting_data = None

    def _init_fonts(self):
        """初始化字体"""
        font_path = r"C:\Windows\Fonts\msyh.ttc"
        try:
            self.font_small = pygame.font.Font(font_path, 16)
            self.font_medium = pygame.font.Font(font_path, 20)
            self.font_large = pygame.font.Font(font_path, 28)
        except Exception:
            self.font_small = pygame.font.Font(None, 16)
            self.font_medium = pygame.font.Font(None, 20)
            self.font_large = pygame.font.Font(None, 28)

    def _load_card_back(self):
        """加载牌背图片并缩放到牌大小"""
        try:
            raw = pygame.image.load("./mylhpico_20/kmpcard/card/113.png")
            self.card_back = pygame.transform.scale(raw, (CARD_W, CARD_H))
        except Exception:
            self.card_back = pygame.Surface((CARD_W, CARD_H))
            self.card_back.fill((60, 120, 60))

    def _load_card_images(self):
        """加载112张牌面图片"""
        normal_dir = "./mylhpico_20/kmpcard/card_normal"
        highlight_dir = "./mylhpico_20/kmpcard/card_hightlight"
        images, bimages = [], []
        for i in range(112):
            try:
                img = pygame.image.load(os.path.join(normal_dir, f"{i + 1}.png"))
                bimg = pygame.image.load(os.path.join(highlight_dir, f"{i + 1}.png"))
            except Exception:
                img = pygame.Surface((CARD_W, CARD_H))
                img.fill((200, 200, 200))
                bimg = pygame.Surface((CARD_W, CARD_H))
                bimg.fill((255, 255, 0))
            images.append(img)
            bimages.append(bimg)
        self.card_images = images
        self.card_bimages = bimages

    def _create_game_cards(self):
        """创建带图片的112张物理牌"""
        if self.card_images is None:
            self._load_card_images()
        card_tnames = [
            '上','上','上','上','上','大','大','大','大','大',
            '人','人','人','人','人','可','可','可','可','可',
            '知','知','知','知','知','礼','礼','礼','礼','礼',
            '孔','孔','孔','孔','孔','乙','乙','乙','壹','壹',
            '已','已','已','已','已','化','化','化','化','化',
            '三','三','三','叁','叁','千','千','千','千','千',
            '二','二','二','二','二','四','四','四','四','四',
            '五','五','五','伍','伍','六','六','六','六','六',
            '七','七','七','柒','柒','八','八','八','八','八',
            '九','九','九','玖','玖','十','十','十','十','十',
            '子','子','子','子','子','土','土','土','土','土',
            '赖','赖',
        ]
        deck = []
        for i in range(112):
            img = self.card_images[i] if i < len(self.card_images) else None
            bimg = self.card_bimages[i] if i < len(self.card_bimages) else None
            card = GameCard(i, card_tnames[i], img, bimg)
            # 生成文字标签
            if self.font_small:
                name = card.name
                # 花牌特殊显示：花三→叁、花五→伍、花七→柒、花乙→壹、花九→玖
                display_name = card.tname if card.tname in ('壹','叁','伍','柒','玖') else name
                # 精牌用不同颜色
                from hua_pai_game_core.melds import is_jing, is_red_jing
                if is_jing(name):
                    color = (255, 80, 80) if is_red_jing(name) else (100, 100, 100)
                else:
                    color = (80, 80, 80)
                label = self.font_small.render(display_name, True, color)
                card._label_surf = label
                # 操作标记（碰/招/泛/铳）- 缩小50%
                card._tag_surfs = {}
                tiny_font = pygame.font.Font(None, 24)
                for tag_name, tag_color in [("碰", (80, 160, 255)), ("招", (80, 255, 80)),
                                             ("泛", (255, 160, 80)), ("铳", (255, 50, 50))]:
                    t = tiny_font.render(tag_name, True, (255, 255, 255))
                    tw, th = t.get_size()
                    tag_surf = pygame.Surface((tw + 1, th), pygame.SRCALPHA)
                    pygame.draw.rect(tag_surf, (*tag_color, 180),
                                     (0, 0, tw + 1, th), border_radius=1)
                    tag_surf.blit(t, (1, 0))
                    card._tag_surfs[tag_name] = tag_surf
            else:
                card._label_surf = None
                card._tag_surfs = {}
            deck.append(card)
        return deck

    def _inject_game_cards(self, game_deck):
        """用带图片的牌替换引擎中的Card对象"""
        for i, card in enumerate(self.engine.draw_pile):
            game_deck[card.id].tag = card.tag
            self.engine.draw_pile[i] = game_deck[card.id]
        for player in self.engine.players:
            for i, card in enumerate(player.hand_cards):
                game_deck[card.id].tag = card.tag
                player.hand_cards[i] = game_deck[card.id]
            for meld in player.hidden_melds:
                for i, card in enumerate(meld.cards):
                    game_deck[card.id].tag = card.tag
                    meld.cards[i] = game_deck[card.id]
            for meld in player.open_melds:
                for i, card in enumerate(meld.cards):
                    game_deck[card.id].tag = card.tag
                    meld.cards[i] = game_deck[card.id]
            for i, card in enumerate(player.discard_pile):
                game_deck[card.id].tag = card.tag
                player.discard_pile[i] = game_deck[card.id]
        if self.engine.last_discard:
            self.engine.last_discard = game_deck[self.engine.last_discard.id]
        # 全局弃牌日志
        if hasattr(self.engine, 'discard_log') and self.engine.discard_log:
            for i, card in enumerate(self.engine.discard_log):
                self.engine.discard_log[i] = game_deck[card.id]

    # ============================================================
    # 游戏初始化
    # ============================================================

    def start_game(self):
        """启动一局新游戏"""
        self.game_over_flag = False
        self.human_waiting = False
        self.buttons = []
        self.ai_acting = False
        self.human_zha_pending = False

        # 先创建带图片的牌
        game_deck = self._create_game_cards()
        self.engine.init_game(["玩家1", "玩家2", "玩家3"], [1, 2])
        self.engine.human_idx = 0

        # 设置AI等级
        self.engine.set_ai_level(1, self.selected_levels[0])
        self.engine.set_ai_level(2, self.selected_levels[1])

        # 先发牌，再注入图片（start_round创建了牌对象后替换为带图片的牌）
        self.engine.start_round()
        self.engine.zha_phase()
        self._inject_game_cards(game_deck)

        # 检查人类玩家是否有扎牌机会（zha_phase只处理AI，人类需要手动操作）
        human_zha_actions = []
        if not self.engine.players[0].is_ai:
            opportunities = self.engine.players[0].get_valid_actions_on_draw()
            human_zha_actions = [a for a in opportunities if a["action"] == "zha"]
            if human_zha_actions:
                pass  # 有扎牌机会
        
        if human_zha_actions:
            # 人类玩家有扎牌机会，显示按钮
            self.human_waiting = True
            self.human_actions = human_zha_actions + [{"action": "pass"}]
            self.human_zha_pending = True
            return
        
        result = self.engine.dealer_check_hu()
        if result.get("hu"):
            self._on_game_over(self.engine.winner, "天胡", result.get("score", 0))
            return

        if not self.engine.players[self.engine.dealer_idx].is_ai:
            self.human_waiting = True
            self.human_actions = [{"action": "discard"}]
        else:
            self._schedule_ai()

    def _schedule_ai(self):
        self.ai_acting = True

    # ============================================================
    # AI自动操作
    # ============================================================

    def _run_ai(self):
        """执行AI操作"""
        if self.game_over_flag or self.human_waiting:
            self.ai_acting = False
            return
        if not self.ai_acting:
            return

        state = self.engine.state
        result = None

        if state == GameState.DEALER_DISCARD:
            dealer = self.engine.players[self.engine.dealer_idx]
            if not dealer.is_ai:
                self.ai_acting = False
                return
            self.sound_mgr.play('draw')
            card = self.engine._ai_choose_discard(dealer)
            self.sound_mgr.play('discard')
            self.sound_mgr.play_card_voice(card.name)
            result = self.engine.dealer_discard(card.id)
        else:
            player = self.engine.players[self.engine.current_player_idx]
            if not player.is_ai:
                self.ai_acting = False
                return
            if state == GameState.PLAYER_DISCARD:
                self.sound_mgr.play('draw')
                card = self.engine._ai_choose_discard(player)
                self.sound_mgr.play('discard')
                self.sound_mgr.play_card_voice(card.name)
                result = self.engine.player_discard(card.id)
            elif state == GameState.SELF_CHECK:
                result = self.engine._ai_self_check(player)
            elif state == GameState.PEN_DISCARD:
                card = self.engine._ai_choose_discard(player)
                self.sound_mgr.play('discard')
                self.sound_mgr.play_card_voice(card.name)
                result = self.engine.player_discard(card.id)
            elif state == GameState.PLAYER_RESPONSE:
                result = self.engine.handle_player_response_pass()
            else:
                self.ai_acting = False
                return

        self._handle_result(result)

    def _handle_result(self, result):
        """处理操作结果"""
        if result is None:
            self.ai_acting = False
            return
        if result.get("game_over"):
            self._on_game_over(self.engine.winner,
                               result.get("type", "胡牌"),
                               result.get("score", 0))
            return

        action = result.get("action")
        if action == "wait_human":
            self.human_waiting = True
            self.human_actions = result.get("actions", [])
            self.human_response_card = self.engine.last_discard
            self.ai_acting = False
        elif action == "hu":
            self.sound_mgr.play('hu')
            self.sound_mgr.play_action_voice('hu')
            self._on_game_over(self.engine.players[result["player"]],
                               result.get("type", "胡牌"),
                               result.get("score", 0))
        elif action in ("fan", "zhao", "pen"):
            self.engine.last_discard = None
            # AI操作音效
            if action == "fan":
                self.sound_mgr.play('fan')
                self.sound_mgr.play_action_voice('fan')
            elif action == "zhao":
                self.sound_mgr.play('zhao')
                self.sound_mgr.play_action_voice('zhao')
            elif action == "pen":
                self.sound_mgr.play('pen')
                self.sound_mgr.play_action_voice('pen')
            self._schedule_ai()
        elif action == "no_hu":
            player = self.engine.players[result["player"]]
            if not player.is_ai and result.get("must_discard"):
                self.human_waiting = True
                self.human_actions = [{"action": "discard"}]
                self.ai_acting = False
                # 记录刚摸到的牌（手牌中最后一张是刚摸的，但排序后位置不定）
                # 通过比较引擎日志找到最近一次draw操作的牌
                for log in reversed(self.engine.game_log):
                    if log["action"] == "draw" and log["data"]["player"] == result["player"]:
                        self.last_drawn_card_id = log["data"]["card_id"]
                        break
            else:
                self._schedule_ai()
        elif action == "can_hu":
            self.human_waiting = True
            self.human_actions = [
                {"action": "hu", "score": result.get("score", 0)},
                {"action": "pass"},
            ]
            self.ai_acting = False
            # 记录刚摸到的牌
            for log in reversed(self.engine.game_log):
                if log["action"] == "draw" and log["data"]["player"] == result["player"]:
                    self.last_drawn_card_id = log["data"]["card_id"]
                    break
        elif action == "can_zha_chuan":
            self.human_waiting = True
            self.human_actions = result.get("actions", []) + [{"action": "pass"}]
            self.ai_acting = False


            # 记录刚摸到的牌
            for log in reversed(self.engine.game_log):
                if log["action"] == "draw" and log["data"]["player"] == result["player"]:
                    self.last_drawn_card_id = log["data"]["card_id"]
                    break
        else:
            self._schedule_ai()

    # ============================================================
    # 人类玩家操作
    # ============================================================

    def handle_human_discard(self, card_id):
        """处理人类玩家出牌"""
        self.human_waiting = False
        self.buttons = []
        self.selected_card_id = -1
        self.last_drawn_card_id = -1
        # 出牌音效
        self.sound_mgr.play('discard')
        # 找出牌字面并播放方言
        for c in self.engine.players[0].hand_cards:
            if c.id == card_id:
                self.sound_mgr.play_card_voice(c.name)
                break
        state = self.engine.state
        if state == GameState.DEALER_DISCARD:
            result = self.engine.dealer_discard(card_id)
        elif state == GameState.PLAYER_DISCARD:
            result = self.engine.player_discard(card_id)
        elif state == GameState.PEN_DISCARD:
            result = self.engine.handle_pen_discard(card_id)
        elif state == GameState.SELF_CHECK:
            # SELF_CHECK状态：先放弃胡/扎/穿，再出牌
            self.engine.handle_hu_pass(self.engine.current_player_idx)
            result = self.engine.player_discard(card_id)
        else:
            self._schedule_ai()
            return
        self._handle_result(result)

    def handle_human_action(self, action_name):
        """处理人类玩家按钮操作"""
        self.human_waiting = False
        self.buttons = []

        if action_name == "hu":
            self.sound_mgr.play('hu')
            self.sound_mgr.play_action_voice('hu')
            if self.engine.state == GameState.SELF_CHECK:
                self.engine._handle_hu_declare(
                    self.engine.current_player_idx, WinType.ZI_MO, 0)
            else:
                self.engine._handle_hu_declare(
                    self.engine.current_player_idx, WinType.ZHUO_TONG, 0)
            self._on_game_over(self.engine.winner, "胡牌", 0)
        elif action_name == "pass":
            self.sound_mgr.play('click')
            self.last_drawn_card_id = -1
            # 扎牌阶段点击"过"：跳过扎牌，继续游戏
            if self.human_zha_pending:
                self.human_zha_pending = False
                # 检查天胡
                result = self.engine.dealer_check_hu()
                if result.get("hu"):
                    self._on_game_over(self.engine.winner, "天胡", result.get("score", 0))
                    return
                # 继续游戏流程
                if not self.engine.players[self.engine.dealer_idx].is_ai:
                    self.human_waiting = True
                    self.human_actions = [{"action": "discard"}]
                else:
                    self._schedule_ai()
                return
            if self.engine.state == GameState.SELF_CHECK:
                result = self.engine.handle_hu_pass(self.engine.current_player_idx)
                self._handle_result(result)
            elif self.engine.state == GameState.PLAYER_RESPONSE:
                result = self.engine.handle_player_response_pass()
                self._handle_result(result)
            else:
                self._schedule_ai()
        elif action_name in ("zha", "chuan"):
            char = "三"
            # 音效
            if action_name == "zha":
                self.sound_mgr.play('zha')
                self.sound_mgr.play_action_voice('zha')
            else:
                self.sound_mgr.play('chuan')
                self.sound_mgr.play_action_voice('chuan')
            # 找牌字播放方言
            for a in self.human_actions:
                if a["action"] == action_name:
                    ch = a.get("char", "")
                    if ch:
                        self.sound_mgr.play_card_voice(ch)
                    break
            for a in self.human_actions:
                if a["action"] == action_name:
                    char = a.get("char", "三")
                    break
            # 扎牌阶段（开局反向扎牌）使用execute_zha直接处理
            if self.human_zha_pending:
                self.human_zha_pending = False
                self.sound_mgr.play('zha')
                self.sound_mgr.play_action_voice('zha')
                self.sound_mgr.play_card_voice(char)
                player = self.engine.players[0]
                meld = player.execute_zha(char)
                if meld:
                    if self.engine.draw_pile:
                        card = self.engine.draw_pile.pop()
                        player.draw_card(card)
                    self.engine._log_action("zha", {
                        "player": 0, "char": char,
                    })
                    # 扎牌后检查天胡
                    result = self.engine.dealer_check_hu()
                    if result.get("hu"):
                        self._on_game_over(self.engine.winner, "天胡", result.get("score", 0))
                        return
                    # 继续游戏流程
                    if not self.engine.players[self.engine.dealer_idx].is_ai:
                        self.human_waiting = True
                        self.human_actions = [{"action": "discard"}]
                    else:
                        self._schedule_ai()
                return
            result = self.engine.handle_zha_or_chuan(
                self.engine.current_player_idx, action_name, char)
            self._handle_result(result)
        elif action_name == "pen":
            if self.human_response_card:
                self.sound_mgr.play('pen')
                self.sound_mgr.play_action_voice('pen')
                if self.human_response_card:
                    self.sound_mgr.play_card_voice(self.human_response_card.name)
                result = self.engine._handle_pen(
                    self.engine.current_player_idx, self.human_response_card)
                if result.get("must_discard"):
                    self.human_waiting = True
                    self.human_actions = [{"action": "discard"}]
                else:
                    self._schedule_ai()
        elif action_name == "zhao":
            if self.human_response_card:
                self.sound_mgr.play('zhao')
                self.sound_mgr.play_action_voice('zhao')
                if self.human_response_card:
                    self.sound_mgr.play_card_voice(self.human_response_card.name)
                result = self.engine._handle_zhao(
                    self.engine.current_player_idx, self.human_response_card)
                self._handle_result(result)
        elif action_name == "discard":
            if self.selected_card_id >= 0:
                card_id = self.selected_card_id
                self.selected_card_id = -1
                self.handle_human_discard(card_id)
            else:
                self._schedule_ai()

    # ============================================================
    # 游戏结束
    # ============================================================

    def _on_game_over(self, winner, win_type, score):
        self.game_over_flag = True
        self.human_waiting = False
        self.ai_acting = False
        self.buttons = []
        # 自动显示结算表
        if hasattr(self.engine, 'settle'):
            self.settle_data = self.engine.settle()
            self.show_settle = True

    # ============================================================
    # 渲染（参考网页版布局）
    # ============================================================

    def render(self):
        """渲染一帧"""
        self.screen.fill((26, 71, 42))  # 深绿桌面
        # 绘制桌面背景纹理
        self._draw_table_bg()
        # 顶部面板：状态(左) + 余牌区(中) + 操作记录(右)
        self._draw_top_panels()
        # 旁家区域（含头像和AI等级）
        self._draw_side_players()
        # 中央弃牌区
        self._draw_discard()
        # 庄家信息
        self._draw_dealer_info()
        # 庄家明牌区
        self._draw_open_melds()
        # 庄家手牌区
        self._draw_hands()
        # 操作按钮
        if self.human_waiting:
            self._draw_action_buttons()
        # 游戏结束
        if self.show_ting_info:
            self._draw_ting_panel()
        if self.game_over_flag:
            self._draw_game_over()
        if self.show_settle:
            self._draw_settle_panel()
        # 快捷键提示
        if self.font_small:
            help_text = "F:查听牌  T:结算  L:牌面文字"
            surf = self.font_small.render(help_text, True, (120, 120, 110))
            self.screen.blit(surf, (1100, 5))
        pygame.display.flip()
        self.clock.tick(30)
        


    def _draw_table_bg(self):
        """桌面背景纹理 - 简单的装饰线"""
        w, h = 1300, 800
        # 中心区域浅色椭圆
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (40, 100, 60, 60), (w//2 - 350, h//2 - 250, 700, 500), 0)
        self.screen.blit(s, (0, 0))

    def _draw_panel(self, x, y, w, h, color=(0,0,0,100), border_color=None):
        """绘制半透明面板"""
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.fill(color)
        if border_color:
            # 边框也使用SRCALPHA支持透明
            bs = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(bs, border_color, (0, 0, w, h), 1)
            self.screen.blit(bs, (x, y))
        self.screen.blit(s, (x, y))

    def _draw_top_panels(self):
        """顶部三面板：状态(左) + 余牌区(中) + 操作记录(右)"""
        # ---- 左：游戏状态面板 ----
        self._draw_panel(12, 12, 180, 110, (0,0,0,160), (255,255,255,20))
        if self.font_small:
            y = 18
            items = [
                (f"第 {self.engine.round_number} 局", (218, 184, 11)),
                (f"回合: {self.engine.round_number}", (218, 184, 11)),
            ]
            state_names = {
                GameState.DEALER_DISCARD: "庄家出牌",
                GameState.PLAYER_DISCARD: "出牌",
                GameState.PLAYER_RESPONSE: "等待响应",
                GameState.SELF_CHECK: "自检",
                GameState.PEN_DISCARD: "碰后出牌",
                GameState.DRAW_CARD: "摸牌",
                GameState.GAME_OVER: "结束",
            }
            state_name = state_names.get(self.engine.state, str(self.engine.state.value))
            
            for label, val_text in [
                ("局数", f"第 {self.engine.round_number} 局"),
                ("阶段", state_name),
            ]:
                surf = self.font_small.render(f"{label}: {val_text}", True, (218, 184, 11))
                self.screen.blit(surf, (18, y))
                y += 22
            
            # 手牌数量（按seat_index显示）
            for player_idx in range(3):
                p = self.engine.players[player_idx]
                label = self._get_seat_label(player_idx)
                color = (218, 184, 11) if player_idx == self.engine.dealer_idx else (180, 180, 160)
                surf = self.font_small.render(f"{label}: {p.hand_count}张", True, color)
                self.screen.blit(surf, (18, y))
                y += 18

        # ---- 中：余牌区（紧凑） ----
        self._draw_panel(210, 12, 170, 60, (0,0,0,160), (255,255,255,20))
        if self.card_back:
            self.screen.blit(self.card_back, (220, 20))
            self.screen.blit(self.card_back, (248, 20))
            self.screen.blit(self.card_back, (276, 20))
        if self.font_small:
            pile = self.engine.draw_pile
            surf = self.font_small.render(f"余牌 {len(pile)}", True, (218, 184, 11))
            self.screen.blit(surf, (310, 28))

        # ---- 右：操作记录（竖向排列，顺序编号） ----
        self._draw_panel(390, 12, 500, 260, (0,0,0,160), (255,255,255,20))
        if self.font_small:
            # "操作记录"标签单独拎出来
            label_surf = self.font_small.render("操作记录", True, (218, 184, 11))
            self.screen.blit(label_surf, (398, 18))
            # 分隔线
            pygame.draw.line(self.screen, (218, 184, 11, 60), (398, 38), (680, 38), 1)
            
            logs = self.engine.game_log if self.engine.game_log else []
            # 所有日志条目都显示，序号连续（方便追踪Bug）
            display_entries = []
            for entry in logs:
                a = entry["action"]
                d = entry["data"]
                player_idx = d.get("player", -1)
                player_name = self._get_seat_label(player_idx)
                card_name = d.get("card", d.get("char", ""))
                txt_map = {
                    "discard": f"{player_name}出{card_name}",
                    "pen": f"{player_name}碰{card_name}",
                    "zhao": f"{player_name}招{card_name}",
                    "zha": f"{player_name}扎{card_name}",
                    "chuan": f"{player_name}穿{card_name}",
                    "fan": f"{player_name}泛{card_name}",
                    "hu": f"{player_name}胡!",
                    "tian_hu": "天胡!",
                    "huang_zhuang": "黄庄",
                    "start_round": f"第{d.get('round','?')}局",
                    "draw": f"{player_name}摸",
                }
                txt = txt_map.get(a, a)  # 未知操作也显示原始action名
                if txt:
                    display_entries.append(txt)
            # 每列10行，满后另起一列
            rows_per_col = 12
            col_w = 110
            for idx, txt in enumerate(display_entries):
                num = idx + 1
                col = (idx) // rows_per_col
                row = (idx) % rows_per_col
                cx = 398 + col * col_w
                cy = 44 + row * 16
                surf = self.font_small.render(f"{num}.{txt}", True, (180, 180, 160))
                self.screen.blit(surf, (cx, cy))

    def _get_player_by_seat(self, seat_idx: int):
        """按seat_index查找玩家（seat 0=庄家, 1=下家, 2=上家）"""
        for p in self.engine.players:
            if p.seat_index == seat_idx:
                return p
        return self.engine.players[seat_idx]  # fallback

    def _get_seat_label(self, player_idx: int) -> str:
        """名称固定对应物理位置：player[0]=大玩家, player[1]=马克思, player[2]=马斯克"""
        names = ["大玩家", "马克思", "马斯克"]
        if 0 <= player_idx < len(names):
            return names[player_idx]
        return ''

    def _get_ai_level_for_seat(self, seat_idx: int) -> AILevel:
        """获取指定seat的AI等级"""
        player = self._get_player_by_seat(seat_idx)
        if player and player.id in self.engine.ai_levels:
            return self.engine.ai_levels[player.id]
        return AILevel.MASTER

    def _draw_side_players(self):
        """绘制旁家（上家/下家）"""
        # ---- 左侧（player[2]的物理位置） ----
        player_left = self.engine.players[2]
        # 信息面板（含头像标识）
        level_names = {AILevel.NOVICE: "新手", AILevel.MASTER: "大师", AILevel.CHEATER: "老千"}
        lv1 = level_names.get(self._get_ai_level_for_seat(2), "大师")
        self._draw_panel(12, 140, 130, 60, (0,0,0,160), (255,255,255,20))
        if self.font_small:
            # 头像圆圈（庄家金色边框）
            is_dealer_left = (player_left.id == self.engine.dealer_idx)
            border_color = (255, 200, 50) if is_dealer_left else (218, 184, 11)
            pygame.draw.circle(self.screen, (60, 60, 60), (30, 158), 12)
            pygame.draw.circle(self.screen, border_color, (30, 158), 12, 2)
            surf = self.font_small.render("马", True, (218, 184, 11))
            self.screen.blit(surf, (24, 152))
            # 名称和等级
            left_label = self._get_seat_label(player_left.id)
            surf = self.font_small.render(f"{left_label}({lv1})", True, (218, 184, 11))
            self.screen.blit(surf, (48, 146))
            surf = self.font_small.render(f"手牌{player_left.hand_count}+明牌{len(player_left.open_melds)}", True, (180, 180, 160))
            self.screen.blit(surf, (48, 166))
            # 庄家徽章
            if is_dealer_left:
                badge_points = [(122, 146), (132, 156), (122, 166), (112, 156)]
                pygame.draw.polygon(self.screen, (255, 200, 50), badge_points)
                pygame.draw.polygon(self.screen, (200, 150, 30), badge_points, 1)
                badge_surf = self.font_small.render("庄", True, (80, 50, 10))
                self.screen.blit(badge_surf, (118, 153))
            # 提示
            surf = self.font_small.render("双击切换", True, (140, 140, 130))
            self.screen.blit(surf, (48, 182))
        
        # 手牌（背面，垂直排列，间距加大）
        hand_x, hand_y = 20, 200
        for i, card in enumerate(player_left.hand_cards):
            py = hand_y + i * 14
            if self.card_back:
                rotated = pygame.transform.rotate(self.card_back, 90)
                self.screen.blit(rotated, (hand_x, py))
            card.pos_in_hand = i
            card.rect = pygame.Rect(hand_x, py, CARD_H, CARD_W)
        
        # 明牌区面板（始终显示）
        self._draw_panel(66, 190, 44, 420, (0,0,0,80), (255,255,255,10))
        # 明牌区（垂直排列，牌面旋转90度）
        meld_x, meld_y = 72, 195
        for meld in player_left.open_melds:
            meld_type = meld.meld_type.name
            for card in meld.cards:
                if card.img:
                    rotated = pygame.transform.rotate(card.img, 90)
                    self.screen.blit(rotated, (meld_x, meld_y))
                # 操作标记（只显示在被碰/招/泛的旁家出牌上）
                if self.font_small and card.tag:
                    ts = card._tag_surfs.get(card.tag)
                    if ts:
                        self.screen.blit(ts, (meld_x + 2, meld_y + 2))
                meld_y += 34
            meld_y += 6
        # 暗牌区（扎牌）- 用牌背显示，在明牌区下方
        if player_left.hidden_melds:
            meld_y += 10
            for meld in player_left.hidden_melds:
                for card in meld.cards:
                    if self.card_back:
                        rotated = pygame.transform.rotate(self.card_back, 90)
                        self.screen.blit(rotated, (meld_x, meld_y))
                    meld_y += 34
                meld_y += 6

        # ---- 下家（右侧，seat_index=1） ----
        player_right = self._get_player_by_seat(1)
        # 信息面板（含头像标识）
        level_names = {AILevel.NOVICE: "新手", AILevel.MASTER: "大师", AILevel.CHEATER: "老千"}
        lv2 = level_names.get(self._get_ai_level_for_seat(1), "大师")
        self._draw_panel(1168, 140, 130, 60, (0,0,0,160), (255,255,255,20))
        if self.font_small:
            # 头像圆圈（庄家金色边框）
            is_dealer_right = (player_right.id == self.engine.dealer_idx)
            border_color = (255, 200, 50) if is_dealer_right else (218, 184, 11)
            pygame.draw.circle(self.screen, (60, 60, 60), (1186, 158), 12)
            pygame.draw.circle(self.screen, border_color, (1186, 158), 12, 2)
            surf = self.font_small.render("马", True, (218, 184, 11))
            self.screen.blit(surf, (1180, 152))
            # 名称和等级
            right_label = self._get_seat_label(player_right.id)
            surf = self.font_small.render(f"{right_label}({lv2})", True, (218, 184, 11))
            self.screen.blit(surf, (1204, 146))
            surf = self.font_small.render(f"手牌{player_right.hand_count}+明牌{len(player_right.open_melds)}", True, (180, 180, 160))
            self.screen.blit(surf, (1204, 166))
            # 庄家徽章
            if is_dealer_right:
                badge_points = [(1278, 146), (1288, 156), (1278, 166), (1268, 156)]
                pygame.draw.polygon(self.screen, (255, 200, 50), badge_points)
                pygame.draw.polygon(self.screen, (200, 150, 30), badge_points, 1)
                badge_surf = self.font_small.render("庄", True, (80, 50, 10))
                self.screen.blit(badge_surf, (1274, 153))
            # 提示
            surf = self.font_small.render("双击切换", True, (140, 140, 130))
            self.screen.blit(surf, (1204, 182))
        
        # 手牌（背面，垂直排列，间距加大）
        hand_x, hand_y = 1180, 200
        for i, card in enumerate(player_right.hand_cards):
            py = hand_y + i * 14
            if self.card_back:
                rotated = pygame.transform.rotate(self.card_back, 90)
                self.screen.blit(rotated, (hand_x, py))
            card.pos_in_hand = i
            card.rect = pygame.Rect(hand_x, py, CARD_H, CARD_W)
        
        # 明牌区面板（始终显示）
        self._draw_panel(1134, 190, 44, 420, (0,0,0,80), (255,255,255,10))
        # 明牌区（垂直排列，牌面旋转90度）
        meld_x, meld_y = 1140, 195
        for meld in player_right.open_melds:
            meld_type = meld.meld_type.name
            for card in meld.cards:
                if card.img:
                    rotated = pygame.transform.rotate(card.img, 90)
                    self.screen.blit(rotated, (meld_x, meld_y))
                # 操作标记（只显示在被碰/招/泛的旁家出牌上）
                if self.font_small and card.tag:
                    ts = card._tag_surfs.get(card.tag)
                    if ts:
                        self.screen.blit(ts, (meld_x + 2, meld_y + 2))
                meld_y += 34
            meld_y += 6
        # 暗牌区（扎牌）- 用牌背显示，在明牌区下方
        if player_right.hidden_melds:
            meld_y += 10
            for meld in player_right.hidden_melds:
                for card in meld.cards:
                    if self.card_back:
                        rotated = pygame.transform.rotate(self.card_back, 90)
                        self.screen.blit(rotated, (meld_x, meld_y))
                    meld_y += 34
                meld_y += 6

    def _draw_discard(self):
        """中央弃牌区 - 按出牌顺序排列"""
        self._draw_panel(300, 300, 700, 160, (0,0,0,80), (255,255,255,15))
        
        # 用discard_log按出牌顺序排列
        active_ids = set()
        for p in self.engine.players:
            for c in p.discard_pile:
                active_ids.add(c.id)
        
        if hasattr(self.engine, 'discard_log') and self.engine.discard_log:
            ordered = [c for c in self.engine.discard_log if c.id in active_ids]
        else:
            ordered = []
            for p in self.engine.players:
                ordered.extend(p.discard_pile)
        
        for i, card in enumerate(ordered):
            cx = 310 + (CARD_W + 2) * (i % 20)
            cy = 310 + (CARD_H + 2) * (i // 20)
            card.show(self.screen, cx, cy)
        
        total_discard = len(ordered)
        if self.font_small:
            text = self.font_small.render(f"弃牌: {total_discard}", True, (180, 180, 160))
            self.screen.blit(text, (310, 310 + (CARD_H + 2) * 3 + 5))

    def _draw_dealer_info(self):
        """庄家信息（含庄家徽章）"""
        player = self._get_player_by_seat(0)
        is_dealer = (player.id == self.engine.dealer_idx)
        self._draw_panel(12, 500, 150, 60, (0,0,0,160), (218, 184, 11, 100))
        if self.font_small:
            dealer_label = self._get_seat_label(0)
            surf = self.font_small.render(f"{dealer_label}(你)", True, (218, 184, 11))
            self.screen.blit(surf, (18, 506))
            surf = self.font_small.render(f"手牌 {player.hand_count} 张", True, (180, 180, 160))
            self.screen.blit(surf, (18, 526))
            # 庄家徽章
            if is_dealer:
                # 金色菱形徽章
                badge_points = [(150, 508), (158, 516), (150, 524), (142, 516)]
                pygame.draw.polygon(self.screen, (255, 200, 50), badge_points)
                pygame.draw.polygon(self.screen, (200, 150, 30), badge_points, 1)
                badge_surf = self.font_small.render("庄", True, (80, 50, 10))
                self.screen.blit(badge_surf, (146, 514))

    def _draw_open_melds(self):
        """庄家明牌区 + 暗牌区（扎牌）"""
        player = self._get_player_by_seat(0)
        # 始终显示面板（即使为空）
        open_count = sum(len(m.cards) for m in player.open_melds)
        hidden_count = sum(len(m.cards) for m in player.hidden_melds)
        total_count = open_count + hidden_count
        panel_w = max(100, total_count * 36 + 40) if total_count > 0 else 100
        self._draw_panel(160, 500, panel_w, 56, (0,0,0,120), (255,255,255,15))
        
        x, y = 170, 508
        # 明牌（带操作标记）
        for meld in player.open_melds:
            meld_type = meld.meld_type.name
            for card in meld.cards:
                card.show(self.screen, x, y, self.show_card_labels)
                # 操作标记（只显示在被碰/招/泛的旁家出牌上）
                if self.font_small and card.tag:
                    ts = card._tag_surfs.get(card.tag)
                    if ts:
                        self.screen.blit(ts, (x + 2, y + 2))
                x += 34
            x += 8
        # 暗牌（非扎/穿牌的坎牌用牌背显示）
        if player.hidden_melds:
            has_other = any(m.meld_type not in (MeldType.ZHA, MeldType.CHUAN) for m in player.hidden_melds)
            if has_other:
                x += 10
                for meld in player.hidden_melds:
                    if meld.meld_type not in (MeldType.ZHA, MeldType.CHUAN):
                        for card in meld.cards:
                            if self.card_back:
                                self.screen.blit(self.card_back, (x, y))
                            x += 34
                        x += 8

    def _draw_hands(self):
        """庄家手牌区（含扎牌/穿牌）"""
        player = self._get_player_by_seat(0)
        pos = PLAYER_POS['Zplayer']
        
        # 收集所有要显示的牌：手牌 + 扎/穿牌的牌
        all_cards = list(player.hand_cards)
        hidden_meld_cards = []  # (card, meld_type)
        for meld in player.hidden_melds:
            if meld.meld_type in (MeldType.ZHA, MeldType.CHUAN):
                for card in meld.cards:
                    hidden_meld_cards.append((card, meld.meld_type))
        all_cards.extend([c for c, _ in hidden_meld_cards])
        
        # 手牌区背景面板
        total_cards = len(all_cards)
        panel_w = max(pos[2], total_cards * 38 + 20)
        self._draw_panel(pos[0], pos[1], panel_w, pos[3], (0,0,0,100), (218, 184, 11, 60))
        
        # 提示文字
        if self.font_small:
            surf = self.font_small.render("双击出牌 | 点击选中", True, (180, 180, 160, 80))
            self.screen.blit(surf, (pos[0] + 10, pos[1] + 5))
        
        # 判断是否是人类玩家刚摸牌后的自检状态
        is_human_self_check = (
            not self.showing_menu and
            self.engine.current_player_idx == 0 and
            self.engine.state in (GameState.SELF_CHECK, GameState.PLAYER_DISCARD) and
            self.human_waiting
        )
        
        hm_card_ids = {c.id for c, _ in hidden_meld_cards}
        for i, card in enumerate(all_cards):
            px = pos[0] + 10 + GAP_H * (i % 26)
            py = pos[1] + 30 + GAP_V * (i // 26)
            is_hidden_meld = card.id in hm_card_ids
            
            if is_hidden_meld:
                # 扎/穿牌 - 正常显示牌面 + 锁定遮罩
                card.show(self.screen, px, py)
                # 半透明锁定遮罩（表示不可打出）
                lock_surf = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
                lock_surf.fill((100, 100, 100, 40))
                self.screen.blit(lock_surf, (px, py))
                # 扎/穿标签
                meld_type = None
                for c, mt in hidden_meld_cards:
                    if c.id == card.id:
                        meld_type = mt
                        break
                if meld_type and self.font_small:
                    tag_name = "扎" if meld_type == MeldType.ZHA else "穿"
                    ts = card._tag_surfs.get(tag_name)
                    if ts:
                        self.screen.blit(ts, (px + 2, py + 2))
            else:
                is_drawn = (is_human_self_check and card.id == self.last_drawn_card_id)
                if card.id == self.selected_card_id or is_drawn:
                    card.show_highlight(self.screen, px, py)
                    pygame.draw.rect(self.screen, (218, 184, 11), (px-1, py-1, CARD_W+2, CARD_H+2), 2)
                else:
                    card.show(self.screen, px, py)
            card.pos_in_hand = i
            card.rect = pygame.Rect(px, py, CARD_W, CARD_H)

    def _draw_action_buttons(self):
        """操作按钮"""
        self.buttons = []
        btn_w, btn_h = 70, 36
        start_x, y = 350, 720
        
        # 按钮面板背景
        total_w = len(self.human_actions) * (btn_w + 10) + 100
        self._draw_panel(start_x - 10, y - 5, total_w, btn_h + 10, (0,0,0,160), (218, 184, 11, 60))
        
        shown = {}
        has_pass = any(a["action"] == "pass" for a in self.human_actions)
        has_option = any(a["action"] in ("pen", "zhao", "zha", "chuan", "hu") for a in self.human_actions)
        
        for action in self.human_actions:
            act = action["action"]
            if act == "hu":
                label = f"胡({action.get('score', 0)})"
            elif act == "zha":
                label = f"扎({action.get('char', '')})"
            elif act == "chuan":
                label = f"穿({action.get('char', '')})"
            elif act == "pen":
                label = "碰"
            elif act == "zhao":
                label = "招"
            elif act == "pass":
                label = "过"
            elif act == "discard":
                label = "出牌"
            else:
                continue
            if act not in shown:
                shown[act] = True
                bx = start_x + len(self.buttons) * (btn_w + 10)
                btn_rect = pygame.Rect(bx, y, btn_w, btn_h)
                # 按钮样式
                is_highlight = act in ("hu", "pen", "zhao")
                if is_highlight:
                    pygame.draw.rect(self.screen, (180, 120, 30), btn_rect)
                else:
                    pygame.draw.rect(self.screen, (60, 60, 60), btn_rect)
                pygame.draw.rect(self.screen, (218, 184, 11) if is_highlight else (120, 120, 120), btn_rect, 2)
                if self.font_medium:
                    text = self.font_medium.render(label, True, (255, 255, 200) if is_highlight else (200, 200, 180))
                    tx = bx + (btn_w - text.get_width()) // 2
                    ty = y + (btn_h - text.get_height()) // 2
                    self.screen.blit(text, (tx, ty))
                self.buttons.append((btn_rect, act))
        
        # 有可选操作但没有"过"按钮时，自动添加
        if has_option and not has_pass:
            bx = start_x + len(self.buttons) * (btn_w + 10)
            btn_rect = pygame.Rect(bx, y, btn_w, btn_h)
            pygame.draw.rect(self.screen, (60, 60, 60), btn_rect)
            pygame.draw.rect(self.screen, (120, 120, 120), btn_rect, 2)
            if self.font_medium:
                text = self.font_medium.render("过", True, (200, 200, 180))
                tx = bx + (btn_w - text.get_width()) // 2
                ty = y + (btn_h - text.get_height()) // 2
                self.screen.blit(text, (tx, ty))
            self.buttons.append((btn_rect, "pass"))



    def _check_ting(self):
        """查听牌（F键）"""
        from hua_pai_game_core.analyzer import check_ting
        player = self.engine.players[0]
        result = check_ting(player.get_hand_for_analysis())
        self.ting_data = result
        self.show_ting_info = not self.show_ting_info

    def _show_settle(self):
        """显示结算（T键）"""
        self.settle_data = self.engine.settle()
        self.show_settle = not self.show_settle

    def _draw_ting_panel(self):
        if not self.ting_data: return
        d = self.ting_data
        W, H = 1280, 720
        pw, ph = 320, 260
        px, py = (W-pw)//2, (H-ph)//2
        self._draw_panel(px, py, pw, ph, (0,0,0,200), (60,60,60,50))
        y = py + 10
        if not d.get("is_ting"):
            self.screen.blit(self.font_small.render("未听牌",True,(200,200,200)), (px+20, y))
            return
        items = [f"听牌: {d.get('ting_type','未知')}", f"最佳胡数: {d['best_score']} 胡"]
        if d.get("zhu_jing"): items.append(f"主精: {d['zhu_jing']}")
        s = d['best_score']
        if s >= 17:
            items.append(f"得分: {3+max(0,(s-21-1)//5+1)} 分")
        for line in items:
            self.screen.blit(self.font_medium.render(line,True,(255,255,200)), (px+20, y))
            y += 28
        if d.get("best_melds"):
            y += 5
            self.screen.blit(self.font_small.render("牌型:",True,(200,200,200)), (px+20, y))
            y += 20
            for meld in d["best_melds"]:
                cs = "".join(c.get("char","?") for c in meld.get("cards",[]))
                self.screen.blit(self.font_small.render(f"[{cs}]",True,(180,255,180)), (px+30, y))
                y += 18
        self.screen.blit(self.font_small.render("F键关闭",True,(150,150,150)), (px+pw-80, py+ph-25))

    def _draw_settle_panel(self):
        if not self.settle_data: return
        d = self.settle_data
        W, H = 1280, 720
        pw, ph = 400, 320
        px, py = (W-pw)//2, (H-ph)//2
        self._draw_panel(px, py, pw, ph, (0,0,0,200), (60,60,60,50))
        y = py + 10
        self.screen.blit(self.font_medium.render("本局结算",True,(255,255,200)), (px+pw//2-40, y))
        y += 35
        wi = d.get("winner")
        for txt, c in [(f"结果: {d.get('win_type','黄庄')}",(200,255,200)),
                       (f"赢家: {self._get_seat_label(wi) if wi is not None else '无'}",(200,255,200))]:
            self.screen.blit(self.font_small.render(txt,True,c), (px+20, y)); y += 22
        for pid, sc in d.get("scores",{}).items():
            self.screen.blit(self.font_small.render(f"{self._get_seat_label(pid)}: {sc} 分",True,(200,200,200)), (px+20, y))
            y += 22
        nd = d.get("next_dealer")
        if nd is not None:
            self.screen.blit(self.font_small.render(f"下局庄家: {self._get_seat_label(nd)}",True,(200,200,255)), (px+20, y))
            y += 22
        y += 5
        for p in self.engine.players:
            cs = " ".join(c.name for c in p.hand_cards[:12])
            if len(p.hand_cards) > 12: cs += "..."
            self.screen.blit(self.font_small.render(f"{self._get_seat_label(p.id)}: {cs}",True,(180,180,180)), (px+15, y))
            y += 16
        self.screen.blit(self.font_small.render("T键关闭",True,(150,150,150)), (px+pw-80, py+ph-25))

    def _draw_game_over(self):
        """游戏结束遮罩"""
        if not self.font_large:
            return
        overlay = pygame.Surface((1300, 800))
        overlay.set_alpha(180)
        overlay.fill((0, 0, 0))
        self.screen.blit(overlay, (0, 0))
        
        if self.engine.winner:
            winner_label = self._get_seat_label(self.engine.winner.id)
            text1 = self.font_large.render(f"游戏结束 - {winner_label} 胡牌!", True, (218, 184, 11))
            text2 = self.font_medium.render("按 R 键重新开始", True, (200, 200, 200))
        else:
            text1 = self.font_large.render("游戏结束 - 流局", True, (200, 200, 200))
            text2 = self.font_medium.render("按 R 键重新开始", True, (200, 200, 200))
        self.screen.blit(text1, (650 - text1.get_width() // 2, 350))
        self.screen.blit(text2, (650 - text2.get_width() // 2, 400))
    def _get_card_at_pos(self, pos):
        """根据点击位置实时计算牌坐标，不依赖 card.rect"""
        player = self.engine.players[self.engine.current_player_idx]
        seat_idx = self.engine.current_player_idx
        name = PLAYER_NAMES[seat_idx]
        zone = PLAYER_POS[name]

        for i, card in enumerate(player.hand_cards):
            if seat_idx == 0:
                px = zone[0] + 10 + GAP_H * (i % 26)
                py = zone[1] + 30 + GAP_V * (i // 26)
            elif seat_idx == 1:
                px = zone[0] + 10
                py = zone[1] + 200 + i * 14
            else:
                px = zone[0] + 10
                py = zone[1] + 200 + i * 14

            rect = pygame.Rect(px, py, CARD_W, CARD_H)
            if rect.collidepoint(pos):
                return card, i
        return None, -1

# ============================================================
    # 事件处理
    # ============================================================

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_l:
                    self.show_card_labels = not self.show_card_labels
                if event.key == pygame.K_f:
                    self._check_ting()
                if event.key == pygame.K_t:
                    self._show_settle()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r and self.game_over_flag:
                    self.start_game()
                    return
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                    return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = pygame.mouse.get_pos()
                now = pygame.time.get_ticks()

                # 游戏内按钮
                for btn_rect, action in self.buttons:
                    if btn_rect.collidepoint(pos):
                        self.handle_human_action(action)
                        return

                # AI头像双击切换难度
                if not self.game_over_flag:
                    for seat_idx in (1, 2):
                        # 找到该seat对应的player索引
                        target_player = self._get_player_by_seat(seat_idx)
                        player_idx = target_player.id if target_player else seat_idx
                        if seat_idx == 1:
                            # 下家头像区域（右侧）
                            ax, ay, aw, ah = 1168, 140, 130, 60
                        else:
                            # 上家头像区域（左侧）
                            ax, ay, aw, ah = 12, 140, 130, 60
                        if ax <= pos[0] <= ax+aw and ay <= pos[1] <= ay+ah:
                            is_double = (player_idx == self.last_click_ai_idx and
                                         now - self.last_click_time < self.double_click_threshold)
                            self.last_click_time = now
                            self.last_click_ai_idx = player_idx
                            if is_double:
                                # 切换难度：新手→大师→老千→新手
                                current = self._get_ai_level_for_seat(seat_idx)
                                levels = [AILevel.NOVICE, AILevel.MASTER, AILevel.CHEATER]
                                next_idx = (levels.index(current) + 1) % 3
                                # 更新AI等级
                                if hasattr(self.engine, 'ai_levels'):
                                    self.engine.set_ai_level(player_idx, levels[next_idx])
                            return

                # 牌点击（实时坐标计算，不依赖card.rect）
                if self.human_waiting and any(
                    a["action"] == "discard" for a in self.human_actions
                ):
                    card, idx = self._get_card_at_pos(pos)
                    if card is not None:
                        is_double = (card.id == self.last_click_card_id and
                                     now - self.last_click_time < self.double_click_threshold)
                        self.last_click_time = now
                        self.last_click_card_id = card.id
                        if is_double:
                            self.selected_card_id = -1
                            self.handle_human_discard(card.id)
                        else:
                            if self.selected_card_id == card.id:
                                self.selected_card_id = -1
                            else:
                                self.selected_card_id = card.id
                        return
                    # 点击空白取消选中
                    self.selected_card_id = -1

    # ============================================================
    # 主循环
    # ============================================================

    def run(self):
        self.running = True
        self.start_game()
        while self.running:
            self.handle_events()
            if not self.human_waiting and not self.game_over_flag:
                state = self.engine.state
                if state == GameState.DEALER_DISCARD:
                    dealer = self.engine.players[self.engine.dealer_idx]
                    if dealer.is_ai:
                        self._run_ai()
                else:
                    player = self.engine.players[self.engine.current_player_idx]
                    if player.is_ai:
                        self._run_ai()
            self.render()
        pygame.quit()
        sys.exit()
