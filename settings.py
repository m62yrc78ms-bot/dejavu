# 盛放所有的配置信息
from flask_sqlalchemy import SQLAlchemy


# 创建SQLAlchemy对象
db = SQLAlchemy()

class Config:
    # 开启调试模式
    DEBUG = False


    # SQLite数据库，文件保存在项目根目录下的 house.db
    SQLALCHEMY_DATABASE_URI = 'sqlite:///house.db'
    # SQLite连接参数，允许在不同线程间共享连接
    SQLALCHEMY_ENGINE_OPTIONS = {'connect_args': {'check_same_thread': False}}

    # 压制警告信息
    SQLALCHEMY_TRACK_MODIFICATIONS = True
