import os
import tempfile
import unittest
from io import BytesIO
from decimal import Decimal

from PIL import Image

from app import create_app
from app.extensions import db
from app.models import Category, Order, OrderStatusHistory, Product, ProductReview, User
from app.services.order_service import GUEST_CHECKOUT_USERNAME


class HardwareStoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = os.path.join(self.tmpdir.name, 'test.db')
        upload_dir = os.path.join(self.tmpdir.name, 'uploads')
        os.makedirs(upload_dir, exist_ok=True)

        self.app = create_app(
            {
                'TESTING': True,
                'SQLALCHEMY_DATABASE_URI': f'sqlite:///{db_path}',
                'UPLOAD_FOLDER': upload_dir,
                'CSRF_ENABLED': False,
                'MAIL_SUPPRESS_SEND': True,
                'MAIL_ENABLED': True,
                'MAIL_ADMIN_RECIPIENTS': ['admin@example.com'],
            }
        )
        self.client = self.app.test_client()

        with self.app.app_context():
            db.drop_all()
            db.create_all()
            self.seed_basic_data()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.tmpdir.cleanup()

    def seed_basic_data(self):
        category = Category(name='Инструменты', slug='tools')
        product = Product(
            name='Тестовый молоток',
            slug='test-hammer',
            description='Молоток для поиска и проверки каталога',
            price=Decimal('500.00'),
            stock=5,
            category=category,
        )
        admin = User(username='admin', email='admin@example.com', role='admin', is_admin=True)
        admin.set_password('adminpass')
        user = User(username='buyer', email='buyer@example.com', role='user', is_admin=False)
        user.set_password('password123')
        db.session.add_all([category, product, admin, user])
        db.session.commit()

    def login(self, username='admin', password='adminpass'):
        return self.client.post('/auth/login', data={'username': username, 'password': password}, follow_redirects=True)

    def test_register_and_login_flow(self):
        response = self.client.post(
            '/auth/register',
            data={'username': 'newuser', 'email': 'newuser@example.com', 'password': 'strongpass123'},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Регистрация успешна'.encode('utf-8'), response.data)

        response = self.client.post(
            '/auth/login',
            data={'username': 'newuser', 'password': 'strongpass123'},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Личный кабинет'.encode('utf-8'), response.data)

        with self.app.app_context():
            outbox = self.app.extensions.get('mail_outbox', [])
            self.assertTrue(any(msg['subject'] == 'Добро пожаловать в ХозМаркет' for msg in outbox))

    def test_guest_checkout_creates_order_and_uses_technical_guest_user(self):
        with self.client.session_transaction() as sess:
            sess['cart'] = {'1': 2}

        response = self.client.post(
            '/create',
            data={
                'name': 'Гость',
                'phone': '+79990000000',
                'email': 'guest@example.com',
                'address': 'г. Тест, ул. Проверочная, 1',
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Заказ'.encode('utf-8'), response.data)

        with self.app.app_context():
            guest = User.query.filter_by(username=GUEST_CHECKOUT_USERNAME).first()
            self.assertIsNotNone(guest)
            order = Order.query.order_by(Order.id.desc()).first()
            self.assertIsNotNone(order)
            self.assertEqual(order.user_id, guest.id)
            self.assertEqual(order.customer_name, 'Гость')
            self.assertEqual(order.email, 'guest@example.com')
            product = Product.query.first()
            self.assertEqual(product.stock, 3)
            self.assertEqual(OrderStatusHistory.query.filter_by(order_id=order.id).count(), 1)
            outbox = self.app.extensions.get('mail_outbox', [])
            self.assertTrue(any('Ваш заказ' in msg['subject'] for msg in outbox))
            self.assertTrue(any('Новый заказ' in msg['subject'] for msg in outbox))

    def test_catalog_search_and_in_stock_filter(self):
        with self.app.app_context():
            category = Category.query.first()
            sold_out = Product(
                name='Тестовая отвертка',
                slug='test-screwdriver',
                description='Отвертка для электрики',
                price=Decimal('300.00'),
                stock=0,
                category=category,
            )
            db.session.add(sold_out)
            db.session.commit()

        response = self.client.get('/catalog?q=электрики&in_stock=1')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Тестовая отвертка'.encode('utf-8'), response.data)

        response = self.client.get('/catalog?q=молоток&sort=price_desc')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Тестовый молоток'.encode('utf-8'), response.data)

    def test_register_rejects_weak_password(self):
        response = self.client.post(
            '/auth/register',
            data={'username': 'weakuser', 'email': 'weak@example.com', 'password': 'onlyletters'},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('хотя бы одну цифру'.encode('utf-8'), response.data)

    def test_callback_rejects_invalid_phone(self):
        response = self.client.post(
            '/callback',
            data={'name': 'Иван', 'phone': '12345', 'preferred_time': 'день', 'comment': 'Позвоните'},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('минимум 10'.encode('utf-8'), response.data)

    def test_cancel_order_restores_stock(self):
        with self.client.session_transaction() as sess:
            sess['cart'] = {'1': 2}

        self.client.post(
            '/create',
            data={'name': 'Гость', 'phone': '+79990000000', 'email': 'guest@example.com', 'address': 'г. Тест, ул. Проверочная, 1'},
            follow_redirects=True,
        )
        self.login()

        with self.app.app_context():
            order = Order.query.order_by(Order.id.desc()).first()
            self.assertEqual(Product.query.first().stock, 3)
            order_id = order.id

        response = self.client.post(
            f'/admin/orders/{order_id}/status',
            data={'status': 'canceled'},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)

        with self.app.app_context():
            product = Product.query.first()
            order = db.session.get(Order, order_id)
            self.assertEqual(order.status, 'canceled')
            self.assertEqual(product.stock, 5)
            self.assertGreaterEqual(OrderStatusHistory.query.filter_by(order_id=order_id).count(), 2)

    def test_profile_update_prefills_checkout(self):
        self.login('buyer', 'password123')
        response = self.client.post(
            '/account/profile',
            data={
                'full_name': 'Иванов Иван',
                'email': 'buyer@example.com',
                'phone': '+79991112233',
                'default_address': 'г. Тест, ул. Профильная, 5',
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Профиль обновлён'.encode('utf-8'), response.data)

        with self.client.session_transaction() as sess:
            sess['cart'] = {'1': 1}

        response = self.client.get('/checkout')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Иванов Иван'.encode('utf-8'), response.data)
        self.assertIn('+79991112233'.encode('utf-8'), response.data)
        self.assertIn('buyer@example.com'.encode('utf-8'), response.data)
        self.assertIn('ул. Профильная, 5'.encode('utf-8'), response.data)

    def test_customer_can_cancel_own_order_and_history_saved(self):
        self.login('buyer', 'password123')
        with self.client.session_transaction() as sess:
            sess['cart'] = {'1': 2}

        self.client.post(
            '/create',
            data={'name': 'Покупатель', 'phone': '+79990000001', 'email': 'buyer@example.com', 'address': 'г. Тест, ул. Покупателя, 7'},
            follow_redirects=True,
        )

        with self.app.app_context():
            order = Order.query.order_by(Order.id.desc()).first()
            order_id = order.id
            self.assertEqual(Product.query.first().stock, 3)

        response = self.client.post(f'/my/orders/{order_id}/cancel', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('Заказ отменён'.encode('utf-8'), response.data)

        with self.app.app_context():
            order = db.session.get(Order, order_id)
            product = Product.query.first()
            self.assertEqual(order.status, 'canceled')
            self.assertEqual(product.stock, 5)
            latest_entry = OrderStatusHistory.query.filter_by(order_id=order_id).order_by(OrderStatusHistory.id.desc()).first()
            self.assertIn('личного кабинета', latest_entry.comment)

    def test_repeat_order_adds_available_items_to_cart(self):
        self.login('buyer', 'password123')
        with self.client.session_transaction() as sess:
            sess['cart'] = {'1': 4}

        self.client.post(
            '/create',
            data={'name': 'Покупатель', 'phone': '+79990000001', 'email': 'buyer@example.com', 'address': 'г. Тест, ул. Покупателя, 7'},
            follow_redirects=True,
        )

        with self.app.app_context():
            order = Order.query.order_by(Order.id.desc()).first()
            order_id = order.id
            self.assertEqual(Product.query.first().stock, 1)

        with self.client.session_transaction() as sess:
            sess['cart'] = {}

        response = self.client.post(f'/my/orders/{order_id}/repeat', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('скорректировано по остатку'.encode('utf-8'), response.data)

        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get('cart'), {'1': 1})

    def test_admin_order_detail_and_search(self):
        with self.client.session_transaction() as sess:
            sess['cart'] = {'1': 1}
        self.client.post(
            '/create',
            data={'name': 'Тестовый Клиент', 'phone': '+79990000000', 'email': 'test-client@example.com', 'address': 'г. Тест, ул. Проверочная, 1'},
            follow_redirects=True,
        )
        self.login()

        response = self.client.get('/admin/orders/?q=test-client@example.com')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Тестовый Клиент'.encode('utf-8'), response.data)

        with self.app.app_context():
            order = Order.query.order_by(Order.id.desc()).first()
            order_id = order.id

        response = self.client.get(f'/admin/orders/{order_id}')
        self.assertEqual(response.status_code, 200)
        self.assertIn('История статусов'.encode('utf-8'), response.data)
        self.assertIn('Заказ оформлен клиентом'.encode('utf-8'), response.data)
        self.assertIn('test-client@example.com'.encode('utf-8'), response.data)

    def test_user_can_submit_review_and_admin_can_publish(self):
        self.login('buyer', 'password123')
        response = self.client.post(
            '/product/test-hammer/reviews',
            data={'rating': '5', 'title': 'Отличный товар', 'body': 'Очень удобный молоток для домашних работ.'},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Отзыв сохранён'.encode('utf-8'), response.data)

        with self.app.app_context():
            review = ProductReview.query.first()
            self.assertIsNotNone(review)
            self.assertFalse(review.is_approved)
            review_id = review.id

        self.client.post('/auth/logout', data={}, follow_redirects=True)
        self.login('admin', 'adminpass')
        response = self.client.post(f'/admin/reviews/{review_id}/approve', follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with self.app.app_context():
            review = db.session.get(ProductReview, review_id)
            self.assertTrue(review.is_approved)

        self.client.post('/auth/logout', data={}, follow_redirects=True)
        self.login('buyer', 'password123')
        response = self.client.get('/product/test-hammer')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Отличный товар'.encode('utf-8'), response.data)

    def test_review_form_requires_login(self):
        response = self.client.post(
            '/product/test-hammer/reviews',
            data={'rating': '5', 'title': 'Отличный', 'body': 'Хочу оставить отзыв.'},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn('/auth/login', response.headers.get('Location', ''))

    def test_reports_include_stage3_metrics(self):
        self.login('buyer', 'password123')
        self.client.post(
            '/product/test-hammer/reviews',
            data={'rating': '4', 'title': 'Хорошо', 'body': 'Неплохой инструмент, рекомендую.'},
            follow_redirects=True,
        )
        self.client.post('/auth/logout', data={}, follow_redirects=True)
        self.login('admin', 'adminpass')
        response = self.client.get('/admin/reports/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Гостевые заказы'.encode('utf-8'), response.data)
        self.assertIn('Средний рейтинг товаров'.encode('utf-8'), response.data)
        self.assertIn('Топ категорий'.encode('utf-8'), response.data)

    def test_catalog_category_route_and_placeholder_image(self):
        with self.app.app_context():
            plumbing = Category(name='Сантехника', slug='plumbing')
            mixer = Product(
                name='Тестовый смеситель',
                slug='test-mixer',
                description='Смеситель для проверки маршрута категории',
                price=Decimal('2500.00'),
                stock=2,
                category=plumbing,
            )
            db.session.add_all([plumbing, mixer])
            db.session.commit()

        response = self.client.get('/catalog/category/tools')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Тестовый молоток'.encode('utf-8'), response.data)
        self.assertNotIn('Тестовый смеситель'.encode('utf-8'), response.data)
        self.assertIn('/static/images/product-placeholder.svg'.encode('utf-8'), response.data)

    def test_catalog_rating_sort_places_best_rated_first(self):
        with self.app.app_context():
            category = Category.query.first()
            rated = Product(
                name='Тестовая дрель',
                slug='test-drill',
                description='Дрель для теста рейтинга',
                price=Decimal('3500.00'),
                stock=4,
                category=category,
            )
            db.session.add(rated)
            db.session.commit()

            buyer = User.query.filter_by(username='buyer').first()
            review = ProductReview(product_id=rated.id, user_id=buyer.id, rating=5, title='Супер', body='Очень мощная дрель для домашних работ.', is_approved=True)
            db.session.add(review)
            db.session.commit()

        response = self.client.get('/catalog?sort=rating_desc')
        self.assertEqual(response.status_code, 200)
        body = response.data.decode('utf-8')
        self.assertLess(body.index('Тестовая дрель'), body.index('Тестовый молоток'))

    def test_admin_upload_resizes_large_image(self):
        self.login('admin', 'adminpass')
        image = Image.new('RGB', (2200, 1800), color=(120, 180, 240))
        buffer = BytesIO()
        image.save(buffer, format='JPEG')
        buffer.seek(0)

        response = self.client.post(
            '/admin/products/create',
            data={
                'name': 'Тестовый уровень',
                'slug': 'test-level',
                'category_id': '1',
                'price': '900',
                'stock': '3',
                'description': 'Проверка обработки изображений',
                'image': (buffer, 'level.jpg'),
            },
            content_type='multipart/form-data',
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Товар добавлен'.encode('utf-8'), response.data)

        with self.app.app_context():
            product = Product.query.filter_by(slug='test-level').first()
            self.assertIsNotNone(product)
            self.assertTrue(product.image_url.startswith('/static/uploads/'))
            file_path = os.path.join(self.app.config['UPLOAD_FOLDER'], os.path.basename(product.image_url))
            with Image.open(file_path) as saved:
                self.assertLessEqual(saved.width, self.app.config.get('IMAGE_MAX_DIMENSION', 1400))
                self.assertLessEqual(saved.height, self.app.config.get('IMAGE_MAX_DIMENSION', 1400))

    def test_admin_rejects_invalid_image_file(self):
        self.login('admin', 'adminpass')
        fake = BytesIO(b'not-an-image')
        response = self.client.post(
            '/admin/products/create',
            data={
                'name': 'Плохой файл',
                'slug': 'bad-image-product',
                'category_id': '1',
                'price': '150',
                'stock': '1',
                'description': 'Файл не является картинкой',
                'image': (fake, 'broken.jpg'),
            },
            content_type='multipart/form-data',
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('не является корректным изображением'.encode('utf-8'), response.data)

        with self.app.app_context():
            self.assertIsNone(Product.query.filter_by(slug='bad-image-product').first())


    def test_ai_assistant_page_loads(self):
        response = self.client.get('/ai/assistant')
        self.assertEqual(response.status_code, 200)
        self.assertIn('AI-консультант по товарам'.encode('utf-8'), response.data)

    def test_ai_assistant_local_recommendation_contains_catalog_product(self):
        response = self.client.post(
            '/ai/assistant',
            data={'question': 'Подбери молоток для дома до 1000 рублей'},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Тестовый молоток'.encode('utf-8'), response.data)
        self.assertTrue(
            ('Локальный подбор'.encode('utf-8') in response.data)
            or ('Демо-режим'.encode('utf-8') in response.data)
        )


if __name__ == '__main__':
    unittest.main()
