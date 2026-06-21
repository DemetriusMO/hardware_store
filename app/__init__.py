import os
import time
from decimal import Decimal

from flask import Flask, flash, redirect, request, url_for, render_template, g
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from .config import Config
from .extensions import db, login_manager, migrate
from .log_setup import configure_logging
from .models import User, Category, Product, Order, PromoCode
from .validation import ValidationError, generate_csrf_token, validate_csrf_request

from .blueprints.main import main_bp
from .blueprints.auth import auth_bp
from .blueprints.admin import admin_bp
from .blueprints.orders import orders_bp
from .blueprints.ai import ai_bp

try:
    from .blueprints.account import account_bp
except Exception:
    account_bp = None


def _ensure_schema_compatibility(app: Flask) -> None:
    engine = db.engine

    if engine.dialect.name != 'sqlite':
        return

    with engine.connect() as conn:
        rows = conn.exec_driver_sql('PRAGMA table_info(user);').fetchall()
        col_names = {r[1] for r in rows}

        required_user_columns = {
            'role': "ALTER TABLE user ADD COLUMN role VARCHAR(32) NOT NULL DEFAULT 'user';",
            'email': "ALTER TABLE user ADD COLUMN email VARCHAR(255);",
            'full_name': "ALTER TABLE user ADD COLUMN full_name VARCHAR(200);",
            'phone': "ALTER TABLE user ADD COLUMN phone VARCHAR(50);",
            'default_address': "ALTER TABLE user ADD COLUMN default_address TEXT;",
        }

        for column_name, sql in required_user_columns.items():
            if column_name not in col_names:
                conn.exec_driver_sql(sql)
                conn.commit()
                app.logger.info('Добавлена колонка user.%s для совместимости со старой БД.', column_name)

        order_rows = conn.exec_driver_sql('PRAGMA table_info("order");').fetchall()
        order_col_names = {r[1] for r in order_rows}
        if 'email' not in order_col_names:
            conn.exec_driver_sql('ALTER TABLE "order" ADD COLUMN email VARCHAR(255);')
            conn.commit()
            app.logger.info('Добавлена колонка order.email для совместимости со старой БД.')
        if 'promo_code' not in order_col_names:
            conn.exec_driver_sql('ALTER TABLE "order" ADD COLUMN promo_code VARCHAR(64);')
            conn.commit()
            app.logger.info('Добавлена колонка order.promo_code для совместимости со старой БД.')
        if 'discount_amount' not in order_col_names:
            conn.exec_driver_sql('ALTER TABLE "order" ADD COLUMN discount_amount NUMERIC(10, 2) NOT NULL DEFAULT 0;')
            conn.commit()
            app.logger.info('Добавлена колонка order.discount_amount для совместимости со старой БД.')

        try:
            conn.exec_driver_sql(
                "UPDATE user SET role='admin' WHERE is_admin=1 AND (role IS NULL OR role='user');"
            )
            conn.commit()
        except Exception:
            app.logger.exception('Не удалось синхронизировать роли пользователей со старым полем is_admin.')


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(401)
    def unauthorized(_error):
        return render_template('errors/401.html'), 401

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(413)
    def file_too_large(_error):
        flash('Файл слишком большой. Уменьшите размер и попробуйте ещё раз.', 'danger')
        return redirect(request.referrer or url_for('main.index'))

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        flash('Размер загружаемого файла превышает допустимый лимит.', 'danger')
        return redirect(request.referrer or url_for('main.index'))

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        app.logger.exception('Внутренняя ошибка сервера: %s', error)
        return render_template('errors/500.html'), 500

    @app.errorhandler(Exception)
    def handle_http_exception(error):
        if isinstance(error, HTTPException):
            return error
        db.session.rollback()
        app.logger.exception('Необработанное исключение: %s', error)
        return render_template('errors/500.html'), 500


