from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()

class User(db.Model, UserMixin):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'user' або 'admin'
    orders = db.relationship('Order', backref='user', lazy=True)
    is_active = db.Column(db.Boolean, default=True)
    def is_active(self):
        return self.is_active
    @property
    def is_admin(self):
        return self.role == 'admin'

class Product(db.Model):
    __tablename__ = 'product'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    sku = db.Column(db.String(30), unique=True, nullable=False)
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(255))
    image_path = db.Column(db.String(512), nullable=True)

class Order(db.Model):
    __tablename__ = 'order'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'))
    quantity = db.Column(db.Integer)
    status = db.Column(db.String(20))  # Новий, В обробці, Доставлено, Скасовано
    order_date = db.Column(db.Date)
    contact_info = db.Column(db.String(100))
    product = db.relationship('Product')
    discount = db.Column(db.Float, default=0) # % знижки, наприклад 0, 5, 10
    total_sum = db.Column(db.Float, default=0) # реальна сума до сплати