from datetime import datetime, timedelta
from decimal import Decimal
import json
import re

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import String, cast, func, or_
from sqlalchemy.exc import IntegrityError

from . import admin_bp
from ...extensions import db
from ...models import CallbackRequest, Category, News, Order, OrderItem, Product, ProductReview, PromoCode, User
from ...services.email_service import send_email_message
from ...services.notification_service import create_notification, notify_user_about_status_change
from ...services.order_service import add_order_status_history, reserve_order_stock_again, restore_order_stock
from ...utils import delete_uploaded_image, save_uploaded_image, staff_required
from ...validation import (
    ValidationError,
    normalize_status,
    parse_decimal,
    parse_int,
    validate_category_name,
    validate_news_body,
    validate_news_title,
    validate_optional_text,
    validate_product_name,
    validate_slug,
)


def _safe_page() -> int:
    return max(request.args.get('page', 1, type=int) or 1, 1)


def _parse_date(value: str | None):
    try:
        return datetime.strptime((value or '').strip(), '%Y-%m-%d')
    except Exception:
        return None


PROMO_CODE_RE = re.compile(r'^[A-Z0-9_-]{3,64}$')


def _normalize_promo_code(value: str | None) -> str:
    return (value or '').strip().upper()


def _parse_optional_decimal(value: str | None, field_name: str, default: Decimal = Decimal('0.00')) -> Decimal:
    if not (value or '').strip():
        return default
    return parse_decimal(value, field_name, min_value=Decimal('0.00'))


def _parse_optional_int(value: str | None, field_name: str) -> int | None:
    if not (value or '').strip():
        return None
    return parse_int(value, field_name, min_value=1)


def _parse_promo_datetime(value: str | None, *, end_of_day: bool = False):
    raw = (value or '').strip()
    if not raw:
        return None
    try:
        if 'T' in raw:
            return datetime.strptime(raw, '%Y-%m-%dT%H:%M')
        parsed = datetime.strptime(raw, '%Y-%m-%d')
        if end_of_day:
            return parsed.replace(hour=23, minute=59, second=59)
        return parsed
    except ValueError:
        raise ValidationError('Укажите дату промокода в корректном формате.')


def _parse_promo_form() -> dict:
    code = _normalize_promo_code(request.form.get('code'))
    if not PROMO_CODE_RE.fullmatch(code):
        raise ValidationError('Код промокода должен содержать 3–64 символа: латинские буквы, цифры, дефис или подчёркивание.')

    discount_type = (request.form.get('discount_type') or 'percent').strip().lower()
    if discount_type not in PromoCode.DISCOUNT_TYPES:
        raise ValidationError('Выберите корректный тип скидки.')

    discount_value = parse_decimal(request.form.get('discount_value'), 'Размер скидки', min_value=Decimal('0.01'))
    if discount_type == 'percent' and discount_value > Decimal('100.00'):
        raise ValidationError('Процентная скидка не может быть больше 100%.')

    min_order_amount = _parse_optional_decimal(request.form.get('min_order_amount'), 'Минимальная сумма заказа')
    usage_limit = _parse_optional_int(request.form.get('usage_limit'), 'Лимит использований')
    starts_at = _parse_promo_datetime(request.form.get('starts_at'))
    ends_at = _parse_promo_datetime(request.form.get('ends_at'), end_of_day=True)
    if starts_at and ends_at and starts_at > ends_at:
        raise ValidationError('Дата начала действия не может быть позже даты окончания.')

    return {
        'code': code,
        'description': validate_optional_text(request.form.get('description'), max_len=255) or None,
        'discount_type': discount_type,
        'discount_value': discount_value,
        'min_order_amount': min_order_amount,
        'usage_limit': usage_limit,
        'is_active': bool(request.form.get('is_active')),
        'starts_at': starts_at,
        'ends_at': ends_at,
    }


