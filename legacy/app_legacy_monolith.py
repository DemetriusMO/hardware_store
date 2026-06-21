import os
import csv
import time
from io import StringIO
from decimal import Decimal
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, redirect, url_for,
    request, session, flash, abort, Response
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user, UserMixin
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import or_, func

# -----------------------------
# НАСТРОЙКА ПРИЛОЖЕНИЯ
# -----------------------------

app = Flask(__name__)
app.config['SECRET_KEY'] = 'change_this_secret_key'

# SQLite база в файле db.sqlite3
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///db.sqlite3'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Папка для загрузки изображений товаров
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

db = SQLAlchemy(app)

# -----------------------------
# АВТОРИЗАЦИЯ (Flask-Login)
# -----------------------------

login_manager = LoginManager(app)
login_manager.login_view = "login"  # куда редиректить неавторизованных


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def admin_required(f):
    """Декоратор для маршрутов только для администратора"""
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


@app.context_processor
def inject_cart_count():
    """Счётчик товаров в корзине для шапки сайта (UI/UX)."""
    cart = session.get("cart", {})
    count = sum(cart.values()) if cart else 0
    return {"cart_count": count}


def save_uploaded_image(file_storage):
    """
    Сохраняет изображение в static/uploads и возвращает путь вида /static/uploads/xxx.jpg
    Делает имя уникальным, чтобы не перезаписывать файлы с одинаковыми именами.
    """
    if not file_storage or not file_storage.filename:
        return None

    if not allowed_file(file_storage.filename):
        return None

    original_name = secure_filename(file_storage.filename)
    name, ext = os.path.splitext(original_name)
    unique_name = f"{name}_{int(time.time())}{ext}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
    file_storage.save(file_path)
    return f"/static/uploads/{unique_name}"


# -----------------------------
# МОДЕЛИ БД
# -----------------------------

class User(db.Model, UserMixin):
    """Пользователь сайта"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

    # Контакты по умолчанию (для автоподстановки при оформлении заказа)
    default_phone = db.Column(db.String(50), nullable=True)
    default_address = db.Column(db.String(300), nullable=True)

    orders = db.relationship("Order", backref="user", lazy=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    """Категория товаров (инструменты, сантехника и т.д.)"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    slug = db.Column(db.String(120), nullable=False, unique=True)

    products = db.relationship("Product", backref="category", lazy=True)

    def __repr__(self):
        return f"<Category {self.name}>"


