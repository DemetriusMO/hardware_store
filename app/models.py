from datetime import datetime
from decimal import Decimal

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

GUEST_CHECKOUT_USERNAME = '__guest_checkout__'


class User(db.Model, UserMixin):
    VALID_ROLES = {'user', 'manager', 'admin'}

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    role = db.Column(db.String(32), nullable=False, default='user')
    full_name = db.Column(db.String(200), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    default_address = db.Column(db.Text, nullable=True)

    orders = db.relationship('Order', backref='user', lazy=True)
    reviews = db.relationship('ProductReview', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def normalized_role(self) -> str:
        role = (self.role or 'user').strip().lower()
        if role in self.VALID_ROLES:
            return role
        return 'admin' if self.is_admin else 'user'

    def has_role(self, *roles: str) -> bool:
        normalized_roles = {str(role).strip().lower() for role in roles if role}
        if self.is_admin:
            return True
        return self.normalized_role in normalized_roles

    @property
    def display_name(self) -> str:
        return (self.full_name or '').strip() or self.username

    @property
    def has_profile_data(self) -> bool:
        return any([
            (self.full_name or '').strip(),
            (self.phone or '').strip(),
            (self.default_address or '').strip(),
            (self.email or '').strip(),
        ])

    @property
    def is_staff(self) -> bool:
        return self.has_role('manager', 'admin')

    @property
    def is_superadmin(self) -> bool:
        return self.has_role('admin')


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False)

    products = db.relationship('Product', backref='category', lazy=True)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    stock = db.Column(db.Integer, default=0)
    image_url = db.Column(db.String(500), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)

    reviews = db.relationship(
        'ProductReview',
        backref='product',
        lazy=True,
        cascade='all, delete-orphan',
        order_by='desc(ProductReview.created_at), desc(ProductReview.id)',
    )


    @property
    def display_image_url(self) -> str:
        return (self.image_url or '').strip() or '/static/images/product-placeholder.svg'

    @property
    def short_description(self) -> str:
        text = (self.description or '').strip()
        if not text:
            return 'Описание пока не добавлено.'
        return text[:110] + ('…' if len(text) > 110 else '')

    @property
    def stock_label(self) -> str:
        stock = int(self.stock or 0)
        if stock <= 0:
            return 'Нет в наличии'
        if stock <= 3:
            return f'Осталось мало: {stock} шт.'
        return f'В наличии: {stock} шт.'

    @property
    def approved_reviews(self):
        return [review for review in self.reviews if review.is_approved]

    @property
    def reviews_count(self) -> int:
        return len(self.approved_reviews)

    @property
    def average_rating(self) -> Decimal:
        approved = self.approved_reviews
        if not approved:
            return Decimal('0.0')
        total = sum((Decimal(review.rating) for review in approved), Decimal('0.0'))
        return (total / Decimal(len(approved))).quantize(Decimal('0.1'))

    @property
    def rating_percent(self) -> int:
        return int((float(self.average_rating) / 5.0) * 100) if self.reviews_count else 0


class ProductReview(db.Model):
    __tablename__ = 'product_review'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(200), nullable=True)
    body = db.Column(db.Text, nullable=True)
    is_approved = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('product_id', 'user_id', name='uq_product_review_product_user'),
    )

    @property
    def stars(self) -> str:
        filled = '★' * max(min(int(self.rating or 0), 5), 0)
        empty = '☆' * (5 - len(filled))
        return filled + empty

    @property
    def author_name(self) -> str:
        return self.user.display_name if self.user else 'Покупатель'