@admin_bp.route('/')
@login_required
@staff_required
def dashboard():
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_users = User.query.count()
    total_news = News.query.count()
    total_callbacks = CallbackRequest.query.count()
    total_promocodes = PromoCode.query.count()
    active_promocodes = PromoCode.query.filter_by(is_active=True).count()
    pending_reviews = ProductReview.query.filter_by(is_approved=False).count()
    done_orders = Order.query.filter_by(status='done').all()
    average_order_value = 0.0
    if done_orders:
        average_order_value = round(sum(float(order.total_amount()) for order in done_orders) / len(done_orders), 2)
    return render_template(
        'admin_dashboard.html',
        total_products=total_products,
        total_orders=total_orders,
        total_users=total_users,
        total_news=total_news,
        total_callbacks=total_callbacks,
        total_promocodes=total_promocodes,
        active_promocodes=active_promocodes,
        pending_reviews=pending_reviews,
        average_order_value=average_order_value,
    )


# ======================================================
# NEWS (CRUD)
# ======================================================
@admin_bp.route('/news/')
@login_required
@staff_required
def news_list():
    items = News.query.order_by(News.created_at.desc()).paginate(
        page=_safe_page(),
        per_page=current_app.config['ADMIN_NEWS_PER_PAGE'],
        error_out=False,
    )
    return render_template('admin_news_list.html', items=items)


@admin_bp.route('/news/create', methods=['GET', 'POST'])
@login_required
@staff_required
def news_create():
    if request.method == 'POST':
        try:
            title = validate_news_title(request.form.get('title'))
            body = validate_news_body(request.form.get('body'))
            is_published = bool(request.form.get('is_published'))
        except ValidationError as exc:
            flash(str(exc), 'danger')
            return render_template('admin_news_form.html', mode='create', item=None)

        n = News(title=title, body=body, is_published=is_published)
        db.session.add(n)
        db.session.commit()
        current_app.logger.info('Сотрудник %s создал новость #%s', current_user.username, n.id)
        flash('Новость добавлена.', 'success')
        return redirect(url_for('admin.news_list'))

    return render_template('admin_news_form.html', mode='create', item=None)


@admin_bp.route('/news/<int:news_id>/edit', methods=['GET', 'POST'])
@login_required
@staff_required
def news_edit(news_id):
    item = News.query.get_or_404(news_id)

    if request.method == 'POST':
        try:
            item.title = validate_news_title(request.form.get('title'))
            item.body = validate_news_body(request.form.get('body'))
            item.is_published = bool(request.form.get('is_published'))
        except ValidationError as exc:
            flash(str(exc), 'danger')
            return render_template('admin_news_form.html', mode='edit', item=item)

        db.session.commit()
        current_app.logger.info('Новость #%s обновлена сотрудником %s', item.id, current_user.username)
        flash('Новость обновлена.', 'success')
        return redirect(url_for('admin.news_list'))

    return render_template('admin_news_form.html', mode='edit', item=item)


@admin_bp.route('/news/<int:news_id>/delete', methods=['POST'])
@login_required
@staff_required
def news_delete(news_id):
    item = News.query.get_or_404(news_id)
    db.session.delete(item)
    db.session.commit()
    current_app.logger.info('Новость #%s удалена.', news_id)
    flash('Новость удалена.', 'success')
    return redirect(url_for('admin.news_list', page=request.args.get('page') or None))


# ======================================================
# CALLBACK REQUESTS
# ======================================================
@admin_bp.route('/callbacks/')
@login_required
@staff_required
def callbacks_list():
    status = (request.args.get('status') or '').strip()
    q = (request.args.get('q') or '').strip()
    date_from = (request.args.get('date_from') or '').strip()
    date_to = (request.args.get('date_to') or '').strip()

    query = CallbackRequest.query.order_by(CallbackRequest.created_at.desc())
    if status:
        query = query.filter(CallbackRequest.status == status)
    if q:
        like = f'%{q}%'
        query = query.filter(
            or_(
                CallbackRequest.phone.ilike(like),
                CallbackRequest.name.ilike(like),
                CallbackRequest.comment.ilike(like),
                CallbackRequest.preferred_time.ilike(like),
            )
        )

    df = _parse_date(date_from)
    dt = _parse_date(date_to)
    if df:
        query = query.filter(CallbackRequest.created_at >= df)
    if dt:
        query = query.filter(CallbackRequest.created_at <= (dt + timedelta(days=1)))

    items = query.paginate(
        page=_safe_page(),
        per_page=current_app.config['ADMIN_CALLBACKS_PER_PAGE'],
        error_out=False,
    )
    return render_template('admin_callbacks.html', items=items, status=status, q=q, date_from=date_from, date_to=date_to)


