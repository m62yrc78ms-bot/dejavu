"""
house 项目 · 初始化种子数据脚本
================================================
用途：向 house 库的 house_info / user_info / house_recommend 三张表
      写入可直接驱动前端页面的真实感数据。

运行方式（必须用项目自带虚拟环境）：
    cd "D:\\2026-2027-1\\Web 应用开发\\house"
    .venv\\Scripts\\python.exe seed_data.py

设计要点（与项目代码严格对齐）：
  1. price / area 存【纯数字】—— 模板自己拼 "￥/月"、"平方米"，
     且价格预测用 price / area 算术，必须可参与运算。
  2. facilities 用【-】分隔 —— 详情页 facilities.split('-')，
     模板按 '冰箱'/'洗衣机' 等关键词显示图标，故设施名不带修饰词。
  3. address = "{block}-{小区名}"，block 独立成列 ——
     详情页柱状图用 addr.rsplit('-', 1)[1] 取小区名。
  4. rooms 枚举固定 —— 户型饼图/折线图精确匹配
     '1室1厅' / '2室1厅' / '2室2厅' / '3室2厅'。
  5. collect_id / seen_id 存【House.id 整数】，逗号分隔 ——
     蓝图里直接 House.query.get(int(hid))。
  6. house_recommend 保证用户两两有【≥2 条共同浏览】——
     Pearson 相关系数需共同项才有意义，否则推荐位永远为空。

脚本默认清空三张表后重新灌入（幂等，可反复执行）。
"""
import random
from datetime import datetime, timedelta

from flask import Flask

from settings import db, Config
from models import House, User, Recommend

# ---------------------------------------------------------------- 基础语料

# block（街道/商圈） -> 该商圈下的小区列表
BLOCKS = {
    '三里屯':   ['三里屯SOHO', '首开铂郡', '世贸工三', '三里屯soho公寓', '幸福二村'],
    '国贸':     ['建外SOHO', 'SOHO现代城', '金地中心', '珠江帝景', '新城国际'],
    '望京':     ['望京SOHO', '融科橄榄城', '大西洋新城', '望京西园', '望京花园'],
    '中关村':   ['知春里小区', '中关村南大街', '科贸中心', '知春路82号院', '京东科技园'],
    '五道口':   ['华清嘉园', '东升园', '成府路小区', '六道口小区', '清华同方'],
    '西二旗':   ['领秀新硅谷', '融泽嘉园', '智学苑', '龙泽苑', '西二旗铭科苑'],
    '双井':     ['富力城', '百环家园', '苹果社区', '九龙花园', '首城国际'],
    '亚运村':   ['安慧北里', '安贞西里', '华严北里', '大屯里小区', '亚运新新家园'],
    '东直门':   ['东环广场', '海晟名苑', '万国城MOMA', '清水苑', '十字坡小区'],
    '朝阳公园': ['朝阳公园1号', '公园1872', '泛海国际', '瞰都', '丽水嘉园'],
}

# 商圈 -> 所在区（region）
REGION_OF = {
    '三里屯': '朝阳', '国贸': '朝阳', '望京': '朝阳', '双井': '朝阳',
    '亚运村': '朝阳', '东直门': '东城', '朝阳公园': '朝阳',
    '中关村': '海淀', '五道口': '海淀', '西二旗': '海淀',
}

# 商圈 -> 交通条件（traffic 是 VARCHAR(100)）
TRAFFIC_OF = {
    '三里屯':   '地铁10号线团结湖站、地铁2号线东四十条站',
    '国贸':     '地铁1号线、10号线国贸站，多路公交直达',
    '望京':     '地铁14号线望京站、15号线望京西站',
    '中关村':   '地铁4号线中关村站、10号线海淀黄庄站',
    '五道口':   '地铁13号线五道口站，城铁便利',
    '西二旗':   '地铁13号线西二旗站、昌平线换乘',
    '双井':     '地铁7号线、10号线双井站',
    '亚运村':   '地铁8号线安华桥站、5号线立水桥站',
    '东直门':   '地铁2号线、13号线、机场线东直门站',
    '朝阳公园': '地铁14号线枣营站、6号线金台路站',
}

# 户型 —— 固定枚举，与详情页图表精确匹配
ROOM_ENUM = ['1室1厅', '2室1厅', '2室2厅', '3室2厅']

# 面积区间（数字）
AREA_RANGE = {
    '1室1厅': (38, 68),
    '2室1厅': (62, 95),
    '2室2厅': (85, 120),
    '3室2厅': (115, 165),
}