class Product(db.Model):
    """Товар хоз.магазина"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    stock = db.Column(db.Integer, nullable=False, default=0)
    image_url = db.Column(db.String(300), nullable=True)  # путь к файлу в static

    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)

    def __repr__(self):
        return f"<Product {self.name}>"


class Order(db.Model):
    """Заказ покупателя"""
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(50), nullable=False)
    address = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default="new")  # new, processing, done

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    items = db.relationship("OrderItem", backref="order", lazy=True)

    def total_amount(self):
        return sum(item.total_price for item in self.items)


class OrderItem(db.Model):
    """Позиция в заказе"""
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)

    # Для отчётов и нормальных связей (топ товаров и т.п.)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=True)
    product = db.relationship("Product", lazy=True)

    product_name = db.Column(db.String(200), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)

    @property
    def total_price(self):
        return self.price * self.quantity


# -----------------------------
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# -----------------------------

def get_cart():
    """Получить корзину из сессии (dict: product_id -> quantity)."""
    return session.get("cart", {})


def save_cart(cart):
    """Сохранить корзину в сессии."""
    session["cart"] = cart
    session.modified = True


def cart_items_with_products():
    """Вернуть список словарей с товарами и количеством в корзине."""
    cart = get_cart()
    items = []
    total = Decimal("0.00")

    if not cart:
        return items, total

    product_ids = [int(pid) for pid in cart.keys()]
    products = Product.query.filter(Product.id.in_(product_ids)).all()
    product_map = {p.id: p for p in products}

    for pid_str, qty in cart.items():
        pid = int(pid_str)
        product = product_map.get(pid)
        if not product:
            continue
        item_total = product.price * qty
        total += item_total
        items.append(
            {
                "product": product,
                "quantity": qty,
                "item_total": item_total,
            }
        )
    return items, total


# -----------------------------
# МАРШРУТЫ: ОБЩИЕ СТРАНИЦЫ
# -----------------------------

@app.route("/")
def index():
    """Главная страница."""
    categories = Category.query.all()
    featured_products = Product.query.order_by(Product.id.desc()).limit(6).all()
    return render_template("index.html",
                           categories=categories,
                           featured_products=featured_products)


@app.route("/catalog/")
@app.route("/catalog/<string:category_slug>/")
def catalog(category_slug=None):
    """Каталог товаров с поиском, фильтром по цене, сортировкой и пагинацией."""
    categories = Category.query.all()
    current_category = None

    # Базовый запрос
    query = Product.query

    # Фильтр по категории из URL
    if category_slug:
        current_category = Category.query.filter_by(slug=category_slug).first_or_404()
        query = query.filter_by(category=current_category)

    # Поиск по названию + описанию
    search_q = request.args.get("q", "").strip()
    if search_q:
        query = query.filter(
            or_(
                Product.name.ilike(f"%{search_q}%"),
                Product.description.ilike(f"%{search_q}%")
            )
        )

    # Фильтр по цене
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()

    if min_price:
        try:
            value = Decimal(min_price)
            query = query.filter(Product.price >= value)
        except:
            pass

    if max_price:
        try:
            value = Decimal(max_price)
            query = query.filter(Product.price <= value)
        except:
            pass

    # Сортировка
    sort = request.args.get("sort", "new")  # new, price_asc, price_desc, name_asc, name_desc
    if sort == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Product.price.desc())
    elif sort == "name_asc":
        query = query.order_by(Product.name.asc())
    elif sort == "name_desc":
        query = query.order_by(Product.name.desc())
    else:
        query = query.order_by(Product.id.desc())

    # Пагинация (простая)
    page_raw = request.args.get("page", "1")
    try:
        page = max(1, int(page_raw))
    except:
        page = 1

    per_page = 12
    total = query.count()
    pages = (total + per_page - 1) // per_page if total else 1

    products = query.offset((page - 1) * per_page).limit(per_page).all()

    return render_template(
        "catalog.html",
        categories=categories,
        products=products,
        current_category=current_category,
        search_q=search_q,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
        page=page,
        pages=pages,
        total=total,
    )


@app.route("/product/<string:slug>/")
def product_detail(slug):
    """Страница отдельного товара."""
    product = Product.query.filter_by(slug=slug).first_or_404()
    return render_template("product_detail.html", product=product)


# -----------------------------
# МАРШРУТЫ: КОРЗИНА
# -----------------------------

@app.route("/cart/")
def cart_view():
    """Просмотр корзины."""
    items, total = cart_items_with_products()
    return render_template("cart.html", items=items, total=total)


@app.route("/add_to_cart/<int:product_id>/")
def add_to_cart(product_id):
    """Добавить товар в корзину."""
    product = Product.query.get_or_404(product_id)
    cart = get_cart()
    cart[str(product.id)] = cart.get(str(product.id), 0) + 1
    save_cart(cart)
    flash(f'Товар "{product.name}" добавлен в корзину', "success")
    return redirect(request.referrer or url_for("catalog"))


@app.route("/remove_from_cart/<int:product_id>/")
def remove_from_cart(product_id):
    """Убрать товар из корзины полностью."""
    cart = get_cart()
    pid = str(product_id)
    if pid in cart:
        cart.pop(pid)
        save_cart(cart)
        flash("Товар удалён из корзины", "info")
    return redirect(url_for("cart_view"))


@app.route("/update_cart/<int:product_id>/", methods=["POST"])
def update_cart(product_id):
    """Изменить количество товара в корзине."""
    cart = get_cart()
    pid = str(product_id)
    try:
        quantity = int(request.form.get("quantity", 1))
    except ValueError:
        quantity = 1

    if quantity <= 0:
        cart.pop(pid, None)
    else:
        cart[pid] = quantity
    save_cart(cart)
    flash("Корзина обновлена", "success")
    return redirect(url_for("cart_view"))


@app.route("/cart/inc/<int:product_id>/")
def cart_inc(product_id):
    """UI/UX: увеличить количество товара в корзине на 1."""
    product = Product.query.get_or_404(product_id)
    cart = get_cart()
    cart[str(product.id)] = cart.get(str(product.id), 0) + 1
    save_cart(cart)
    return redirect(url_for("cart_view"))


@app.route("/cart/dec/<int:product_id>/")
def cart_dec(product_id):
    """UI/UX: уменьшить количество товара в корзине на 1."""
    Product.query.get_or_404(product_id)
    cart = get_cart()
    pid = str(product_id)
    if pid in cart:
        cart[pid] -= 1
        if cart[pid] <= 0:
            cart.pop(pid, None)
        save_cart(cart)
    return redirect(url_for("cart_view"))


# -----------------------------
# МАРШРУТЫ: ОФОРМЛЕНИЕ ЗАКАЗА
# -----------------------------

@app.route("/checkout/", methods=["GET", "POST"])
def checkout():
    """Оформление заказа."""
    items, total = cart_items_with_products()
    if not items:
        flash("Корзина пуста. Добавьте товары перед оформлением заказа.", "warning")
        return redirect(url_for("catalog"))

    default_name = current_user.username if current_user.is_authenticated else ""
    default_phone = current_user.default_phone if current_user.is_authenticated else ""
    default_address = current_user.default_address if current_user.is_authenticated else ""

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()

        if not name or not phone or not address:
            flash("Пожалуйста, заполните все поля формы.", "danger")
            return render_template(
                "checkout.html",
                items=items,
                total=total,
                default_name=default_name,
                default_phone=default_phone,
                default_address=default_address
            )

        order = Order(
            customer_name=name,
            phone=phone,
            address=address,
            user=current_user if current_user.is_authenticated else None
        )
        db.session.add(order)
        db.session.flush()  # получить id

        # создать позиции заказа
        for item in items:
            product = item["product"]
            quantity = item["quantity"]
            order_item = OrderItem(
                order=order,
                product_id=product.id,          # важно для отчётов
                product_name=product.name,
                quantity=quantity,
                price=product.price
            )
            db.session.add(order_item)

        db.session.commit()

        # очистить корзину
        save_cart({})
        return redirect(url_for("checkout_success", order_id=order.id))

    return render_template(
        "checkout.html",
        items=items,
        total=total,
        default_name=default_name,
        default_phone=default_phone,
        default_address=default_address
    )


@app.route("/checkout/success/<int:order_id>/")
def checkout_success(order_id):
    """Страница успешного оформления заказа."""
    order = Order.query.get_or_404(order_id)
    return render_template("checkout_success.html", order=order)


# -----------------------------
# МАРШРУТЫ: АВТОРИЗАЦИЯ / ЛИЧНЫЙ КАБИНЕТ
# -----------------------------

@app.route("/register/", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        password2 = request.form.get("password2", "").strip()

        if not username or not password:
            flash("Заполните все поля.", "danger")
            return render_template("register.html")

        if password != password2:
            flash("Пароли не совпадают.", "danger")
            return render_template("register.html")

        if User.query.filter_by(username=username).first():
            flash("Пользователь с таким логином уже существует.", "danger")
            return render_template("register.html")

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Регистрация успешна. Теперь можно войти.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login/", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash("Вы успешно вошли.", "success")
            next_page = request.args.get("next")
            return redirect(next_page or url_for("index"))
        else:
            flash("Неверный логин или пароль.", "danger")

    return render_template("login.html")


@app.route("/logout/")
@login_required
def logout():
    logout_user()
    flash("Вы вышли из системы.", "info")
    return redirect(url_for("index"))


@app.route("/profile/")
@login_required
def profile():
    """Личный кабинет: список заказов пользователя."""
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template("profile.html", orders=orders)


@app.route("/profile/order/<int:order_id>/")
@login_required
def profile_order_detail(order_id):
    """Личный кабинет: детали заказа."""
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return render_template("profile_order_detail.html", order=order)


@app.route("/profile/settings/", methods=["GET", "POST"])
@login_required
def profile_settings():
    """Личный кабинет: настройки (контакты по умолчанию + смена пароля)."""
    if request.method == "POST":
        default_phone = request.form.get("default_phone", "").strip()
        default_address = request.form.get("default_address", "").strip()

        current_user.default_phone = default_phone or None
        current_user.default_address = default_address or None

        # смена пароля (опционально)
        old_pw = request.form.get("old_password", "").strip()
        new_pw = request.form.get("new_password", "").strip()
        new_pw2 = request.form.get("new_password2", "").strip()

        if old_pw or new_pw or new_pw2:
            if not current_user.check_password(old_pw):
                flash("Старый пароль неверный.", "danger")
                return redirect(url_for("profile_settings"))
            if not new_pw or new_pw != new_pw2:
                flash("Новый пароль не задан или не совпадает.", "danger")
                return redirect(url_for("profile_settings"))
            current_user.set_password(new_pw)

        db.session.commit()
        flash("Настройки профиля сохранены.", "success")
        return redirect(url_for("profile_settings"))

    return render_template("profile_settings.html")


# -----------------------------
# МАРШРУТЫ: АДМИН-ПАНЕЛЬ
# -----------------------------

@app.route("/admin/")
@admin_required
def admin_dashboard():
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_users = User.query.count()
    return render_template(
        "admin_dashboard.html",
        total_products=total_products,
        total_orders=total_orders,
        total_users=total_users
    )


@app.route("/admin/products/")
@admin_required
def admin_products():
    products = Product.query.order_by(Product.id.desc()).all()
    categories = Category.query.all()
    return render_template("admin_products.html", products=products, categories=categories)


@app.route("/admin/products/new/", methods=["POST"])
@admin_required
def admin_product_create():
    name = request.form.get("name", "").strip()
    slug = request.form.get("slug", "").strip()
    description = request.form.get("description", "").strip()
    price = request.form.get("price", "0").strip()
    stock = request.form.get("stock", "0").strip()
    category_id = request.form.get("category_id")

    if not name or not slug or not price or not category_id:
        flash("Заполните обязательные поля (название, slug, цена, категория).", "danger")
        return redirect(url_for("admin_products"))

    try:
        price_value = Decimal(price)
        stock_value = int(stock)
    except:
        flash("Некорректный формат цены или количества.", "danger")
        return redirect(url_for("admin_products"))

    if Product.query.filter_by(slug=slug).first():
        flash("Товар с таким slug уже существует.", "danger")
        return redirect(url_for("admin_products"))

    product = Product(
        name=name,
        slug=slug,
        description=description,
        price=price_value,
        stock=stock_value,
        category_id=int(category_id)
    )

    # Загрузка файла
    image_path = save_uploaded_image(request.files.get("image"))
    if image_path:
        product.image_url = image_path

    db.session.add(product)
    db.session.commit()
    flash("Товар добавлен.", "success")
    return redirect(url_for("admin_products"))


@app.route("/admin/products/edit/<int:product_id>/", methods=["GET", "POST"])
@admin_required
def admin_product_edit(product_id):
    """Редактирование товара (включая замену картинки)."""
    product = Product.query.get_or_404(product_id)
    categories = Category.query.all()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        slug = request.form.get("slug", "").strip()
        description = request.form.get("description", "").strip()
        category_id = request.form.get("category_id")

        if not name or not slug or not category_id:
            flash("Название, slug и категория обязательны.", "danger")
            return redirect(url_for("admin_product_edit", product_id=product.id))

        # slug должен быть уникальным
        existing = Product.query.filter(Product.slug == slug, Product.id != product.id).first()
        if existing:
            flash("Другой товар уже использует этот slug.", "danger")
            return redirect(url_for("admin_product_edit", product_id=product.id))

        product.name = name
        product.slug = slug
        product.description = description
        product.category_id = int(category_id)

        try:
            product.price = Decimal(request.form.get("price", "0").strip())
            product.stock = int(request.form.get("stock", "0").strip())
        except:
            flash("Некорректная цена или количество.", "danger")
            return redirect(url_for("admin_product_edit", product_id=product.id))

        image_path = save_uploaded_image(request.files.get("image"))
        if image_path:
            product.image_url = image_path

        db.session.commit()
        flash("Товар обновлён.", "success")
        return redirect(url_for("admin_products"))

    return render_template("admin_product_edit.html", product=product, categories=categories)


@app.route("/admin/products/delete/<int:product_id>/")
@admin_required
def admin_product_delete(product_id):
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    flash("Товар удалён.", "info")
    return redirect(url_for("admin_products"))


@app.route("/admin/orders/")
@admin_required
def admin_orders():
    """Список заказов + фильтр по статусу и датам."""
    q = Order.query

    status = request.args.get("status", "").strip()
    if status in ("new", "processing", "done"):
        q = q.filter(Order.status == status)

    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    # date_from/date_to ожидаем YYYY-MM-DD
    if date_from:
        try:
            dt = datetime.strptime(date_from, "%Y-%m-%d")
            q = q.filter(Order.created_at >= dt)
        except:
            pass

    if date_to:
        try:
            dt = datetime.strptime(date_to, "%Y-%m-%d")
            # до конца дня
            q = q.filter(Order.created_at <= dt.replace(hour=23, minute=59, second=59))
        except:
            pass

    orders = q.order_by(Order.created_at.desc()).all()

    return render_template(
        "admin_orders.html",
        orders=orders,
        status=status,
        date_from=date_from,
        date_to=date_to
    )


@app.route("/admin/orders/<int:order_id>/status/", methods=["POST"])
@admin_required
def admin_order_status(order_id):
    order = Order.query.get_or_404(order_id)
    status = request.form.get("status", "new")
    if status not in ("new", "processing", "done"):
        status = "new"
    order.status = status
    db.session.commit()
    flash("Статус заказа обновлён.", "success")
    return redirect(url_for("admin_orders"))


@app.route("/admin/reports/")
@admin_required
def admin_reports():
    """Отчёты: выручка, заказы по статусам, топ товаров, низкий остаток."""
    orders = Order.query.all()
    total_revenue = Decimal("0.00")
    status_counts = {"new": 0, "processing": 0, "done": 0}

    for o in orders:
        total_revenue += o.total_amount()
        if o.status in status_counts:
            status_counts[o.status] += 1

    # Топ продаваемых товаров (по сумме quantity)
    top_rows = (
        db.session.query(
            Product.name,
            func.sum(OrderItem.quantity).label("qty")
        )
        .join(OrderItem, OrderItem.product_id == Product.id)
        .group_by(Product.id)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(10)
        .all()
    )

    # Низкий остаток (≤ 5)
    low_stock = Product.query.filter(Product.stock <= 5).order_by(Product.stock.asc()).all()

    return render_template(
        "admin_reports.html",
        total_revenue=total_revenue,
        orders_count=len(orders),
        status_counts=status_counts,
        top_rows=top_rows,
        low_stock=low_stock,
    )


@app.route("/admin/reports/export.csv")
@admin_required
def admin_reports_export_csv():
    """Экспорт простого отчёта по заказам в CSV."""
    output = StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow(["OrderID", "CreatedAt", "Customer", "Phone", "Total", "Status"])

    orders = Order.query.order_by(Order.created_at.desc()).all()
    for o in orders:
        writer.writerow([o.id, o.created_at.isoformat(sep=" "), o.customer_name, o.phone, str(o.total_amount()), o.status])

    resp = Response(output.getvalue(), mimetype="text/csv; charset=utf-8")
    resp.headers["Content-Disposition"] = "attachment; filename=orders_report.csv"
    return resp


# -----------------------------
# ИНИЦИАЛИЗАЦИЯ БАЗЫ / ДАННЫХ
# -----------------------------

@app.cli.command("init-db")
def init_db_command():
    """
    Команда для инициализации БД:
    python -m flask --app app.py init-db
    """
    db.drop_all()
    db.create_all()

    # Создаём категории
    cat_tools = Category(name="Инструменты", slug="tools")
    cat_plumbing = Category(name="Сантехника", slug="plumbing")
    cat_electric = Category(name="Электрика", slug="electric")
    db.session.add_all([cat_tools, cat_plumbing, cat_electric])
    db.session.flush()

    # Пример товаров (картинки можно добавить/заменить через админку)
    products = [
        Product(
            name="Молоток строительный",
            slug="molotok-stroitelnyj",
            description="Надёжный молоток для строительных и домашних работ.",
            price=Decimal("450.00"),
            stock=20,
            category=cat_tools,
        ),
        Product(
            name="Отвёртка крестовая",
            slug="otvertka-krestovaya",
            description="Популярный размер PH2, удобная ручка.",
            price=Decimal("150.00"),
            stock=50,
            category=cat_tools,
        ),
        Product(
            name="Смеситель для раковины",
            slug="smesitel-dlya-rakoviny",
            description="Хромированный смеситель, классический дизайн.",
            price=Decimal("3200.00"),
            stock=10,
            category=cat_plumbing,
        ),
        Product(
            name="Лампа светодиодная E27 10W",
            slug="led-lampa-e27-10w",
            description="Экономичная лампа тёплого света.",
            price=Decimal("120.00"),
            stock=100,
            category=cat_electric,
        ),
    ]
    db.session.add_all(products)

    # Создаём администратора
    admin = User(username="admin", is_admin=True)
    admin.set_password("admin")  # логин/пароль: admin / admin
    db.session.add(admin)

    db.session.commit()
    print("База данных инициализирована! Админ: admin / admin")


if __name__ == "__main__":
    app.run(debug=True)