@admin_bp.route('/callbacks/<int:req_id>/status', methods=['POST'])
@login_required
@staff_required
def callbacks_status(req_id):
    item = CallbackRequest.query.get_or_404(req_id)
    item.status = normalize_status(
        request.form.get('status'),
        allowed=('new', 'processed', 'canceled'),
        default='new',
    )
    db.session.commit()
    current_app.logger.info('Статус заявки #%s обновлён на %s сотрудником %s', item.id, item.status, current_user.username)
    flash('Статус заявки обновлён.', 'success')
    return redirect(
        url_for(
            'admin.callbacks_list',
            status=request.args.get('status') or '',
            q=request.args.get('q') or '',
            date_from=request.args.get('date_from') or '',
            date_to=request.args.get('date_to') or '',
            page=request.args.get('page') or None,
        )
    )


@admin_bp.route('/callbacks/<int:req_id>/delete', methods=['POST'])
@login_required
@staff_required
def callbacks_delete(req_id):
    item = CallbackRequest.query.get_or_404(req_id)
    db.session.delete(item)
    db.session.commit()
    current_app.logger.info('Заявка на обратный звонок #%s удалена сотрудником %s', req_id, current_user.username)
    flash('Заявка удалена.', 'success')
    return redirect(
        url_for(
            'admin.callbacks_list',
            status=request.args.get('status') or '',
            q=request.args.get('q') or '',
            date_from=request.args.get('date_from') or '',
            date_to=request.args.get('date_to') or '',
            page=request.args.get('page') or None,
        )
    )


# ======================================================
# PROMO CODES
# ======================================================
@admin_bp.route('/promocodes/')
@login_required
@staff_required
def promocodes_list():
    q = (request.args.get('q') or '').strip()
    status = (request.args.get('status') or '').strip().lower()

    query = PromoCode.query.order_by(PromoCode.id.desc())
    if q:
        like = f'%{q.upper()}%'
        query = query.filter(or_(PromoCode.code.ilike(like), PromoCode.description.ilike(like)))
    if status == 'active':
        query = query.filter(PromoCode.is_active.is_(True))
    elif status == 'inactive':
        query = query.filter(PromoCode.is_active.is_(False))

    items = query.paginate(
        page=_safe_page(),
        per_page=current_app.config['ADMIN_PROMOCODES_PER_PAGE'],
        error_out=False,
    )
    return render_template('admin_promocodes.html', items=items, q=q, status=status)


@admin_bp.route('/promocodes/create', methods=['GET', 'POST'])
@login_required
@staff_required
def promocode_create():
    if request.method == 'POST':
        try:
            data = _parse_promo_form()
        except ValidationError as exc:
            flash(str(exc), 'danger')
            return render_template('admin_promo_form.html', mode='create', item=None)

        if PromoCode.query.filter_by(code=data['code']).first():
            flash('Промокод с таким кодом уже существует.', 'warning')
            return render_template('admin_promo_form.html', mode='create', item=None)

        item = PromoCode(**data)
        db.session.add(item)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Не удалось сохранить промокод: такой код уже занят.', 'warning')
            return render_template('admin_promo_form.html', mode='create', item=None)

        current_app.logger.info('Сотрудник %s создал промокод %s', current_user.username, item.code)
        flash('Промокод создан.', 'success')
        return redirect(url_for('admin.promocodes_list'))

    return render_template('admin_promo_form.html', mode='create', item=None)