# 每平米月租金区间（元/平米/月）—— 决定租金水平与商圈贵贱排序
# 校验基准：一居室 40~70 平，整租月租大致落在 3500~10000 元
UNIT_PRICE = {
    '三里屯': (105, 140), '国贸': (110, 150), '东直门': (100, 135),
    '朝阳公园': (95, 130), '双井': (88, 120), '望京': (78, 110),
    '亚运村': (75, 105), '中关村': (92, 125), '五道口': (88, 120),
    '西二旗': (65, 95),
}

DIRECTIONS = ['朝南', '朝北', '朝东', '朝西', '南北通透', '东南向', '西南向']
RENT_TYPES = ['整租', '合租', '主卧', '次卧', '单间']

# 配套设施 —— 只用详情页模板识别的那 10 个词，保证图标能亮
FACILITY_POOL = ['床', '宽带', '洗衣机', '空调', '热水器', '暖气',
                 '天然气', '电视', '冰箱', '电梯']

# 模板里辅助展示用（不落库），这些词只出现在 title / highlights 里
DECOR = ['精装修', '简装修', '豪装', '拎包入住']

HIGHLIGHT_POOL = [
    '南北通透，采光极佳', '近地铁，通勤方便', '家具家电齐全，拎包入住',
    '小区环境安静，绿化好', '新装修，无甲醛', '周边配套成熟，生活便利',
    '楼层适中，视野开阔', '独立厨卫，隔断合理', '房东直租，无中介费',
    '紧邻大型商场，购物方便',
]

MATCHING_POOL = [
    '附近有大型超市、便利店、菜市场', '步行可达商场、餐饮一条街',
    '周边有三甲医院、银行网点', '临近公园，适合散步运动',
    '小区门口有快递驿站、干洗店', '附近有幼儿园、小学，教育资源便利',
    '紧邻写字楼商圈，上班族聚集', '楼下有健身房、咖啡馆',
]

TRAVEL_POOL = [
    '公交：多路公交直达，出行便利', '距地铁站步行约5分钟',
    '小区门口即公交站，换乘方便', '共享单车充足，短途出行便捷',
    '距地铁站步行约10分钟，沿途有商业街', '多条公交线路交汇，通勤选择多',
]

SURNAMES = ['张', '王', '李', '刘', '陈', '杨', '赵', '黄', '周', '吴',
            '徐', '孙', '马', '朱', '胡', '林', '郭', '何', '高', '罗']
GIVEN = ['先生', '女士', '经理', '老师']

# 用户昵称池（够 15 个互不重复）
USER_NAMES = [
    'linlin', 'wangwei', 'zhangsan', 'lisi', 'chenxi',
    'yangfan', 'zhaolei', 'huangyu', 'zhoujie', 'wumin',
    'xuting', 'sunhao', 'majun', 'zhuyan', 'hulin',
]

USER_ADDR = ['朝阳-三里屯', '海淀-中关村', '朝阳-望京', '东城-东直门',
             '朝阳-国贸', '海淀-五道口', '朝阳-双井', '海淀-西二旗',
             '朝阳-亚运村', '朝阳-朝阳公园']


# ---------------------------------------------------------------- 生成逻辑

# 房源总量：10 个商圈 × 30 套。
# 不宜太少——列表页每页 10 条，且详情页图表按 (商圈, publish_time) 分组绘图。
TOTAL_HOUSES = 300


