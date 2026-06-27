# src/order_service.py
from flask import Flask, request, jsonify
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from src.database import db, init_db
from src.models import User, Product, Order, OrderItem
import os
from datetime import timedelta

def create_app(config=None):
    """Фабрика создания приложения"""
    app = Flask(__name__)
    
    # Конфигурация
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///orders.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'dev-secret-key')
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=1)
    
    if config:
        app.config.update(config)
    
    # Инициализация расширений
    db.init_app(app)
    jwt = JWTManager(app)
    
    # Инициализация БД
    with app.app_context():
        init_db(app)
    
    # =============================================
    # РОУТЫ
    # =============================================
    
    @app.route('/api/products', methods=['GET'])
    def get_products():
        products = Product.query.all()
        return jsonify({
            'success': True,
            'data': [p.to_dict() for p in products],
            'count': len(products)
        }), 200
    
    @app.route('/api/products/<int:product_id>', methods=['GET'])
    def get_product(product_id):
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'success': False, 'error': 'Product not found'}), 404
        return jsonify({'success': True, 'data': product.to_dict()}), 200
    
    @app.route('/api/auth/login', methods=['POST'])
    def login():
        data = request.get_json()
        if not data or not data.get('username') or not data.get('password'):
            return jsonify({'success': False, 'error': 'Username and password required'}), 400
        
        user = User.query.filter_by(username=data['username']).first()
        if not user or user.password != data['password']:
            return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
        
        # Преобразуем id в строку для JWT
        access_token = create_access_token(identity=str(user.id))
        return jsonify({
            'success': True,
            'access_token': access_token,
            'user': user.to_dict()
        }), 200
    
    @app.route('/api/orders', methods=['POST'])
    @jwt_required()
    def create_order():
        # Получаем user_id как строку и преобразуем в int
        user_id_str = get_jwt_identity()
        try:
            user_id = int(user_id_str)
        except ValueError:
            return jsonify({'success': False, 'error': 'Invalid user ID'}), 400
            
        data = request.get_json()
        
        if not data or not data.get('items'):
            return jsonify({'success': False, 'error': 'Items required'}), 400
        
        if not isinstance(data['items'], list):
            return jsonify({'success': False, 'error': 'Items must be a list'}), 400
        
        try:
            # Создаем заказ
            order = Order(user_id=user_id, status='pending')
            db.session.add(order)
            db.session.flush()
            
            total = 0
            for item_data in data['items']:
                product_id = item_data.get('product_id')
                quantity = item_data.get('quantity', 1)
                
                if not product_id:
                    db.session.rollback()
                    return jsonify({'success': False, 'error': 'Product ID required'}), 400
                
                product = Product.query.get(product_id)
                if not product:
                    db.session.rollback()
                    return jsonify({'success': False, 'error': f'Product {product_id} not found'}), 404
                
                if product.stock < quantity:
                    db.session.rollback()
                    return jsonify({
                        'success': False, 
                        'error': f'Not enough stock for {product.name}. Available: {product.stock}'
                    }), 400
                
                subtotal = product.price * quantity
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=product_id,
                    quantity=quantity,
                    price=product.price,
                    subtotal=subtotal
                )
                db.session.add(order_item)
                total += subtotal
            
            order.total_amount = total
            db.session.commit()
            
            return jsonify({
                'success': True,
                'data': order.to_dict()
            }), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)}), 400
    
    @app.route('/api/orders/<int:order_id>/pay', methods=['PUT'])
    @jwt_required()
    def pay_order(order_id):
        user_id_str = get_jwt_identity()
        try:
            user_id = int(user_id_str)
        except ValueError:
            return jsonify({'success': False, 'error': 'Invalid user ID'}), 400
            
        order = Order.query.get(order_id)
        
        if not order:
            return jsonify({'success': False, 'error': 'Order not found'}), 404
        
        if order.user_id != user_id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
        try:
            order.pay()
            return jsonify({
                'success': True,
                'data': order.to_dict(),
                'message': 'Order paid successfully'
            }), 200
        except ValueError as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)}), 400
    
    @app.route('/api/orders', methods=['GET'])
    @jwt_required()
    def get_orders():
        user_id_str = get_jwt_identity()
        try:
            user_id = int(user_id_str)
        except ValueError:
            return jsonify({'success': False, 'error': 'Invalid user ID'}), 400
            
        orders = Order.query.filter_by(user_id=user_id).all()
        return jsonify({
            'success': True,
            'data': [o.to_dict() for o in orders],
            'count': len(orders)
        }), 200
    
    @app.route('/api/orders/<int:order_id>', methods=['GET'])
    @jwt_required()
    def get_order(order_id):
        user_id_str = get_jwt_identity()
        try:
            user_id = int(user_id_str)
        except ValueError:
            return jsonify({'success': False, 'error': 'Invalid user ID'}), 400
            
        order = Order.query.get(order_id)
        
        if not order:
            return jsonify({'success': False, 'error': 'Order not found'}), 404
        
        if order.user_id != user_id:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
        return jsonify({
            'success': True,
            'data': order.to_dict()
        }), 200
    
    return app

app = create_app()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