@admin_bp.route('/promocodes/<int:promo_id>/edit', methods=['GET', 'POST'])
@login_required
@staff_required
def promocode_edit(promo_id):
    item = PromoCode.query.get_or_404(promo_id)

    if request.method == 'POST':
        try:
            data = _parse_promo_form()
        except ValidationError as exc:
            flash(str(exc), 'danger')
            return render_template('admin_promo_form.html', mode='edit', item=item)

        existing = PromoCode.query.filter(PromoCode.code == data['code'], PromoCode.id != item.id).first()
        if existing:
            flash('Промокод с таким кодом уже существует.', 'warning')
            return render_template('admin_promo_form.html', mode='edit', item=item)

        for key, value in data.items():
            setattr(item, key, value)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Не удалось обновить промокод: такой код уже занят.', 'warning')
            return render_template('admin_promo_form.html', mode='edit', item=item)

        current_app.logger.info('Сотрудник %s обновил промокод #%s', current_user.username, item.id)
        flash('Промокод обновлён.', 'success')
        return redirect(url_for('admin.promocodes_list', page=request.args.get('page') or None))

    return render_template('admin_promo_form.html', mode='edit', item=item)


@admin_bp.route('/promocodes/<int:promo_id>/toggle', methods=['POST'])
@login_required
@staff_required
def promocode_toggle(promo_id):
    item = PromoCode.query.get_or_404(promo_id)
    item.is_active = not item.is_active
    db.session.commit()
    flash('Статус промокода обновлён.', 'success')
    return redirect(request.referrer or url_for('admin.promocodes_list'))


@admin_bp.route('/promocodes/<int:promo_id>/delete', methods=['POST'])
@login_required
@staff_required
def promocode_delete(promo_id):
    item = PromoCode.query.get_or_404(promo_id)
    db.session.delete(item)
    db.session.commit()
    current_app.logger.info('Сотрудник %s удалил промокод #%s', current_user.username, promo_id)
    flash('Промокод удалён.', 'success')
    return redirect(url_for('admin.promocodes_list', page=request.args.get('page') or None))


# ======================================================
# PRODUCTS
# ======================================================
@admin_bp.route('/products/')
@login_required
@staff_required
def products():
    q = (request.args.get('q') or '').strip()
    category_filter = request.args.get('category_id', type=int)
    stock_filter = (request.args.get('stock_status') or '').strip().lower()
    image_filter = (request.args.get('image_status') or '').strip().lower()

    query = Product.query.join(Category).order_by(Product.id.desc())
    if q:
        like = f'%{q}%'
        query = query.filter(
            or_(
                Product.name.ilike(like),
                Product.slug.ilike(like),
                Product.description.ilike(like),
                Category.name.ilike(like),
            )
        )
    if category_filter:
        query = query.filter(Product.category_id == category_filter)
    if stock_filter == 'in_stock':
        query = query.filter(Product.stock > 0)
    elif stock_filter == 'low_stock':
        query = query.filter(Product.stock.between(1, 3))
    elif stock_filter == 'out_of_stock':
        query = query.filter(Product.stock <= 0)
    if image_filter == 'with_image':
        query = query.filter(Product.image_url.isnot(None), Product.image_url != '')
    elif image_filter == 'without_image':
        query = query.filter(or_(Product.image_url.is_(None), Product.image_url == ''))

    products_paginated = query.paginate(
        page=_safe_page(),
        per_page=current_app.config['ADMIN_PRODUCTS_PER_PAGE'],
        error_out=False,
    )
    categories = Category.query.order_by(Category.name.asc()).all()
    return render_template(
        'admin_products.html',
        products=products_paginated,
        categories=categories,
        q=q,
        category_filter=category_filter,
        stock_filter=stock_filter,
        image_filter=image_filter,
    )


@admin_bp.route('/products/category-create', methods=['POST'])
@login_required
@staff_required
def category_create():
    try:
        name = validate_category_name(request.form.get('cat_name'))
        slug = validate_slug(request.form.get('cat_slug'), field_name='URL-идентификатор категории')
    except ValidationError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('admin.products'))

    if Category.query.filter_by(slug=slug).first():
        flash('Категория с таким идентификатором уже существует.', 'warning')
        return redirect(url_for('admin.products'))

    c = Category(name=name, slug=slug)
    db.session.add(c)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash('Не удалось добавить категорию: идентификатор уже занят.', 'warning')
        return redirect(url_for('admin.products'))

    current_app.logger.info('Сотрудник %s добавил категорию %s (%s)', current_user.username, name, slug)
    flash('Категория добавлена.', 'success')
    return redirect(url_for('admin.products'))


