from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from . import main_bp
from ...extensions import db
from ...models import CallbackRequest, News, Product, ProductReview
from ...services.catalog_service import get_catalog_context, get_homepage_context, get_related_products
from ...services.email_service import send_admin_review_email
from ...services.notification_service import create_notification
from ...utils import get_cart, save_cart, build_cart_summary
from ...validation import (
    ValidationError,
    parse_int,
    validate_optional_text,
    validate_person_name,
    validate_phone,
    validate_rating,
    validate_review_body,
    validate_review_title,
)


@main_bp.route('/')
def index():
    return render_template('index.html', **get_homepage_context())


@main_bp.route('/catalog')
def catalog():
    context = get_catalog_context(request.args, current_app.config['CATALOG_PER_PAGE'])
    for warning in context.get('warnings', []):
        flash(warning, 'warning')
    return render_template('catalog.html', **context)

@main_bp.route('/catalog/category/<slug>')
def catalog_category(slug):
    args = request.args.copy()
    args = args.to_dict(flat=True)
    args['category'] = slug
    context = get_catalog_context(args, current_app.config['CATALOG_PER_PAGE'])
    for warning in context.get('warnings', []):
        flash(warning, 'warning')
    return render_template('catalog.html', **context)


@main_bp.route('/product/<slug>')
def product_detail(slug):
    product = Product.query.filter_by(slug=slug).first_or_404()
    related_products = get_related_products(product)
    approved_reviews = [review for review in product.reviews if review.is_approved]
    user_review = None
    if current_user.is_authenticated:
        user_review = ProductReview.query.filter_by(product_id=product.id, user_id=current_user.id).first()
    return render_template(
        'product_detail.html',
        product=product,
        related_products=related_products,
        approved_reviews=approved_reviews,
        user_review=user_review,
    )


@main_bp.route('/product/<slug>/reviews', methods=['POST'])
@login_required
def product_review_submit(slug):
    product = Product.query.filter_by(slug=slug).first_or_404()
    try:
        rating = validate_rating(request.form.get('rating'))
        title = validate_review_title(request.form.get('title'))
        body = validate_review_body(request.form.get('body'))
    except ValidationError as exc:
        flash(str(exc), 'warning')
        return redirect(url_for('main.product_detail', slug=slug))

    review = ProductReview.query.filter_by(product_id=product.id, user_id=current_user.id).first()
    is_new = review is None
    if review is None:
        review = ProductReview(product_id=product.id, user_id=current_user.id)
        db.session.add(review)

    review.rating = rating
    review.title = title
    review.body = body
    review.is_approved = False

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash('Не удалось сохранить отзыв. Попробуйте ещё раз.', 'danger')
        return redirect(url_for('main.product_detail', slug=slug))

    create_notification(current_user.id, f'Ваш отзыв на товар «{product.name}» отправлен на модерацию.')
    send_admin_review_email(review)
    current_app.logger.info('Пользователь %s %s отзыв на товар #%s', current_user.username, 'оставил' if is_new else 'обновил', product.id)
    flash('Отзыв сохранён и отправлен на модерацию.', 'success')
    return redirect(url_for('main.product_detail', slug=slug))


@main_bp.route('/cart')
def cart():
    items, total = build_cart_summary()
    return render_template('cart.html', items=items, total=total)


