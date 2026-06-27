# src/database.py
from flask_sqlalchemy import SQLAlchemy
import os

db = SQLAlchemy()

def init_db(app):
    """Инициализация базы данных"""
    with app.app_context():
        db.create_all()
        # Создаем тестового пользователя если его нет
        from src.models import User
        if not User.query.filter_by(username='test_user').first():
            test_user = User(
                username='test_user',
                password='test_password',
                role='customer'
            )
            db.session.add(test_user)
            db.session.commit()

def get_db():
    """Получение сессии БД"""
    return db