@admin_bp.route('/products/create', methods=['POST'])
@login_required
@staff_required
def product_create():
    try:
        name = validate_product_name(request.form.get('name'))
        slug = validate_slug(request.form.get('slug'), field_name='URL-идентификатор товара')
        category_id = parse_int(request.form.get('category_id'), 'Категория', min_value=1)
        description = validate_optional_text(request.form.get('description'), max_len=5000)
        price = parse_decimal(request.form.get('price'), 'Цена', min_value=Decimal('0.00'))
        stock = parse_int(request.form.get('stock'), 'Остаток', min_value=0)
    except ValidationError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('admin.products'))

    if not db.session.get(Category, category_id):
        flash('Выберите существующую категорию.', 'danger')
        return redirect(url_for('admin.products'))

    if Product.query.filter_by(slug=slug).first():
        flash('Товар с таким URL-идентификатором уже существует.', 'warning')
        return redirect(url_for('admin.products'))

    try:
        image_url = save_uploaded_image(
            request.files.get('image'),
            current_app.config['UPLOAD_FOLDER'],
            current_app.config['ALLOWED_IMAGE_EXT'],
            current_app.config['MAX_IMAGE_SIZE'],
            current_app.config.get('IMAGE_MAX_DIMENSION', 1400),
        )
    except ValidationError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('admin.products'))

    p = Product(
        name=name,
        slug=slug,
        category_id=category_id,
        description=description,
        price=price,
        stock=stock,
        image_url=image_url,
    )
    db.session.add(p)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if image_url:
            delete_uploaded_image(image_url, current_app.config['UPLOAD_FOLDER'])
        flash('Не удалось добавить товар: URL-идентификатор уже занят.', 'warning')
        return redirect(url_for('admin.products'))

    current_app.logger.info('Сотрудник %s добавил товар #%s (%s)', current_user.username, p.id, p.slug)
    flash('Товар добавлен.', 'success')
    return redirect(url_for('admin.products'))


@admin_bp.route('/products/<int:product_id>/edit', methods=['GET', 'POST'])
@login_required
@staff_required
def product_edit(product_id):
    product = Product.query.get_or_404(product_id)
    categories = Category.query.order_by(Category.name.asc()).all()

    if request.method == 'POST':
        try:
            name = validate_product_name(request.form.get('name'))
            slug = validate_slug(request.form.get('slug'), field_name='URL-идентификатор товара')
            category_id = parse_int(request.form.get('category_id'), 'Категория', min_value=1)
            description = validate_optional_text(request.form.get('description'), max_len=5000)
            price = parse_decimal(request.form.get('price'), 'Цена', min_value=Decimal('0.00'))
            stock = parse_int(request.form.get('stock'), 'Остаток', min_value=0)
        except ValidationError as exc:
            flash(str(exc), 'danger')
            return render_template('admin_product_edit.html', product=product, categories=categories)

        if not db.session.get(Category, category_id):
            flash('Выберите существующую категорию.', 'danger')
            return render_template('admin_product_edit.html', product=product, categories=categories)

        existing = Product.query.filter(Product.slug == slug, Product.id != product.id).first()
        if existing:
            flash('Товар с таким URL-идентификатором уже существует.', 'warning')
            return render_template('admin_product_edit.html', product=product, categories=categories)

        old_image_url = product.image_url
        remove_current_image = bool(request.form.get('remove_image'))
        try:
            new_image = save_uploaded_image(
                request.files.get('image'),
                current_app.config['UPLOAD_FOLDER'],
                current_app.config['ALLOWED_IMAGE_EXT'],
                current_app.config['MAX_IMAGE_SIZE'],
                current_app.config.get('IMAGE_MAX_DIMENSION', 1400),
            )
        except ValidationError as exc:
            flash(str(exc), 'danger')
            return render_template('admin_product_edit.html', product=product, categories=categories)

        product.name = name
        product.slug = slug
        product.category_id = category_id
        product.description = description
        product.price = price
        product.stock = stock

        if new_image:
            product.image_url = new_image
        elif remove_current_image:
            product.image_url = None

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            if new_image:
                delete_uploaded_image(new_image, current_app.config['UPLOAD_FOLDER'])
            flash('Не удалось обновить товар: URL-идентификатор уже занят.', 'warning')
            return render_template('admin_product_edit.html', product=product, categories=categories)

        if (new_image or remove_current_image) and old_image_url and old_image_url != product.image_url:
            delete_uploaded_image(old_image_url, current_app.config['UPLOAD_FOLDER'])

        current_app.logger.info('Сотрудник %s обновил товар #%s', current_user.username, product.id)
        flash('Товар обновлён.', 'success')
        return redirect(url_for('admin.products', page=request.args.get('page') or None))

    return render_template('admin_product_edit.html', product=product, categories=categories)


