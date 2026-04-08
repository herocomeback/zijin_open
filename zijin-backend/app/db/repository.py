"""
数据访问仓库 - 封装 CRUD 操作
"""


class Repository:
    """基础仓库类"""

    def __init__(self, session):
        self.session = session

    def create(self, model):
        """创建记录"""
        self.session.add(model)
        self.session.commit()
        return model

    def get(self, model_class, id):
        """获取记录"""
        return self.session.query(model_class).filter(model_class.id == id).first()

    def list(self, model_class):
        """列出所有记录"""
        return self.session.query(model_class).all()

    def update(self, model):
        """更新记录"""
        self.session.commit()
        return model

    def delete(self, model):
        """删除记录"""
        self.session.delete(model)
        self.session.commit()
