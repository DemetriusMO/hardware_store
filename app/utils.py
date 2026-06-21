import os
import time
from io import BytesIO
from uuid import uuid4
from decimal import Decimal
from functools import wraps
from urllib.parse import urlencode

from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.utils import secure_filename
from flask import session, abort, request
from flask_login import current_user

from .services.notification_service import create_notification as _create_notification
from .validation import validate_image_upload

LOCAL_UPLOAD_PREFIX = '/static/uploads/products/'


def role_required(*roles):
    normalized_roles = {str(role).strip().lower() for role in roles if role}

    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)

            if not getattr(current_user, 'has_role', lambda *r: False)(*normalized_roles):
                abort(403)

            return f(*args, **kwargs)
        return decorated
    return decorator


def staff_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if not getattr(current_user, 'is_staff', False):
            abort(403)
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if not getattr(current_user, 'is_superadmin', False):
            abort(403)
        return f(*args, **kwargs)
    return decorated


def get_cart():
    return session.get('cart', {})


def save_cart(cart):
    session['cart'] = cart
    session.modified = True


def build_cart_summary():
    from .models import Product

    raw_cart = get_cart() or {}
    normalized_cart: dict[str, int] = {}
    product_ids: list[int] = []

    for product_id, qty in raw_cart.items():
        try:
            pid = int(product_id)
            qty_int = int(qty)
        except (TypeError, ValueError):
            continue
        if qty_int <= 0:
            continue
        normalized_cart[str(pid)] = qty_int
        product_ids.append(pid)

    if not product_ids:
        if raw_cart:
            save_cart({})
        return [], Decimal('0.00')

    products = Product.query.filter(Product.id.in_(product_ids)).all()
    products_by_id = {product.id: product for product in products}

    items = []
    total = Decimal('0.00')
    changed = False

    for product_id_str, qty in normalized_cart.items():
        product = products_by_id.get(int(product_id_str))
        if not product:
            changed = True
            continue

        available = product.stock if product.stock is not None else qty
        if available <= 0:
            changed = True
            continue

        actual_qty = min(qty, available)
        if actual_qty != qty:
            changed = True

        line_total = Decimal(product.price) * actual_qty
        total += line_total
        items.append(
            {
                'product': product,
                'qty': actual_qty,
                'quantity': actual_qty,
                'line_total': line_total,
                'subtotal': line_total,
                'available_stock': available,
            }
        )
        normalized_cart[product_id_str] = actual_qty

    if changed:
        cleaned_cart = {str(item['product'].id): item['qty'] for item in items}
        save_cart(cleaned_cart)

    return items, total


def allowed_file(filename: str, allowed_ext: set) -> bool:
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_ext


def save_uploaded_image(file_storage, upload_folder: str, allowed_ext: set, max_size_bytes: int | None = None, max_dimension: int = 1400):
    if not file_storage or not file_storage.filename:
        return None

    validate_image_upload(file_storage, allowed_ext, max_size_bytes or 5 * 1024 * 1024)

    original_name = secure_filename(file_storage.filename)
    name, ext = os.path.splitext(original_name)
    ext = ext.lower() or '.jpg'
    unique_name = f'{name or 'product'}_{int(time.time())}_{uuid4().hex[:8]}{ext}'
    file_path = os.path.join(upload_folder, unique_name)

    try:
        file_storage.stream.seek(0)
        image = Image.open(file_storage.stream)
        image = ImageOps.exif_transpose(image)
        if image.mode in {'RGBA', 'LA', 'P'} and ext in {'.jpg', '.jpeg'}:
            background = Image.new('RGB', image.size, (255, 255, 255))
            background.paste(image.convert('RGBA'), mask=image.convert('RGBA').split()[-1])
            image = background
        elif image.mode not in {'RGB', 'RGBA'}:
            image = image.convert('RGB')

        image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
        save_kwargs = {'optimize': True}
        if ext in {'.jpg', '.jpeg'}:
            if image.mode != 'RGB':
                image = image.convert('RGB')
            save_kwargs['quality'] = 88
            image.save(file_path, format='JPEG', **save_kwargs)
        elif ext == '.png':
            image.save(file_path, format='PNG', **save_kwargs)
        elif ext == '.webp':
            save_kwargs['quality'] = 88
            image.save(file_path, format='WEBP', **save_kwargs)
        else:
            image.save(file_path)
    except (UnidentifiedImageError, OSError, ValueError):
        raise ValidationError('Не удалось обработать изображение. Загрузите корректный JPG, PNG или WebP-файл.')
    finally:
        try:
            file_storage.stream.seek(0)
        except Exception:
            pass

    return f'{LOCAL_UPLOAD_PREFIX}{unique_name}'


def is_local_upload(image_url: str | None) -> bool:
    return bool(image_url and str(image_url).startswith(LOCAL_UPLOAD_PREFIX))


def delete_uploaded_image(image_url: str | None, upload_folder: str) -> bool:
    if not is_local_upload(image_url):
        return False

    filename = os.path.basename(str(image_url).replace('\\', '/'))
    if not filename:
        return False

    upload_dir = os.path.abspath(upload_folder)
    file_path = os.path.abspath(os.path.join(upload_dir, filename))
    if not file_path.startswith(upload_dir + os.sep):
        return False

    if os.path.isfile(file_path):
        os.remove(file_path)
        return True
    return False


def create_notification(user_id: int, message: str):
    return _create_notification(user_id, message)


def pagination_query(**overrides) -> str:
    params = request.args.to_dict(flat=True)
    for key, value in overrides.items():
        if value is None or value == '':
            params.pop(key, None)
        else:
            params[key] = value
    return urlencode(params)