def create_app(config_overrides: dict | None = None):
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    if app.config.get('ENABLE_FILE_LOGGING', True):
        os.makedirs(app.config['LOG_DIR'], exist_ok=True)

    configure_logging(app)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.before_request
    def track_request_start():
        g.request_started_at = time.perf_counter()

    @app.before_request
    def protect_from_csrf():
        try:
            validate_csrf_request()
        except ValidationError as exc:
            flash(str(exc), 'danger')
            app.logger.warning('CSRF validation failed for path %s: %s', request.path, exc)
            return redirect(request.referrer or url_for('main.index'))

    @app.after_request
    def log_request(response):
        duration_ms = None
        if hasattr(g, 'request_started_at'):
            duration_ms = (time.perf_counter() - g.request_started_at) * 1000

        should_log = request.method != 'GET' or response.status_code >= 400
        if should_log:
            app.logger.info(
                'HTTP %s -> %s%s',
                response.status_code,
                request.full_path.rstrip('?'),
                f' ({duration_ms:.1f} ms)' if duration_ms is not None else '',
            )
        return response

    @app.context_processor
    def inject_csrf_token():
        return {'csrf_token': generate_csrf_token}

    @app.template_filter('money')
    def money_filter(value):
        try:
            if value is None:
                value = Decimal('0.00')
            return f'{Decimal(value):.2f}'
        except Exception:
            return '0.00'

    @app.context_processor
    def inject_cart_count():
        from flask import session
        cart = session.get('cart', {})
        return {'cart_count': sum(cart.values()) if cart else 0}

    @app.context_processor
    def inject_store():
        from .utils import pagination_query
        return {
            'store_phone': app.config.get('STORE_PHONE'),
            'store_vk_url': app.config.get('STORE_VK_URL'),
            'store_lat': app.config.get('STORE_LAT'),
            'store_lon': app.config.get('STORE_LON'),
            'store_email': app.config.get('STORE_EMAIL'),
            'order_status_choices': Order.status_choices(),
            'pagination_query': pagination_query,
        }

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(orders_bp)
    app.register_blueprint(ai_bp, url_prefix='/ai')
    if account_bp is not None:
        app.register_blueprint(account_bp)

    register_error_handlers(app)

    with app.app_context():
        db.create_all()
        _ensure_schema_compatibility(app)

    @app.cli.command('init-db')
    def init_db_command():
        with app.app_context():
            db.create_all()
            _ensure_schema_compatibility(app)

            if Category.query.count() == 0:
                cat_tools = Category(name='Инструменты', slug='tools')
                cat_plumbing = Category(name='Сантехника', slug='plumbing')
                cat_electric = Category(name='Электрика', slug='electric')
                db.session.add_all([cat_tools, cat_plumbing, cat_electric])
                db.session.commit()
                app.logger.info('Созданы стартовые категории каталога.')

            if Product.query.count() == 0:
                cat_tools = Category.query.filter_by(slug='tools').first()
                cat_plumbing = Category.query.filter_by(slug='plumbing').first()
                cat_electric = Category.query.filter_by(slug='electric').first()
                products = [
                    Product(name='Молоток строительный', slug='molotok-stroitelnyj', description='Надёжный молоток для строительных и домашних работ.', price=Decimal('450.00'), stock=20, category=cat_tools, image_url=None),
                    Product(name='Отвёртка крестовая', slug='otvertka-krestovaya', description='Популярный размер PH2, удобная ручка.', price=Decimal('150.00'), stock=50, category=cat_tools, image_url=None),
                    Product(name='Смеситель для раковины', slug='smesitel-dlya-rakoviny', description='Хромированный смеситель, классический дизайн.', price=Decimal('3200.00'), stock=10, category=cat_plumbing, image_url=None),
                    Product(name='Лампа светодиодная E27 10W', slug='led-lampa-e27-10w', description='Экономичная лампа тёплого света.', price=Decimal('120.00'), stock=100, category=cat_electric, image_url=None),
                ]
                db.session.add_all(products)
                db.session.commit()
                app.logger.info('Созданы стартовые товары каталога.')

            if User.query.filter_by(username='admin').first() is None:
                admin = User(username='admin', is_admin=True, role='admin')
                admin.set_password('admin')
                db.session.add(admin)
                db.session.commit()
                app.logger.info('Создан демонстрационный администратор admin.')

            if PromoCode.query.count() == 0:
                promo = PromoCode(code='SALE10', description='Демонстрационная скидка 10%', discount_type='percent', discount_value=Decimal('10.00'), min_order_amount=Decimal('0.00'), is_active=True)
                db.session.add(promo)
                db.session.commit()
                app.logger.info('Создан демонстрационный промокод SALE10.')

            app.logger.info('База данных инициализирована / обновлена командой init-db.')
            print('✅ База данных инициализирована / обновлена!')

    app.logger.info('Приложение hardware_store инициализировано.')
    return app
