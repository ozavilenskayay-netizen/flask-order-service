# tests/conftest.py
import pytest
from src.order_service import create_app
from src.database import db
from src.models import User, Product

@pytest.fixture(scope='function')
def app():
    """Фикстура для создания тестового приложения"""
    # Используем SQLite в памяти
    app = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        'JWT_SECRET_KEY': 'test-secret-key',
        'WTF_CSRF_ENABLED': False
    })
    
    # Создаем контекст приложения
    with app.app_context():
        db.create_all()
        yield app
    
    # Очистка после тестов (без контекста)
    with app.app_context():
        db.session.remove()
        db.engine.dispose()

@pytest.fixture(scope='function')
def client(app):
    """Фикстура для создания тестового клиента"""
    return app.test_client()

@pytest.fixture(scope='function')
def test_user(app):
    """Фикстура для создания тестового пользователя"""
    with app.app_context():
        # Проверяем, существует ли пользователь
        user = User.query.filter_by(username='test_user').first()
        if not user:
            user = User(
                username='test_user',
                password='test_password',
                role='customer'
            )
            db.session.add(user)
            db.session.commit()
        return user

@pytest.fixture(scope='function')
def test_products(app):
    """Фикстура для создания тестовых товаров"""
    with app.app_context():
        # Проверяем, есть ли уже товары
        products = Product.query.all()
        if not products:
            products = [
                Product(name='Laptop', description='Gaming laptop', price=999.99, stock=10),
                Product(name='Phone', description='Smartphone', price=499.99, stock=20),
                Product(name='Headphones', description='Wireless headphones', price=199.99, stock=15)
            ]
            for product in products:
                db.session.add(product)
            db.session.commit()
        return products

@pytest.fixture(scope='function')
def auth_token(client, test_user):
    """Фикстура для получения токена авторизации"""
    response = client.post('/api/auth/login', json={
        'username': 'test_user',
        'password': 'test_password'
    })
    assert response.status_code == 200
    return response.json['access_token']

@pytest.fixture(scope='function')
def auth_headers(auth_token):
    """Фикстура для создания заголовков с токеном"""
    return {'Authorization': f'Bearer {auth_token}'}