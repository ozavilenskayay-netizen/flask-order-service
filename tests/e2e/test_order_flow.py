# tests/e2e/test_order_flow.py
import pytest
import json

class TestOrderFlowE2E:
    """E2E-тесты для сценария заказа товара"""
    
    def test_complete_order_flow(self, client, app, test_user, test_products, auth_headers):
        """
        E2E-тест: Логин → Создание заказа → Проверка статуса «Оплачен» → Проверка уменьшения остатка
        """
        
        # =============================================
        # 1. Получаем список товаров
        # =============================================
        response = client.get('/api/products')
        assert response.status_code == 200
        products_data = response.json
        
        assert products_data['success'] is True
        assert len(products_data['data']) == 3
        
        # Сохраняем ID товаров для заказа
        product_ids = [p['id'] for p in products_data['data']]
        
        # =============================================
        # 2. Создаем заказ (с авторизацией)
        # =============================================
        order_items = [
            {'product_id': product_ids[0], 'quantity': 2},
            {'product_id': product_ids[1], 'quantity': 1}
        ]
        
        response = client.post('/api/orders',
            json={'items': order_items},
            headers=auth_headers
        )
        
        # Выводим ошибку если есть
        if response.status_code != 201:
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json}")
        
        assert response.status_code == 201
        
        order_data = response.json
        assert order_data['success'] is True
        assert order_data['data']['status'] == 'pending'
        assert len(order_data['data']['items']) == 2
        
        order_id = order_data['data']['id']
        total_amount = order_data['data']['total_amount']
        
        # Проверяем сумму заказа
        expected_total = 999.99 * 2 + 499.99 * 1
        assert total_amount == expected_total
        
        # =============================================
        # 3. Проверяем, что заказ создан в БД
        # =============================================
        with app.app_context():
            from src.models import Order
            order = Order.query.get(order_id)
            assert order is not None
            assert order.status == 'pending'
            assert order.total_amount == expected_total
            assert len(order.items) == 2
        
        # =============================================
        # 4. Оплачиваем заказ
        # =============================================
        response = client.put(f'/api/orders/{order_id}/pay',
            headers=auth_headers
        )
        assert response.status_code == 200
        
        pay_data = response.json
        assert pay_data['success'] is True
        assert pay_data['data']['status'] == 'paid'
        assert pay_data['message'] == 'Order paid successfully'
        
        # =============================================
        # 5. Проверяем, что статус изменился на "Оплачен"
        # =============================================
        with app.app_context():
            from src.models import Order
            order = Order.query.get(order_id)
            assert order.status == 'paid'
        
        # =============================================
        # 6. Проверяем уменьшение остатка на складе
        # =============================================
        with app.app_context():
            from src.models import Product
            product1 = Product.query.get(product_ids[0])
            product2 = Product.query.get(product_ids[1])
            
            # Проверяем, что остаток уменьшился
            assert product1.stock == 8  # Было 10 - 2
            assert product2.stock == 19  # Было 20 - 1
            
            # Товар, который не заказывали, остался без изменений
            product3 = Product.query.get(product_ids[2])
            assert product3.stock == 15  # Было 15
        
        # =============================================
        # 7. Проверяем получение заказов пользователя
        # =============================================
        response = client.get('/api/orders',
            headers=auth_headers
        )
        assert response.status_code == 200
        
        orders_data = response.json
        assert orders_data['success'] is True
        assert len(orders_data['data']) >= 1
        
        # Находим наш заказ
        found_order = None
        for order in orders_data['data']:
            if order['id'] == order_id:
                found_order = order
                break
        
        assert found_order is not None
        assert found_order['status'] == 'paid'
        assert found_order['total_amount'] == expected_total
    
    def test_order_validation_error(self, client, auth_headers):
        """Тест проверки валидации заказа"""
        
        # 1. Заказ без товаров
        response = client.post('/api/orders', 
            json={'items': []},
            headers=auth_headers
        )
        assert response.status_code == 400
        assert response.json['success'] is False
        
        # 2. Заказ с несуществующим товаром
        response = client.post('/api/orders', 
            json={'items': [{'product_id': 9999, 'quantity': 1}]},
            headers=auth_headers
        )
        assert response.status_code == 404
        assert response.json['success'] is False
    
    def test_order_without_auth(self, client):
        """Тест создания заказа без авторизации"""
        response = client.post('/api/orders', 
            json={'items': [{'product_id': 1, 'quantity': 1}]}
        )
        # Должен вернуть 401 Unauthorized
        assert response.status_code == 401

    def test_duplicate_payment(self, client, app, test_user, test_products, auth_headers):
        """Тест повторной оплаты заказа"""
        
        # Создаем заказ
        products = test_products
        order_items = [{'product_id': products[0].id, 'quantity': 1}]
        
        response = client.post('/api/orders', 
            json={'items': order_items},
            headers=auth_headers
        )
        assert response.status_code == 201
        order_id = response.json['data']['id']
        
        # Оплачиваем заказ
        response = client.put(f'/api/orders/{order_id}/pay',
            headers=auth_headers
        )
        assert response.status_code == 200
        
        # Пытаемся оплатить снова
        response = client.put(f'/api/orders/{order_id}/pay',
            headers=auth_headers
        )
        assert response.status_code == 400
        assert 'cannot pay' in response.json['error']
    
    def test_stock_reduction_on_payment(self, client, app, test_user, test_products, auth_headers):
        """Тест уменьшения остатка при оплате (проверка блокировок)"""
        
        with app.app_context():
            from src.models import Product
            product = Product.query.get(test_products[0].id)
            initial_stock = product.stock
        
        # Создаем заказ
        response = client.post('/api/orders', 
            json={'items': [{'product_id': test_products[0].id, 'quantity': 3}]},
            headers=auth_headers
        )
        assert response.status_code == 201
        order_id = response.json['data']['id']
        
        # Оплачиваем заказ
        response = client.put(f'/api/orders/{order_id}/pay',
            headers=auth_headers
        )
        assert response.status_code == 200
        
        # Проверяем остаток
        with app.app_context():
            from src.models import Product
            product = Product.query.get(test_products[0].id)
            assert product.stock == initial_stock - 3