def build_houses(total=TOTAL_HOUSES):
    """
    生成房源列表，返回待入库的 House 对象列表。

    total 取 300：10 个商圈 × 30 套。
    数量不能太少，原因有两个：
      1. 首页/列表页分页（每页 10 条），300 条 = 30 页，翻页演示才像样；
      2. 详情页的散点图/折线图按 (商圈, publish_time) 分组绘图，
         每个商圈至少要有十几套房才画得出形状。
    """
    houses = []
    block_list = list(BLOCKS.keys())
    per_block = total // len(block_list)          # 每个商圈均分
    day_span = 14                                  # 每商圈跨度 14 天

    for i in range(total):
        # 轮转分配商圈，保证每个商圈房源数一致
        block = block_list[(i // per_block) % len(block_list)]
        community = random.choice(BLOCKS[block])
        region = REGION_OF[block]
        rooms = random.choice(ROOM_ENUM)

        lo, hi = AREA_RANGE[rooms]
        area = random.randint(lo, hi)

        plo, phi = UNIT_PRICE[block]
        unit = random.uniform(plo, phi)
        price = int(round(area * unit / 50.0) * 50)  # 元/月，取整到 50

        direction = random.choice(DIRECTIONS)
        rent_type = random.choice(RENT_TYPES)
        decor = random.choice(DECOR)

        title = '{}{}·{}-{}平米-{}'.format(
            block, community, rooms, area, decor)

        # 设施数量随机 5~9 个，至少包含床和空调（详情页最显眼的两个）
        n = random.randint(5, 9)
        facs = set(random.sample(FACILITY_POOL, n))
        facs.update(['床', '空调'])
        # 按模板顺序排列，读起来稳定
        facilities = '-'.join([f for f in FACILITY_POOL if f in facs])

        highlights = '，'.join(random.sample(HIGHLIGHT_POOL, 3))
        matching = '，'.join(random.sample(MATCHING_POOL, 3))
        travel = '；'.join(random.sample(TRAVEL_POOL, 2))

        # 发布时间：同一商圈内压在 14 天里，且按序号轮转落到每一天，
        # 保证 (商圈, publish_time) 分组后每天都有若干套房源。
        # scatterdata / brokenlinedata 依赖这个分组来画点，天数太散会导致图形断裂。
        days_ago = (i % per_block) % day_span
        hour = random.randint(8, 21)
        minute = random.randint(0, 59)
        publish_time = int((datetime.now()
                            - timedelta(days=days_ago)).replace(
                                hour=hour, minute=minute,
                                second=0, microsecond=0).timestamp())

        landlord = random.choice(SURNAMES) + random.choice(GIVEN)
        phone_num = '1' + random.choice(['3', '5', '6', '7', '8', '9']) + \
                    ''.join([str(random.randint(0, 9)) for _ in range(9)])

        house_num = '{}-{}-{:04d}'.format(
            region, block, i + 1)

        # 浏览量：制造头部效应，让首页"热门房源"榜有区分度
        ratio = i / float(total)
        if ratio < 0.04:
            page_views = random.randint(900, 2800)
        elif ratio < 0.20:
            page_views = random.randint(300, 900)
        else:
            page_views = random.randint(20, 300)

        houses.append(House(
            title=title, rooms=rooms, area=str(area), price=str(price),
            direction=direction, rent_type=rent_type, region=region,
            block=block, address='{}-{}'.format(block, community),
            traffic=TRAFFIC_OF[block], publish_time=publish_time,
            facilities=facilities, highlights=highlights,
            matching=matching, travel=travel, page_views=page_views,
            landlord=landlord, phone_num=phone_num, house_num=house_num,
        ))
    return houses


def build_recommend(user_id_list, house_id_list):
    """
    构造浏览记录，保证：
      - 每个用户 8~20 条记录，score 在 1~9 之间
      - 用户两两之间存在 >= 2 条共同浏览的房源（Pearson 才能算出相似度）
    做法：所有用户共享一个"公共浏览池"（保证重叠），
          各自再随机补充私有记录（体现偏好差异）。
    """
    common_pool = random.sample(house_id_list, 24)   # 公共池，人人都有
    records = []
    for uid in user_id_list:
        seen = set(random.sample(common_pool, random.randint(6, 12)))
        # 私有记录：体现个体偏好差异
        extra = random.sample(house_id_list, random.randint(3, 9))
        seen.update(extra)
        for hid in seen:
            records.append((uid, hid, random.randint(1, 9)))
    return records


def seed_all():
    """写入全部种子数据，调用前需处于 app 上下文中。"""
    random.seed(20260930)   # 固定随机种子，结果可复现

    # ---------- 房源 ----------
    print('[2/5] 写入房源 house_info ...')
    houses = build_houses(TOTAL_HOUSES)
    db.session.add_all(houses)
    db.session.commit()
    house_ids = [h.id for h in House.query.all()]
    print('      写入 {} 条，id 范围 {} ~ {}'.format(
        len(house_ids), min(house_ids), max(house_ids)))

    # ---------- 用户 ----------
    print('[3/5] 写入用户 user_info ...')
    users = []
    for name in USER_NAMES:
        u = User(name=name,
                 password='123456',
                 email='{}@example.com'.format(name),
                 addr=random.choice(USER_ADDR),
                 collect_id=None, seen_id=None)
        users.append(u)
    db.session.add_all(users)
    db.session.commit()
    user_ids = [u.id for u in User.query.all()]
    print('      写入 {} 个用户，密码统一为 123456'.format(len(user_ids)))

    # ---------- 浏览记录 ----------
    print('[4/5] 写入浏览记录 house_recommend ...')
    recs = build_recommend(user_ids, house_ids)
    # 用房源真实 title / address / block 回填
    house_map = {h.id: h for h in House.query.all()}
    rows = []
    for uid, hid, score in recs:
        h = house_map[hid]
        rows.append(Recommend(user_id=uid, house_id=hid,
                              title=h.title, address=h.address,
                              block=h.block, score=score))
    db.session.add_all(rows)
    db.session.commit()
    print('      写入 {} 条浏览记录'.format(len(rows)))

    # ---------- 回填用户的收藏与浏览记录 ----------
    print('[5/5] 回填 user_info 的 collect_id / seen_id ...')
    all_recs = Recommend.query.all()
    by_user = {}
    for r in all_recs:
        by_user.setdefault(r.user_id, []).append(r.house_id)
    for u in User.query.all():
        ids = sorted(by_user.get(u.id, []))
        if not ids:
            continue
        # 浏览记录 = 全部浏览过的房源（逗号分隔的整数 id）
        u.seen_id = ','.join(str(i) for i in ids)
        # 收藏 = 从浏览记录里挑 3~6 条高分房源
        high = [r.house_id for r in all_recs
                if r.user_id == u.id and r.score >= 6]
        if not high:
            high = ids
        k = min(len(high), random.randint(3, 6))
        u.collect_id = ','.join(str(i) for i in sorted(random.sample(high, k)))
    db.session.commit()
    print('      收藏/浏览记录回填完成')


def seed_if_empty():
    """
    项目启动时调用：三张表都有数据则跳过，避免重复初始化。
    若只有部分表有数据，则先清空再重建，保证数据完整。
    """
    if House.query.count() and User.query.count() and Recommend.query.count():
        print('[seed] 已检测到初始化数据，跳过写入')
        return False

    db.session.query(Recommend).delete()
    db.session.query(User).delete()
    db.session.query(House).delete()
    db.session.commit()
    seed_all()
    return True


def main():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    with app.app_context():
        # ---------- 建表（SQLite：先删表再重建，保证干净且幂等） ----------
        print('[1/5] 初始化数据库表结构 ...')
        # 打印真实数据库文件路径，确认 app.py 与本脚本连的是同一个库
        print('      DB URL =', app.config['SQLALCHEMY_DATABASE_URI'])
        db.drop_all()
        db.create_all()
        print('      三张表已重建：house_info / user_info / house_recommend')

        seed_all()

        # ---------- 汇总校验 ----------
        print()
        print('=' * 58)
        print('灌入结果汇总')
        print('=' * 58)
        print('house_info      : {} 条'.format(House.query.count()))
        print('user_info       : {} 条'.format(User.query.count()))
        print('house_recommend : {} 条'.format(Recommend.query.count()))
        print('商圈(block)分布 :')
        from sqlalchemy import func
        for b, c in db.session.query(House.block, func.count()).group_by(
                House.block).order_by(func.count().desc()).all():
            print('    {:<10} {:>3} 套'.format(b, c))
        print()
        print('户型(rooms)分布 :')
        for r, c in db.session.query(House.rooms, func.count()).group_by(
                House.rooms).order_by(func.count().desc()).all():
            print('    {:<10} {:>3} 套'.format(r, c))
        print()
        print('价格区间抽查（元/月）:')
        # 注意 price/area 是 VARCHAR，直接 order_by 会按【字典序】排序（"9950">"10050"），
        # 必须转数值比较，否则最低/最高会显示反。
        price_num = db.cast(House.price, db.Integer)
        for h in House.query.order_by(price_num).limit(3):
            print('    最低 ￥{:<6} {:<10} {}平米'.format(
                h.price, h.block, h.area))
        for h in House.query.order_by(price_num.desc()).limit(3):
            print('    最高 ￥{:<6} {:<10} {}平米'.format(
                h.price, h.block, h.area))
        print()
        print('热度TOP5（首页热门榜）:')
        for h in House.query.order_by(House.page_views.desc()).limit(5):
            print('    {:>5} 次  {}'.format(h.page_views, h.title[:34]))
        print()
        print('最新TOP5（首页最新房源）:')
        for h in House.query.order_by(House.publish_time.desc()).limit(5):
            print('    {}  {}'.format(
                datetime.fromtimestamp(h.publish_time).strftime('%m-%d %H:%M'),
                h.title[:34]))
        print()
        print('样例用户:')
        for u in User.query.limit(3):
            print('    id={} {:<10} 收藏={:<22} 浏览{}条'.format(
                u.id, u.name, u.collect_id, len(u.seen_id.split(','))))
        print('=' * 58)


if __name__ == '__main__':
    main()