@admin_bp.route('/products/<int:product_id>/delete', methods=['POST'])
@login_required
@staff_required
def product_delete(product_id):
    product = Product.query.get_or_404(product_id)
    image_to_delete = product.image_url
    db.session.delete(product)
    db.session.commit()
    if image_to_delete:
        delete_uploaded_image(image_to_delete, current_app.config['UPLOAD_FOLDER'])
    current_app.logger.info('Сотрудник %s удалил товар #%s', current_user.username, product_id)
    flash('Товар удалён.', 'success')
    return redirect(url_for('admin.products', page=request.args.get('page') or None))


# ======================================================
# REVIEWS
# ======================================================
@admin_bp.route('/reviews/')
@login_required
@staff_required
def reviews_list():
    status = (request.args.get('status') or 'pending').strip().lower()
    q = (request.args.get('q') or '').strip()
    rating = request.args.get('rating', type=int)

    query = ProductReview.query.join(Product).join(User).order_by(ProductReview.created_at.desc())

    if status == 'approved':
        query = query.filter(ProductReview.is_approved.is_(True))
    elif status == 'pending':
        query = query.filter(ProductReview.is_approved.is_(False))

    if q:
        like = f'%{q}%'
        query = query.filter(
            or_(
                Product.name.ilike(like),
                User.username.ilike(like),
                User.full_name.ilike(like),
                ProductReview.title.ilike(like),
                ProductReview.body.ilike(like),
            )
        )

    if rating:
        query = query.filter(ProductReview.rating == rating)

    items = query.paginate(
        page=_safe_page(),
        per_page=current_app.config['ADMIN_NEWS_PER_PAGE'],
        error_out=False,
    )
    return render_template('admin_reviews.html', items=items, status=status, q=q, rating=rating)


@admin_bp.route('/reviews/<int:review_id>/approve', methods=['POST'])
@login_required
@staff_required
def review_approve(review_id):
    review = ProductReview.query.get_or_404(review_id)
    review.is_approved = True
    db.session.commit()
    create_notification(review.user_id, f'Ваш отзыв на товар «{review.product.name}» опубликован.')
    if review.user and review.user.email:
        send_email_message(
            subject=f'Отзыв опубликован: {review.product.name}',
            recipients=[review.user.email],
            body=(
                f'Здравствуйте, {review.user.display_name}!\n\n'
                f'Ваш отзыв на товар «{review.product.name}» успешно прошёл модерацию и опубликован.'
            ),
        )
    current_app.logger.info('Сотрудник %s одобрил отзыв #%s', current_user.username, review.id)
    flash('Отзыв опубликован.', 'success')
    return redirect(request.referrer or url_for('admin.reviews_list'))


@admin_bp.route('/reviews/<int:review_id>/reject', methods=['POST'])
@login_required
@staff_required
def review_reject(review_id):
    review = ProductReview.query.get_or_404(review_id)
    review.is_approved = False
    db.session.commit()
    create_notification(review.user_id, f'Ваш отзыв на товар «{review.product.name}» снят с публикации.')
    current_app.logger.info('Сотрудник %s снял с публикации отзыв #%s', current_user.username, review.id)
    flash('Отзыв скрыт с сайта.', 'success')
    return redirect(request.referrer or url_for('admin.reviews_list'))