@main_bp.route('/cart/add/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    cart = get_cart()

    requested_qty_raw = request.form.get('quantity', '1')
    try:
        requested_qty = parse_int(requested_qty_raw, 'Количество', min_value=1)
    except ValidationError as exc:
        flash(str(exc), 'warning')
        return redirect(request.referrer or url_for('main.cart'))

    current_qty = int(cart.get(str(product_id), 0) or 0)
    desired_qty = current_qty + requested_qty

    if product.stock is not None:
        if product.stock <= 0:
            flash(f'Товар «{product.name}» временно отсутствует на складе.', 'warning')
            return redirect(request.referrer or url_for('main.cart'))
        if desired_qty > product.stock:
            cart[str(product_id)] = product.stock
            save_cart(cart)
            flash(f'Для товара «{product.name}» доступно только {product.stock} шт. В корзине сохранён максимум.', 'warning')
            return redirect(request.referrer or url_for('main.cart'))

    cart[str(product_id)] = desired_qty
    save_cart(cart)
    flash(f'«{product.name}» добавлен в корзину', 'success')
    return redirect(request.referrer or url_for('main.cart'))


@main_bp.route('/cart/update/<int:product_id>', methods=['POST'])
def update_cart(product_id):
    cart = get_cart()
    if str(product_id) not in cart:
        return redirect(url_for('main.cart'))

    product = Product.query.get_or_404(product_id)
    action = (request.form.get('action') or 'set').strip().lower()
    current_qty = int(cart.get(str(product_id), 1) or 1)

    if action == 'increase':
        new_qty = current_qty + 1
    elif action == 'decrease':
        new_qty = current_qty - 1
    else:
        try:
            new_qty = parse_int(request.form.get('quantity', '1'), 'Количество', min_value=0)
        except ValidationError as exc:
            flash(str(exc), 'warning')
            return redirect(url_for('main.cart'))

    if new_qty <= 0:
        cart.pop(str(product_id), None)
        save_cart(cart)
        flash(f'Товар «{product.name}» удалён из корзины.', 'info')
        return redirect(url_for('main.cart'))

    if product.stock is not None and new_qty > product.stock:
        cart[str(product_id)] = product.stock
        save_cart(cart)
        flash(f'Для товара «{product.name}» доступно только {product.stock} шт. Количество скорректировано.', 'warning')
        return redirect(url_for('main.cart'))

    cart[str(product_id)] = new_qty
    save_cart(cart)
    return redirect(url_for('main.cart'))


@main_bp.route('/cart/remove/<int:product_id>', methods=['POST'])
def remove_from_cart(product_id):
    cart = get_cart()
    cart.pop(str(product_id), None)
    save_cart(cart)
    return redirect(url_for('main.cart'))


@main_bp.route('/checkout', methods=['GET'])
def checkout():
    items, total = build_cart_summary()
    if not items:
        flash('Корзина пуста', 'warning')
        return redirect(url_for('main.catalog'))
    return render_template('checkout.html', items=items, total=total)


@main_bp.route('/news')
def news():
    page = max(request.args.get('page', 1, type=int) or 1, 1)
    default_per_page = current_app.config['NEWS_PER_PAGE']
    allowed_per_page = current_app.config.get('NEWS_PER_PAGE_OPTIONS', [default_per_page])
    per_page = request.args.get('per_page', default_per_page, type=int) or default_per_page
    if per_page not in allowed_per_page:
        per_page = default_per_page

    items = News.query.filter_by(is_published=True).order_by(News.created_at.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )
    return render_template('news.html', news_items=items, news_per_page=per_page, news_per_page_options=allowed_per_page)


@main_bp.route('/contacts', methods=['GET'])
def contacts():
    return render_template('contacts.html')


@main_bp.route('/callback', methods=['POST'])
def callback():
    try:
        raw_name = validate_optional_text(request.form.get('name'), max_len=120)
        name = validate_person_name(raw_name, 'Имя') if raw_name else ''
        phone = validate_phone(request.form.get('phone'))
        preferred_time = validate_optional_text(request.form.get('preferred_time'), max_len=120)
        comment = validate_optional_text(request.form.get('comment'), max_len=1000)
    except ValidationError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('main.contacts'))

    req = CallbackRequest(
        name=name or None,
        phone=phone,
        preferred_time=preferred_time or None,
        comment=comment or None,
    )
    db.session.add(req)
    db.session.commit()
    current_app.logger.info('Создана заявка на обратный звонок #%s от номера %s', req.id, phone)

    flash('Заявка отправлена. Мы свяжемся с вами.', 'success')
    return redirect(url_for('main.contacts'))
