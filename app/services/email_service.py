from __future__ import annotations

import smtplib
from email.message import EmailMessage

from flask import current_app


def _normalize_recipients(recipients: list[str] | tuple[str, ...] | str | None) -> list[str]:
    if not recipients:
        return []
    if isinstance(recipients, str):
        recipients = [item.strip() for item in recipients.split(',')]
    return [item.strip() for item in recipients if item and item.strip()]


def send_email_message(*, subject: str, recipients, body: str, html: str | None = None) -> bool:
    recipients_list = _normalize_recipients(recipients)
    if not recipients_list:
        return False

    app = current_app._get_current_object()
    app.extensions.setdefault('mail_outbox', [])
    app.extensions['mail_outbox'].append(
        {'subject': subject, 'recipients': recipients_list, 'body': body, 'html': html}
    )

    if app.config.get('MAIL_SUPPRESS_SEND'):
        app.logger.info('MAIL_SUPPRESS_SEND=1, письмо не отправлено: %s -> %s', subject, ', '.join(recipients_list))
        return True

    if not app.config.get('MAIL_ENABLED'):
        app.logger.info('MAIL_ENABLED=0, письмо только записано в outbox: %s -> %s', subject, ', '.join(recipients_list))
        return False

    host = app.config.get('MAIL_HOST')
    port = app.config.get('MAIL_PORT')
    username = app.config.get('MAIL_USERNAME')
    password = app.config.get('MAIL_PASSWORD')
    use_tls = app.config.get('MAIL_USE_TLS', True)
    sender = app.config.get('MAIL_DEFAULT_SENDER')

    if not host or not sender:
        app.logger.warning('Почтовые настройки не заполнены, письмо не отправлено: %s', subject)
        return False

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = sender
    msg['To'] = ', '.join(recipients_list)
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype='html')

    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if use_tls:
                smtp.starttls()
            if username:
                smtp.login(username, password or '')
            smtp.send_message(msg)
        app.logger.info('Письмо отправлено: %s -> %s', subject, ', '.join(recipients_list))
        return True
    except Exception:
        app.logger.exception('Не удалось отправить письмо: %s', subject)
        return False


def send_order_created_email(order) -> bool:
    recipient = (order.email or '').strip()
    if not recipient:
        return False
    subject = f'Ваш заказ {order.display_number} принят'
    body = (
        f'Здравствуйте, {order.customer_name}!\n\n'
        f'Спасибо за заказ в ХозМаркет.\n'
        f'Номер заказа: {order.display_number}\n'
        f'Статус: {order.status_label}\n'
        f'Сумма: {order.total_amount():.2f} ₽\n\n'
        'Мы свяжемся с вами при необходимости и уведомим о смене статуса заказа.'
    )
    return send_email_message(subject=subject, recipients=[recipient], body=body)


def send_order_status_changed_email(order) -> bool:
    recipient = (order.email or '').strip() or ((order.user.email or '').strip() if order.user else '')
    if not recipient:
        return False
    subject = f'Статус заказа {order.display_number}: {order.status_label}'
    body = (
        f'Здравствуйте, {order.customer_name}!\n\n'
        f'Статус вашего заказа {order.display_number} изменён.\n'
        f'Новый статус: {order.status_label}.\n\n'
        'Спасибо, что выбрали ХозМаркет.'
    )
    return send_email_message(subject=subject, recipients=[recipient], body=body)


def send_registration_email(user) -> bool:
    recipient = (user.email or '').strip()
    if not recipient:
        return False
    subject = 'Добро пожаловать в ХозМаркет'
    body = (
        f'Здравствуйте, {user.display_name}!\n\n'
        'Ваш аккаунт успешно создан. Теперь вы можете быстрее оформлять заказы, '
        'сохранять профиль и оставлять отзывы о товарах.'
    )
    return send_email_message(subject=subject, recipients=[recipient], body=body)


def send_admin_order_email(order) -> bool:
    recipients = current_app.config.get('MAIL_ADMIN_RECIPIENTS') or []
    if not recipients:
        return False
    subject = f'Новый заказ {order.display_number}'
    body = (
        f'Поступил новый заказ {order.display_number}.\n\n'
        f'Клиент: {order.customer_name}\n'
        f'Телефон: {order.phone or "—"}\n'
        f'Email: {order.email or "—"}\n'
        f'Сумма: {order.total_amount():.2f} ₽\n'
        f'Тип заказа: {"гостевой" if order.is_guest_checkout else "авторизованный"}.\n'
    )
    return send_email_message(subject=subject, recipients=recipients, body=body)


def send_admin_review_email(review) -> bool:
    recipients = current_app.config.get('MAIL_ADMIN_RECIPIENTS') or []
    if not recipients:
        return False
    subject = f'Новый отзыв на товар: {review.product.name}'
    body = (
        f'Пользователь: {review.author_name}\n'
        f'Товар: {review.product.name}\n'
        f'Оценка: {review.rating}/5\n'
        f'Заголовок: {review.title or "—"}\n\n'
        f'{review.body or ""}\n\n'
        'Отзыв ожидает модерации в админке.'
    )
    return send_email_message(subject=subject, recipients=recipients, body=body)