@admin_bp.route('/reviews/<int:review_id>/delete', methods=['POST'])
@login_required
@staff_required
def review_delete(review_id):
    review = ProductReview.query.get_or_404(review_id)
    product_name = review.product.name
    user_id = review.user_id
    db.session.delete(review)
    db.session.commit()
    create_notification(user_id, f'Ваш отзыв на товар «{product_name}» был удалён модератором.')
    current_app.logger.info('Сотрудник %s удалил отзыв #%s', current_user.username, review_id)
    flash('Отзыв удалён.', 'success')
    return redirect(request.referrer or url_for('admin.reviews_list'))


# ======================================================
# ORDERS
# ======================================================
@admin_bp.route('/orders/')
@login_required
@staff_required
def orders():
    status = request.args.get('status') or ''
    date_from = request.args.get('date_from') or ''
    date_to = request.args.get('date_to') or ''
    q = (request.args.get('q') or '').strip()

    query = Order.query.outerjoin(User).order_by(Order.id.desc())

    if status:
        query = query.filter(Order.status == status)
    if q:
        like = f'%{q}%'
        query = query.filter(
            or_(
                cast(Order.id, String).ilike(like),
                Order.customer_name.ilike(like),
                Order.phone.ilike(like),
                Order.email.ilike(like),
                Order.address.ilike(like),
                Order.promo_code.ilike(like),
                User.username.ilike(like),
                User.full_name.ilike(like),
                User.email.ilike(like),
            )
        )

    df = _parse_date(date_from)
    dt = _parse_date(date_to)
    if df:
        query = query.filter(Order.created_at >= df)
    if dt:
        query = query.filter(Order.created_at <= (dt + timedelta(days=1)))

    orders_paginated = query.paginate(
        page=_safe_page(),
        per_page=current_app.config['ADMIN_ORDERS_PER_PAGE'],
        error_out=False,
    )
    return render_template(
        'admin_orders.html',
        orders=orders_paginated,
        status=status,
        date_from=date_from,
        date_to=date_to,
        q=q,
    )


@admin_bp.route('/orders/<int:order_id>')
@login_required
@staff_required
def order_detail(order_id):
    order = Order.query.get_or_404(order_id)
    return render_template('admin_order_detail.html', order=order)


@admin_bp.route('/orders/<int:order_id>/status', methods=['POST'])
@login_required
@staff_required
def order_status(order_id):
    order = Order.query.get_or_404(order_id)
    old_status = order.normalized_status
    new_status = normalize_status(
        request.form.get('status'),
        allowed=tuple(Order.STATUS_META.keys()),
        default='new',
    )
    try:
        comment = validate_optional_text(request.form.get('comment'), max_len=1000)
    except ValidationError as exc:
        flash(str(exc), 'warning')
        redirect_target = request.form.get('redirect_to') or request.referrer or url_for('admin.orders')
        return redirect(redirect_target)

    if old_status == new_status and not comment:
        flash('Статус заказа не изменился.', 'info')
        redirect_target = request.form.get('redirect_to') or request.referrer or url_for('admin.orders')
        return redirect(redirect_target)

    if old_status != new_status:
        if old_status != 'canceled' and new_status == 'canceled':
            restore_order_stock(order)
        elif old_status == 'canceled' and new_status != 'canceled':
            ok, error_message = reserve_order_stock_again(order)
            if not ok:
                db.session.rollback()
                flash(error_message or 'Не удалось изменить статус заказа.', 'danger')
                redirect_target = request.form.get('redirect_to') or request.referrer or url_for('admin.orders')
                return redirect(redirect_target)
        order.status = new_status

    add_order_status_history(
        order,
        old_status=old_status,
        new_status=new_status,
        changed_by=current_user,
        comment=comment or ('Статус изменён сотрудником.' if old_status != new_status else 'Добавлен комментарий без смены статуса.'),
    )
    db.session.commit()
    current_app.logger.info('Сотрудник %s изменил статус заказа #%s с %s на %s', current_user.username, order.id, old_status, new_status)

    if old_status != new_status:
        notify_user_about_status_change(order)

    flash('Статус обновлён.', 'success')
    redirect_target = request.form.get('redirect_to') or request.referrer or url_for('admin.orders')
    return redirect(redirect_target)


