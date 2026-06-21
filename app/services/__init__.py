"""Сервисный слой приложения."""

from .catalog_service import get_homepage_context, get_catalog_context, get_related_products
from .notification_service import create_notification, notify_staff_about_new_order, notify_user_about_status_change
from .order_service import (
    GUEST_CHECKOUT_USERNAME,
    create_order_from_items,
    restore_order_stock,
    reserve_order_stock_again,
    get_or_create_guest_user,
)

__all__ = [
    'get_homepage_context',
    'get_catalog_context',
    'get_related_products',
    'create_notification',
    'notify_staff_about_new_order',
    'notify_user_about_status_change',
    'GUEST_CHECKOUT_USERNAME',
    'create_order_from_items',
    'restore_order_stock',
    'reserve_order_stock_again',
    'get_or_create_guest_user',
]
