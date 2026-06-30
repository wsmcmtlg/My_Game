# -*- coding: utf-8 -*-
"""
湖北公安花牌 - 牌类
"""
import pygame


def once(func):
    """装饰器：确保方法只执行一次"""
    def wrapper(*args, **kwargs):
        if not wrapper.has_run:
            result = func(*args, **kwargs)
            wrapper.has_run = True
            return result
        else:
            print(f"{func.__name__} has already run and will not run again.")
            return None
    wrapper.has_run = False
    return wrapper


class Card:
    """牌类"""

    def __init__(self):
        image = pygame.image.load('./mylhpico_20/kmpcard/card/113.png')
        self.tindex = 0          # 出厂位置
        self.sindex = 0          # 洗牌后位置
        self.parent = '牌池'     # 所属玩家
        self.pos_in_hand = 0     # 在手中的位置
        self.tname = ''          # 区分花皮精
        self.name = ''           # 不区分花皮精
        self.tpoint = 0
        self.tlink = ''
        self.twhere = 0
        self.tfocus = False
        self.img = image
        self.himg = image
        self.state = 'disabled'
        self.bimg = image
        self.rect = self.img.get_rect()
        self.prior = 0
        self._cached_result = None

        # 事件类型
        self.MOUSE_IN = pygame.USEREVENT + 1
        self.DRAGG_ING = pygame.USEREVENT + 2
        self.SINGLE_CLICK = pygame.USEREVENT + 3
        self.DOUBLE_CLICK = pygame.USEREVENT + 4

    def get_name(self):
        """获取牌名"""
        return self.tname

    def get_state(self):
        """获取状态"""
        return self.state

    def set_state(self):
        """切换状态"""
        if self.state == 'disabled':
            self.state = 'active'
        elif self.state == 'active':
            self.state = 'disabled'
        else:
            self.state = 'normal'

    def show(self, scr, zb, x, y):
        """显示牌面"""
        if zb == 0:
            scr.blit(self.img, (x, y))
        elif zb == 1:
            scr.blit(self.bimg, (x, y))
        else:
            print('Error!')

    def check_mouse_events(self, scr):
        """检查鼠标事件"""
        image_x, image_y = self.rect.bottomleft[0], self.rect.bottomleft[1]
        mouse_pos = pygame.mouse.get_pos()
        mouse_x, mouse_y = mouse_pos

        mouse_in_card = (
            image_x <= mouse_x <= image_x + self.img.get_width() and
            image_y <= mouse_y <= image_y + self.img.get_height()
        )
        mouse_press_card = mouse_in_card and pygame.mouse.get_pressed()[0]
        mouse_click_card = mouse_in_card and bool(pygame.event.get(pygame.MOUSEBUTTONDOWN))

        if mouse_press_card:
            pygame.event.post(pygame.event.Event(self.DRAGG_ING))
            self.rect.center = mouse_pos
            scr.blit(self.img, self.rect)
            pygame.display.flip()
            return (self.parent, self.pos_in_hand, self.tname, self.rect)

        elif mouse_click_card:
            pygame.event.post(pygame.event.Event(self.SINGLE_CLICK))
            print(f'mouse single click {self.tname}!')
            return (self.parent, self.pos_in_hand, self.tname, self.rect)

        elif mouse_in_card:
            pygame.event.post(pygame.event.Event(self.MOUSE_IN))
            scr.blit(self.bimg, self.rect)
            pygame.display.flip()
            return (self.parent, self.pos_in_hand, self.tname, self.rect)

        else:
            scr.blit(self.img, self.rect)
            return None

    def mouse_in_card(self):
        """鼠标停留在牌面上，牌面变大"""
        if self._cached_result is None:
            self.rect.move_ip(0, -10)
            self._cached_result = self.rect
        return self._cached_result

    def dragg_ing_card(self, mouse_pos, scr):
        """拖动牌面"""
        self.rect.center = mouse_pos
        scr.fill((255, 255, 255))
        scr.blit(self.img, self.rect)
        pygame.display.flip()
        pygame.time.Clock().tick(60)

    def double_click_card(self, mouse_pos, scr):
        """牌面双击：当前玩家时出牌"""
        print(f"双击出牌: {self.tname}")
        return self

    def single_click_card(self, mouse_pos, scr):
        """牌面单击：非当前玩家时锁死位置"""
        print(f"单击锁定: {self.tname}")
        pass