@admin_bp.route('/reports/')
@login_required
@staff_required
def reports():
    orders_count = Order.query.count()
    users_count = User.query.count()

    total_revenue = Decimal('0.00')
    for order in Order.query.filter(Order.status == 'done').all():
        try:
            total_revenue += Decimal(order.total_amount())
        except Exception:
            pass
    total_revenue = round(float(total_revenue), 2)

    status_counts = {status_key: Order.query.filter_by(status=status_key).count() for status_key in Order.STATUS_META.keys()}

    top_rows = (
        OrderItem.query
        .join(Order, Order.id == OrderItem.order_id)
        .with_entities(OrderItem.product_name, func.sum(OrderItem.quantity))
        .filter(Order.status != 'canceled')
        .group_by(OrderItem.product_name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
        .all()
    )

    low_stock = Product.query.filter(Product.stock <= 5).order_by(Product.stock.asc()).all()

    days = 14
    start_date = datetime.utcnow().date() - timedelta(days=days - 1)
    start_dt = datetime.combine(start_date, datetime.min.time())

    done_orders = Order.query.filter(Order.status == 'done', Order.created_at >= start_dt).all()

    by_day = {}
    for order in done_orders:
        key = order.created_at.date().isoformat()
        by_day[key] = by_day.get(key, 0.0) + float(order.total_amount())

    labels = []
    revenue_series = []
    for i in range(days):
        day = start_date + timedelta(days=i)
        labels.append(day.strftime('%d.%m'))
        revenue_series.append(round(float(by_day.get(day.isoformat(), 0.0)), 2))

    status_labels = [meta['label'] for meta in Order.STATUS_META.values()]
    status_series = [int(status_counts[key]) for key in Order.STATUS_META.keys()]

    guest_orders_count = Order.query.join(User).filter(User.username == '__guest_checkout__').count()
    registered_orders_count = Order.query.join(User).filter(User.username != '__guest_checkout__').count()

    avg_check = 0.0
    if done_orders:
        avg_check = round(sum(float(order.total_amount()) for order in done_orders) / len(done_orders), 2)

    top_categories = (
        db.session.query(Category.name, func.sum(OrderItem.quantity))
        .join(Product, Product.category_id == Category.id)
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status != 'canceled')
        .group_by(Category.name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
        .all()
    )

    approved_reviews_count = ProductReview.query.filter_by(is_approved=True).count()
    pending_reviews_count = ProductReview.query.filter_by(is_approved=False).count()
    avg_rating = 0.0
    avg_rating_value = db.session.query(func.avg(ProductReview.rating)).filter(ProductReview.is_approved.is_(True)).scalar()
    if avg_rating_value is not None:
        avg_rating = round(float(avg_rating_value), 2)

    labels_json = json.dumps(labels, ensure_ascii=False)
    revenue_series_json = json.dumps(revenue_series, ensure_ascii=False)
    status_labels_json = json.dumps(status_labels, ensure_ascii=False)
    status_series_json = json.dumps(status_series, ensure_ascii=False)

    return render_template(
        'admin_reports.html',
        total_revenue=total_revenue,
        orders_count=orders_count,
        users_count=users_count,
        status_counts=status_counts,
        top_rows=top_rows,
        low_stock=low_stock,
        labels_json=labels_json,
        revenue_series_json=revenue_series_json,
        status_labels_json=status_labels_json,
        status_series_json=status_series_json,
        guest_orders_count=guest_orders_count,
        registered_orders_count=registered_orders_count,
        avg_check=avg_check,
        top_categories=top_categories,
        approved_reviews_count=approved_reviews_count,
        pending_reviews_count=pending_reviews_count,
        avg_rating=avg_rating,
    )
