from __future__ import annotations

import secrets
from decimal import Decimal

from ..extensions import db
from ..models import Order, OrderItem, OrderStatusHistory, Product, PromoCode, User
from ..validation import ValidationError

GUEST_CHECKOUT_USERNAME = '__guest_checkout__'


def get_or_create_guest_user(default_password: str | None = None) -> User:
    guest = User.query.filter_by(username=GUEST_CHECKOUT_USERNAME).first()
    if guest:
        return guest

    guest = User(username=GUEST_CHECKOUT_USERNAME, is_admin=False, role='user')
    guest.set_password(default_password or secrets.token_urlsafe(24))
    db.session.add(guest)
    db.session.commit()
    return guest


def add_order_status_history(
    order: Order,
    *,
    old_status: str | None,
    new_status: str,
    changed_by: User | int | None = None,
    comment: str | None = None,
) -> OrderStatusHistory:
    changed_by_user_id: int | None
    if isinstance(changed_by, User):
        changed_by_user_id = changed_by.id
    else:
        changed_by_user_id = changed_by

    entry = OrderStatusHistory(
        order_id=order.id,
        old_status=old_status,
        new_status=new_status,
        comment=(comment or '').strip() or None,
        changed_by_user_id=changed_by_user_id,
    )
    db.session.add(entry)
    return entry


def create_order_from_items(
    *,
    items: list[dict],
    customer_name: str,
    phone: str,
    address: str,
    user: User,
    email: str | None = None,
    promo_code: PromoCode | None = None,
) -> Order:
    if not items:
        raise ValidationError('Корзина пуста.')

    subtotal = sum((Decimal(cart_item['product'].price) * int(cart_item['qty']) for cart_item in items), Decimal('0.00'))
    discount_amount = Decimal('0.00')
    applied_code = None

    if promo_code is not None:
        error = promo_code.availability_error(subtotal)
        if error:
            raise ValidationError(error)
        discount_amount = promo_code.calculate_discount(subtotal)
        applied_code = promo_code.normalized_code

    order = Order(
        user_id=user.id,
        status='new',
        customer_name=customer_name,
        phone=phone,
        address=address,
        email=(email or '').strip() or None,
        promo_code=applied_code,
        discount_amount=discount_amount,
    )
    db.session.add(order)
    db.session.flush()

    for cart_item in items:
        product = cart_item['product']
        qty = cart_item['qty']

        if product.stock is not None and product.stock < qty:
            raise ValidationError(f'Недостаточно товара «{product.name}» на складе. Проверьте корзину ещё раз.')

        item = OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            price=product.price,
            quantity=qty,
        )
        db.session.add(item)

        if product.stock is not None:
            product.stock -= qty

    if promo_code is not None:
        promo_code.used_count = int(promo_code.used_count or 0) + 1

    add_order_status_history(
        order,
        old_status=None,
        new_status='new',
        changed_by=None if order.is_guest_checkout else user,
        comment='Заказ оформлен клиентом.',
    )

    db.session.commit()
    return order


def restore_order_stock(order: Order) -> None:
    for item in order.items:
        product = db.session.get(Product, item.product_id)
        if product and product.stock is not None:
            product.stock += item.quantity


def reserve_order_stock_again(order: Order) -> tuple[bool, str | None]:
    for item in order.items:
        product = db.session.get(Product, item.product_id)
        if not product:
            return False, f'Товар «{item.product_name}» уже отсутствует в каталоге.'
        if product.stock is not None and product.stock < item.quantity:
            return False, f'Недостаточно остатка для товара «{item.product_name}». Нужно {item.quantity}, доступно {product.stock}.'

    for item in order.items:
        product = db.session.get(Product, item.product_id)
        if product and product.stock is not None:
            product.stock -= item.quantity

    return True, None


def order_total_decimal(order: Order) -> Decimal:
    return Decimal(order.total_amount())
