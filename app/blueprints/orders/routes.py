from flask import abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from . import orders_bp
from ...extensions import db
from ...models import Notification, Order, Product, PromoCode
from ...services.notification_service import (
    create_notification,
    notify_staff_about_customer_cancellation,
    notify_staff_about_new_order,
    notify_user_about_order_created,
)
from ...services.order_service import (
    add_order_status_history,
    create_order_from_items,
    get_or_create_guest_user,
    restore_order_stock,
)
from ...utils import build_cart_summary, get_cart, save_cart
from ...validation import ValidationError, validate_address, validate_email, validate_person_name, validate_phone


@orders_bp.route('/create', methods=['POST'])
def create_order():
    items, total = build_cart_summary()
    if not items:
        flash('Корзина пуста.', 'warning')
        return redirect(url_for('main.catalog'))

    default_name = current_user.display_name if current_user.is_authenticated else ''
    default_email = current_user.email if current_user.is_authenticated else ''
    try:
        customer_name = validate_person_name(request.form.get('name', default_name), 'Имя')
        phone = validate_phone(request.form.get('phone'))
        email = validate_email(request.form.get('email', default_email), required=False)
        address = validate_address(request.form.get('address'), 'Адрес')
    except ValidationError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('main.checkout'))

    promo_code_raw = (request.form.get('promo_code') or '').strip().upper()
    promo_code = None
    if promo_code_raw:
        promo_code = PromoCode.query.filter_by(code=promo_code_raw).first()
        if promo_code is None:
            flash('Промокод не найден.', 'warning')
            return redirect(url_for('main.checkout'))

    acting_user = current_user if current_user.is_authenticated else get_or_create_guest_user()

    try:
        order = create_order_from_items(
            items=items,
            customer_name=customer_name,
            phone=phone,
            address=address,
            email=email,
            user=acting_user,
            promo_code=promo_code,
        )
    except ValidationError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('main.checkout' if promo_code_raw else 'main.cart'))

    if current_user.is_authenticated:
        if not (current_user.full_name or '').strip():
            current_user.full_name = customer_name
        if not (current_user.phone or '').strip():
            current_user.phone = phone
        if not (current_user.default_address or '').strip():
            current_user.default_address = address
        if email and not (current_user.email or '').strip():
            current_user.email = email
        db.session.commit()

    save_cart({})

    actor_label = current_user.username if current_user.is_authenticated else 'guest'
    if not current_user.is_authenticated:
        session['guest_success_order_id'] = order.id
        session['guest_customer_name'] = customer_name

    try:
        notify_user_about_order_created(order)
        notify_staff_about_new_order(order, actor_label)
    except Exception:
        current_app.logger.exception(
            'Заказ #%s создан, но произошла ошибка при отправке уведомлений или писем.',
            order.id,
        )
        flash(
            f'Заказ №{order.id} создан на сумму {order.total_amount():.2f} ₽, но не удалось отправить уведомления.',
            'warning',
        )
        return redirect(url_for('orders.order_success', order_id=order.id))

    current_app.logger.info('Создан заказ #%s пользователем %s на сумму %s', order.id, actor_label, order.total_amount())

    flash(f'Заказ №{order.id} создан на сумму {order.total_amount():.2f} ₽!', 'success')
    return redirect(url_for('orders.order_success', order_id=order.id))


@orders_bp.route('/order/success/<int:order_id>')
def order_success(order_id: int):
    order = Order.query.get_or_404(order_id)
    allowed = False
    is_guest_view = False

    if current_user.is_authenticated and order.user_id == current_user.id:
        allowed = True
    elif session.get('guest_success_order_id') == order.id:
        allowed = True
        is_guest_view = True

    if not allowed:
        abort(403)

    return render_template('order_success.html', order=order, is_guest_view=is_guest_view)


@orders_bp.route('/my/orders')
@login_required
def my_orders():
    page = max(request.args.get('page', 1, type=int) or 1, 1)
    orders = (
        Order.query
        .filter_by(user_id=current_user.id)
        .order_by(Order.id.desc())
        .paginate(page=page, per_page=current_app.config['ACCOUNT_ORDERS_PER_PAGE'], error_out=False)
    )
    return render_template('my_orders.html', orders=orders)