class PromoCode(db.Model):
    __tablename__ = 'promo_code'

    DISCOUNT_TYPES = {
        'percent': 'Процентная скидка',
        'fixed': 'Фиксированная скидка',
    }

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)
    discount_type = db.Column(db.String(16), nullable=False, default='percent')
    discount_value = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal('0.00'))
    min_order_amount = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal('0.00'))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    starts_at = db.Column(db.DateTime, nullable=True)
    ends_at = db.Column(db.DateTime, nullable=True)
    usage_limit = db.Column(db.Integer, nullable=True)
    used_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    @property
    def normalized_code(self) -> str:
        return (self.code or '').strip().upper()

    @property
    def discount_type_label(self) -> str:
        return self.DISCOUNT_TYPES.get(self.discount_type, self.discount_type or '—')

    @property
    def is_limited(self) -> bool:
        return self.usage_limit is not None and self.usage_limit > 0

    @property
    def remaining_uses(self) -> int | None:
        if not self.is_limited:
            return None
        return max(int(self.usage_limit or 0) - int(self.used_count or 0), 0)

    def availability_error(self, order_total: Decimal | None = None, now: datetime | None = None) -> str | None:
        now = now or datetime.utcnow()
        total = Decimal(order_total or '0.00')

        if not self.is_active:
            return 'Промокод отключён.'
        if self.starts_at and now < self.starts_at:
            return 'Промокод ещё не начал действовать.'
        if self.ends_at and now > self.ends_at:
            return 'Срок действия промокода истёк.'
        if self.is_limited and int(self.used_count or 0) >= int(self.usage_limit or 0):
            return 'Лимит использований промокода исчерпан.'
        if total < Decimal(self.min_order_amount or '0.00'):
            return f'Промокод действует от суммы заказа {Decimal(self.min_order_amount or 0):.2f} ₽.'
        return None

    def calculate_discount(self, order_total: Decimal) -> Decimal:
        total = Decimal(order_total or '0.00')
        if total <= 0:
            return Decimal('0.00')

        value = Decimal(self.discount_value or '0.00')
        if self.discount_type == 'percent':
            discount = total * value / Decimal('100')
        else:
            discount = value

        if discount < 0:
            return Decimal('0.00')
        if discount > total:
            return total
        return discount.quantize(Decimal('0.01'))


class Order(db.Model):
    STATUS_META = {
        'new': {'label': 'Новый', 'badge': 'status-new'},
        'confirmed': {'label': 'Подтверждён', 'badge': 'status-confirmed'},
        'processing': {'label': 'В обработке', 'badge': 'status-processing'},
        'shipped': {'label': 'Передан в доставку', 'badge': 'status-shipped'},
        'done': {'label': 'Выполнен', 'badge': 'status-done'},
        'canceled': {'label': 'Отменён', 'badge': 'status-canceled'},
    }

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(32), default='new')

    customer_name = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(255), nullable=True)
    address = db.Column(db.Text, nullable=True)
    promo_code = db.Column(db.String(64), nullable=True)
    discount_amount = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal('0.00'))

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')
    status_history = db.relationship(
        'OrderStatusHistory',
        backref='order',
        lazy=True,
        cascade='all, delete-orphan',
        order_by='desc(OrderStatusHistory.created_at), desc(OrderStatusHistory.id)',
    )

    @classmethod
    def status_choices(cls):
        return [(key, meta['label']) for key, meta in cls.STATUS_META.items()]

    @property
    def normalized_status(self) -> str:
        status = (self.status or 'new').strip().lower()
        return status if status in self.STATUS_META else 'new'

    @property
    def status_label(self) -> str:
        return self.STATUS_META.get(self.normalized_status, self.STATUS_META['new'])['label']

    @property
    def status_badge_class(self) -> str:
        return self.STATUS_META.get(self.normalized_status, self.STATUS_META['new'])['badge']

    @property
    def is_guest_checkout(self) -> bool:
        return bool(self.user and getattr(self.user, 'username', None) == GUEST_CHECKOUT_USERNAME)

    @property
    def display_number(self) -> str:
        year = self.created_at.year if self.created_at else datetime.utcnow().year
        return f'ORD-{year}-{self.id:05d}'

    @property
    def can_customer_cancel(self) -> bool:
        return self.normalized_status in {'new', 'confirmed'}

    def subtotal_amount(self):
        return sum((Decimal(it.price) * it.quantity for it in self.items), Decimal('0.00'))

    def total_amount(self):
        subtotal = self.subtotal_amount()
        discount = Decimal(self.discount_amount or '0.00')
        total = subtotal - discount
        return total if total > Decimal('0.00') else Decimal('0.00')


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, nullable=False)
    product_name = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    quantity = db.Column(db.Integer, nullable=False, default=1)


class OrderStatusHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False, index=True)
    old_status = db.Column(db.String(32), nullable=True)
    new_status = db.Column(db.String(32), nullable=False)
    comment = db.Column(db.Text, nullable=True)
    changed_by_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    changed_by = db.relationship('User', backref='status_history_entries', foreign_keys=[changed_by_user_id])

    @property
    def old_status_label(self) -> str:
        if not self.old_status:
            return '—'
        return Order.STATUS_META.get(self.old_status, {'label': self.old_status})['label']

    @property
    def new_status_label(self) -> str:
        return Order.STATUS_META.get(self.new_status, {'label': self.new_status})['label']

    @property
    def actor_name(self) -> str:
        return self.changed_by.display_name if self.changed_by else 'Система'


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='notifications')


class News(db.Model):
    __tablename__ = 'news'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_published = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CallbackRequest(db.Model):
    __tablename__ = 'callback_request'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(50), nullable=False)
    preferred_time = db.Column(db.String(120), nullable=True)
    comment = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(30), default='new')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
