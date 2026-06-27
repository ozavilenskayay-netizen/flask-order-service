# src/models.py
from flask_sqlalchemy import SQLAlchemy
from src.database import db
from datetime import datetime

class User(db.Model):
    """Модель пользователя"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(50), default='customer')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    orders = db.relationship('Order', backref='user', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'role': self.role,
            'created_at': self.created_at.isoformat()
        }

class Product(db.Model):
    """Модель товара"""
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    order_items = db.relationship('OrderItem', backref='product', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'price': self.price,
            'stock': self.stock,
            'created_at': self.created_at.isoformat()
        }
    
    def reduce_stock(self, quantity):
        """Уменьшение остатка на складе"""
        if self.stock < quantity:
            raise ValueError(f'Not enough stock. Available: {self.stock}, requested: {quantity}')
        self.stock -= quantity
        return self.stock

class Order(db.Model):
    """Модель заказа"""
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    status = db.Column(db.String(50), default='pending')
    total_amount = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'status': self.status,
            'total_amount': self.total_amount,
            'items': [item.to_dict() for item in self.items],
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
    
    def calculate_total(self):
        """Расчет общей суммы заказа"""
        self.total_amount = sum(item.subtotal for item in self.items)
        return self.total_amount
    
    def pay(self):
        """Оплата заказа"""
        if self.status != 'pending':
            raise ValueError(f'Order status is {self.status}, cannot pay')
        
        # Проверяем наличие товаров на складе
        for item in self.items:
            product = Product.query.get(item.product_id)
            if not product:
                raise ValueError(f'Product {item.product_id} not found')
            product.reduce_stock(item.quantity)
        
        self.status = 'paid'
        db.session.commit()
        return self
    
    def cancel(self):
        """Отмена заказа"""
        if self.status == 'paid':
            raise ValueError('Cannot cancel paid order')
        self.status = 'cancelled'
        db.session.commit()
        return self

class OrderItem(db.Model):
    """Модель позиции заказа"""
    __tablename__ = 'order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)
    
    def to_dict(self):
        product = Product.query.get(self.product_id)
        return {
            'id': self.id,
            'product_id': self.product_id,
            'product_name': product.name if product else 'Unknown',
            'quantity': self.quantity,
            'price': self.price,
            'subtotal': self.subtotal
        }