@orders_bp.route('/my/orders/<int:order_id>')
@login_required
def my_order_detail(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    return render_template('my_order_detail.html', order=order)


@orders_bp.route('/my/orders/<int:order_id>/cancel', methods=['POST'])
@login_required
def my_order_cancel(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    if not order.can_customer_cancel:
        flash('Этот заказ уже нельзя отменить из личного кабинета.', 'warning')
        return redirect(url_for('orders.my_order_detail', order_id=order.id))

    old_status = order.normalized_status
    restore_order_stock(order)
    order.status = 'canceled'
    add_order_status_history(
        order,
        old_status=old_status,
        new_status='canceled',
        changed_by=current_user,
        comment='Заказ отменён клиентом из личного кабинета.',
    )
    db.session.commit()

    create_notification(current_user.id, f'Вы отменили заказ №{order.id}.')
    notify_staff_about_customer_cancellation(order)
    current_app.logger.info('Пользователь %s отменил заказ #%s', current_user.username, order.id)
    flash('Заказ отменён.', 'success')
    return redirect(url_for('orders.my_order_detail', order_id=order.id))


@orders_bp.route('/my/orders/<int:order_id>/repeat', methods=['POST'])
@login_required
def my_order_repeat(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    cart = get_cart()
    added_positions = 0
    adjusted_positions = 0
    skipped_positions = 0

    for item in order.items:
        product = db.session.get(Product, item.product_id)
        if not product or product.stock is None or product.stock <= 0:
            skipped_positions += 1
            continue

        current_qty = int(cart.get(str(product.id), 0) or 0)
        desired_qty = current_qty + item.quantity
        actual_qty = min(desired_qty, product.stock)
        if actual_qty <= 0:
            skipped_positions += 1
            continue

        if actual_qty < desired_qty:
            adjusted_positions += 1
        else:
            added_positions += 1
        cart[str(product.id)] = actual_qty

    save_cart(cart)

    if skipped_positions and not (added_positions or adjusted_positions):
        flash('Не удалось повторить заказ: товары отсутствуют на складе.', 'warning')
    else:
        parts = []
        if added_positions:
            parts.append(f'добавлено позиций: {added_positions}')
        if adjusted_positions:
            parts.append(f'скорректировано по остатку: {adjusted_positions}')
        if skipped_positions:
            parts.append(f'пропущено: {skipped_positions}')
        flash('Заказ добавлен в корзину (' + ', '.join(parts) + ').', 'success')

    return redirect(url_for('main.cart'))


@orders_bp.route('/my/notifications')
@login_required
def notifications():
    page = max(request.args.get('page', 1, type=int) or 1, 1)
    notes = (
        Notification.query
        .filter_by(user_id=current_user.id)
        .order_by(Notification.id.desc())
        .paginate(page=page, per_page=current_app.config['NOTIFICATIONS_PER_PAGE'], error_out=False)
    )
    return render_template('notifications.html', notifications=notes)


@orders_bp.route('/my/notifications/<int:note_id>/read', methods=['POST'])
@login_required
def notification_read(note_id: int):
    n = Notification.query.get_or_404(note_id)
    if n.user_id != current_user.id:
        flash('Нет доступа.', 'danger')
        return redirect(url_for('orders.notifications'))

    n.is_read = True
    db.session.commit()
    current_app.logger.info('Пользователь %s отметил уведомление #%s как прочитанное.', current_user.username, n.id)
    return redirect(url_for('orders.notifications', page=request.args.get('page') or None))


@orders_bp.route('/my/notifications/read-all', methods=['POST'])
@login_required
def notifications_read_all():
    updated = Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
    db.session.commit()
    current_app.logger.info('Пользователь %s отметил все уведомления как прочитанные: %s шт.', current_user.username, updated)
    flash('Все уведомления прочитаны.', 'success')
    return redirect(url_for('orders.notifications'))
