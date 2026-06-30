
sentence = (['上', '大', '人'], ['可','知','礼'], ['孔','乙','已'],['化','三','千'], ['七','十','土'],['八','九','子'], ['乙','二','三','四','五','六','七','八','九','十','赖'])
card_key = ['上','大','人','可','知','礼','孔','乙','已','化','三','千','二','四','五','六','七','八','九','十','子','土','赖']
card_link={'上':'上大人','大':'上大人','人':'上大人','可':'可知礼','知':'可知礼','礼':'可知礼','化':'化三叁赖千','千':'化三叁赖千',\
                '孔':'孔乙壹已','已':'孔乙壹已','子':'八九玖子','土':'七柒赖十土','乙':'孔已乙壹二三叁赖','壹':'孔已乙壹二三叁赖','二':'乙壹二三叁赖四',\
                '三':'乙壹二三叁四五伍赖','叁':'乙壹二三叁四五伍赖','四':'二三叁四五伍赖六','五':'三叁四五伍六七柒赖','伍':'三叁四五伍六七柒赖',\
                '六':'四五伍六七柒赖','七':'十土五伍六七柒八九玖赖','柒':'十土五伍六七柒八九玖赖','八':'六七柒八九玖十子赖','九':'七柒八九玖十子赖',\
                '玖':'七柒八九玖十子赖','十':'八九玖十土七柒赖','赖':'化千土乙壹二三叁四五伍六七柒八九玖十'}
class GameAnay():
    def __init__(self):
        self.full_sets = []
        self.defect_sets = []
        self.defect_num = 0

    def make_sentence(self):   # 断句，将手牌按分析难度断句，如上大人、可知礼；化三千、孔乙己、七十土、八九子；一二三四五六七八九十
        pass


    def is_suitable(self,sent, str, n):  # sent为手牌原型句，str为实际成型句型，n为扎数
        mlist = list(str)
        tlist = list(sent)
        num = 0
        print(mlist)
        dd = {k: mlist.count(k) for k in tlist}
        d = {k: mlist.count(k) % 3 for k in tlist}
        return

    def make_sets(self, a, b, c, x, y, z):
        '''句型分析，基本句型为abc,a=b=c为刻子，a!=b!=c,但相互关联则为顺子，则an=bn=cn=1;如为刻子，则（an>=3）or（bn>=3）or（cn>=3）,
        其余两项为0，当>=3时，扎、招数不为0.  '''
        # 刻子的处理
        if min(x,y,z) >=3:
            self.full_sets.append([[a * x],[b * y],[c * z]])
            x = y = z = 0
        elif min(x,y,z) < 3:
            for obj, count in [(a, x), (b, y), (c, z)]:
                full_count, defect_count = divmod(count, 3)
                self.full_sets.extend([[obj] * 3] * full_count)
                if obj == a:
                    x = defect_count
                elif obj == b:
                    y = defect_count
                else:
                    z = defect_count

        # 剩余对象组成顺子
        while x > 0 and y > 0 and z > 0:
            self.full_sets.append([a, b, c])
            x -= 1
            y -= 1
            z -= 1
        #计算缺口数
        if max(x,y,z) ==0 :
            self.defect_num += 0
        elif max(x,y,z) == 1 and (x+y+z)==2:
            self.defect_num += 1
        elif max(x,y,z) == 2 and (x+y+z)==2:
            self.defect_num += 1
        elif max(x,y,z) == 1 and (x+y+z)==1:
            self.defect_num += 2
        elif max(x,y,z) ==2 and (x+y+z) ==4:
            self.defect_num += 2
        elif max(x,y,z) == 2 and (x+y+z) ==3:
            self.defect_num += 3
        # 将剩余对象添加到defect_sets
        self.defect_sets.extend([[a * x]+[b * y]+[c * z]])
        return self.full_sets, self.defect_sets, self.defect_num




    def count_point(self):      #计胡，分析每轮牌。如为顺子，则计算其中精的胡数，成句的胡数；如为刻子，则判定红与黑及主精、旁精，赋于相应的胡数。
        pass

    def chunking(self):     # 断句,分块，一手牌必定分为九句，要么是顺子，要么是刻子，有且仅有一句牌必定缺一张成句。
        pass

if __name__ == "__main__":
    game_ai = GameAnay()
    x, y, z = 3, 1, 3  # 示例输入数据
    full, defect, defect_num = game_ai.make_sets('上', '大', '人', x, y, z)
    print("Full sets:", full)
    print("Defect sets:", defect)
    print("Defect num:", defect_num)