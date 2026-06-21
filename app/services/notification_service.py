from __future__ import annotations

from flask import current_app
from sqlalchemy import or_

from ..extensions import db
from ..models import Notification, Order, User
from .email_service import send_admin_order_email, send_order_created_email, send_order_status_changed_email


def create_notification(user_id: int, message: str) -> Notification | None:
    try:
        notification = Notification(user_id=user_id, message=message)
        db.session.add(notification)
        db.session.commit()
        return notification
    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            'Не удалось создать уведомление для user_id=%s',
            user_id,
        )
        return None


def _get_staff_users() -> list[User]:
    return User.query.filter(
        or_(User.is_admin.is_(True), User.role.in_(['manager', 'admin']))
    ).all()


def notify_staff_about_new_order(order: Order, actor_name: str) -> None:
    label = 'Гостевой клиент' if actor_name == 'guest' else actor_name
    for staff_user in _get_staff_users():
        create_notification(
            staff_user.id,
            f'Новый заказ №{order.id} от клиента: {label}.',
        )
    send_admin_order_email(order)


def notify_staff_about_customer_cancellation(order: Order) -> None:
    for staff_user in _get_staff_users():
        create_notification(
            staff_user.id,
            f'Клиент отменил заказ №{order.id}. Проверьте детали в админке.',
        )


def notify_user_about_status_change(order: Order) -> None:
    if order.user_id:
        create_notification(
            order.user_id,
            f'Статус вашего заказа №{order.id} изменён на «{order.status_label}».',
        )
    send_order_status_changed_email(order)


def notify_user_about_order_created(order: Order) -> None:
    if order.user_id and not order.is_guest_checkout:
        create_notification(order.user_id, f'Ваш заказ №{order.id} успешно создан.')
    send_order_created_email(order)
