from datetime import datetime

from flask import Flask, render_template

from models import House, Recommend, User
from seed_data import seed_if_empty
from settings import Config, db

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

# 项目启动时先建表，再用 seed_data.py 的数据做一次性初始化
with app.app_context():
    db.create_all()
    seed_if_empty()


HOUSE_COLUMNS = [
    ('编号', 'id'), ('标题', 'title'), ('户型', 'rooms'), ('面积', 'area'),
    ('租金(元/月)', 'price'), ('朝向', 'direction'), ('租住类型', 'rent_type'),
    ('区域', 'region'), ('街道', 'block'), ('小区', 'address'),
    ('发布时间', 'publish_time'), ('浏览量', 'page_views'),
    ('房东', 'landlord'), ('电话', 'phone_num'), ('房源编号', 'house_num'),
]

RECOMMEND_COLUMNS = [
    ('编号', 'id'), ('用户', 'user_name'), ('房源ID', 'house_id'),
    ('标题', 'title'), ('小区', 'address'), ('街道', 'block'),
    ('浏览得分', 'score'),
]

USER_COLUMNS = [
    ('编号', 'id'), ('昵称', 'name'), ('密码', 'password'), ('邮箱', 'email'),
    ('住址', 'addr'), ('收藏房源ID', 'collect_id'), ('浏览房源ID', 'seen_id'),
]


def build_rows(objects, columns, extra=None):
    """把模型对象转成模板可直接渲染的字典列表。"""
    fields = [key for _, key in columns]
    rows = []
    for obj in objects:
        row = {field: getattr(obj, field, None) for field in fields}
        if extra:
            row.update(extra(obj))
        rows.append(row)
    return rows


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/houses')
def houses():
    rows = build_rows(House.query.order_by(House.id).all(), HOUSE_COLUMNS)
    for row in rows:
        if row['publish_time']:
            row['publish_time'] = datetime.fromtimestamp(
                row['publish_time']).strftime('%Y-%m-%d %H:%M')
    return render_template('list.html', title='房源展示',
                           columns=HOUSE_COLUMNS, rows=rows, total=len(rows))


@app.route('/recommend')
def recommend():
    recommends = Recommend.query.order_by(
        Recommend.user_id, Recommend.score.desc(), Recommend.house_id).all()
    user_names = {user.id: user.name for user in User.query.all()}
    rows = build_rows(recommends, RECOMMEND_COLUMNS,
                      extra=lambda obj: {'user_name': user_names.get(
                          obj.user_id, '未知用户')})
    return render_template('list.html', title='推荐展示',
                           columns=RECOMMEND_COLUMNS, rows=rows, total=len(rows))


@app.route('/users')
def users():
    rows = build_rows(User.query.order_by(User.id).all(), USER_COLUMNS)
    return render_template('list.html', title='用户信息',
                           columns=USER_COLUMNS, rows=rows, total=len(rows))


if __name__ == '__main__':
    app.run()
