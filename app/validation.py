import re
import secrets
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from PIL import Image, UnidentifiedImageError

from flask import current_app, request, session

SLUG_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
USERNAME_RE = re.compile(r'^[A-Za-zА-Яа-яЁё0-9_.-]{3,120}$')
PHONE_ALLOWED_RE = re.compile(r'^[0-9+()\-\s]{10,30}$')
PERSON_NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9\s\-'.]{1,199}$")
EMAIL_RE = re.compile(r'^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,63}$', re.IGNORECASE)

TWOPLACES = Decimal('0.01')


class ValidationError(ValueError):
    pass


_RU_TO_LATIN = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'h', 'ц': 'c', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch', 'ъ': '',
    'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}


def normalize_whitespace(value: str | None) -> str:
    return re.sub(r'\s+', ' ', (value or '').strip())


def normalize_slug(value: str) -> str:
    text = normalize_whitespace(value).lower()
    transliterated = ''.join(_RU_TO_LATIN.get(ch, ch) for ch in text)
    transliterated = re.sub(r'[^a-z0-9\s-]', '', transliterated)
    transliterated = re.sub(r'\s+', '-', transliterated)
    transliterated = re.sub(r'-+', '-', transliterated).strip('-')
    return transliterated


def validate_slug(value: str, field_name: str = 'URL-идентификатор') -> str:
    slug = normalize_slug(value)
    if not slug:
        raise ValidationError(f'{field_name} обязателен.')
    if not SLUG_RE.fullmatch(slug):
        raise ValidationError(f'{field_name} может содержать только латинские буквы, цифры и дефисы.')
    if len(slug) > 200:
        raise ValidationError(f'{field_name} слишком длинный.')
    return slug


def validate_required_text(value: str, field_name: str, min_len: int = 1, max_len: int = 255) -> str:
    text = normalize_whitespace(value)
    if not text:
        raise ValidationError(f'Поле «{field_name}» обязательно для заполнения.')
    if len(text) < min_len:
        raise ValidationError(f'Поле «{field_name}» должно содержать минимум {min_len} символа(ов).')
    if len(text) > max_len:
        raise ValidationError(f'Поле «{field_name}» слишком длинное.')
    return text


def validate_optional_text(value: str, max_len: int = 2000) -> str:
    text = normalize_whitespace(value)
    if len(text) > max_len:
        raise ValidationError('Текст слишком длинный.')
    return text


def validate_username(value: str) -> str:
    username = validate_required_text(value, 'Логин', min_len=3, max_len=120)
    if not USERNAME_RE.fullmatch(username):
        raise ValidationError('Логин может содержать только буквы, цифры, точки, дефисы и подчёркивания.')
    return username


def validate_password(value: str, field_name: str = 'Пароль') -> str:
    password = (value or '').strip()
    if len(password) < 8:
        raise ValidationError(f'{field_name} должен содержать минимум 8 символов.')
    if len(password) > 128:
        raise ValidationError(f'{field_name} слишком длинный.')
    if not re.search(r'[A-Za-zА-Яа-яЁё]', password):
        raise ValidationError(f'{field_name} должен содержать хотя бы одну букву.')
    if not re.search(r'\d', password):
        raise ValidationError(f'{field_name} должен содержать хотя бы одну цифру.')
    if re.search(r'\s', password):
        raise ValidationError(f'{field_name} не должен содержать пробелы.')
    return password


def validate_phone(value: str) -> str:
    phone = validate_required_text(value, 'Телефон', min_len=10, max_len=50)
    if not PHONE_ALLOWED_RE.fullmatch(phone):
        raise ValidationError('Телефон содержит недопустимые символы.')
    digits = re.sub(r'\D', '', phone)
    if len(digits) < 10 or len(digits) > 15:
        raise ValidationError('Укажите корректный номер телефона (от 10 до 15 цифр).')
    return phone


def validate_email(value: str, field_name: str = 'Email', required: bool = False) -> str | None:
    email = normalize_whitespace(value).lower()
    if not email:
        if required:
            raise ValidationError(f'Поле «{field_name}» обязательно для заполнения.')
        return None
    if len(email) > 255:
        raise ValidationError(f'Поле «{field_name}» слишком длинное.')
    if not EMAIL_RE.fullmatch(email):
        raise ValidationError(f'Поле «{field_name}» должно содержать корректный email-адрес.')
    return email


def validate_person_name(value: str, field_name: str = 'Имя') -> str:
    text = validate_required_text(value, field_name, min_len=2, max_len=200)
    if not PERSON_NAME_RE.fullmatch(text):
        raise ValidationError(f'Поле «{field_name}» содержит недопустимые символы.')
    return text


def validate_address(value: str, field_name: str = 'Адрес') -> str:
    return validate_required_text(value, field_name, min_len=5, max_len=1000)


def validate_product_name(value: str) -> str:
    return validate_required_text(value, 'Название товара', min_len=2, max_len=200)


def validate_category_name(value: str) -> str:
    return validate_required_text(value, 'Название категории', min_len=2, max_len=120)


def validate_news_title(value: str) -> str:
    return validate_required_text(value, 'Заголовок', min_len=3, max_len=200)


def validate_news_body(value: str) -> str:
    return validate_required_text(value, 'Текст новости', min_len=10, max_len=10000)


def validate_review_title(value: str) -> str:
    return validate_required_text(value, 'Заголовок отзыва', min_len=3, max_len=200)


def validate_review_body(value: str) -> str:
    return validate_required_text(value, 'Текст отзыва', min_len=10, max_len=2000)


def validate_rating(value: str | int, field_name: str = 'Оценка') -> int:
    try:
        rating = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f'Поле «{field_name}» должно быть целым числом от 1 до 5.')
    if rating < 1 or rating > 5:
        raise ValidationError(f'Поле «{field_name}» должно быть в диапазоне от 1 до 5.')
    return rating


def validate_image_upload(file_storage, allowed_ext: set[str], max_size_bytes: int = 5 * 1024 * 1024):
    if not file_storage or not getattr(file_storage, 'filename', None):
        return None

    filename = str(file_storage.filename)
    if '.' not in filename:
        raise ValidationError('Файл изображения должен иметь расширение.')

    ext = filename.rsplit('.', 1)[1].lower()
    if ext not in allowed_ext:
        allowed = ', '.join(sorted(allowed_ext))
        raise ValidationError(f'Допустимые форматы изображения: {allowed}.')

    stream = getattr(file_storage, 'stream', None)
    if stream is not None:
        current_pos = stream.tell()
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(0)
        if size > max_size_bytes:
            max_mb = max_size_bytes / (1024 * 1024)
            raise ValidationError(f'Размер изображения не должен превышать {max_mb:.0f} МБ.')
        try:
            with Image.open(stream) as image:
                image.verify()
        except (UnidentifiedImageError, OSError, ValueError):
            raise ValidationError('Загруженный файл не является корректным изображением.')
        finally:
            stream.seek(current_pos)

    return file_storage


def parse_decimal(value: str, field_name: str, min_value: Decimal | None = None) -> Decimal:
    raw = normalize_whitespace(value).replace(',', '.')
    if raw == '':
        raise ValidationError(f'Поле «{field_name}» обязательно.')
    try:
        amount = Decimal(raw).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise ValidationError(f'Поле «{field_name}» должно быть числом.')
    if min_value is not None and amount < min_value:
        raise ValidationError(f'Поле «{field_name}» не может быть меньше {min_value}.')
    return amount


def parse_int(value: str, field_name: str, min_value: int | None = None) -> int:
    raw = normalize_whitespace(value)
    if raw == '':
        raise ValidationError(f'Поле «{field_name}» обязательно.')
    try:
        number = int(raw)
    except (TypeError, ValueError):
        raise ValidationError(f'Поле «{field_name}» должно быть целым числом.')
    if min_value is not None and number < min_value:
        raise ValidationError(f'Поле «{field_name}» не может быть меньше {min_value}.')
    return number


def generate_csrf_token() -> str:
    token = session.get('_csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token


SAFE_CSRF_METHODS = {'GET', 'HEAD', 'OPTIONS', 'TRACE'}


def validate_csrf_request() -> None:
    if not current_app.config.get('CSRF_ENABLED', True):
        return

    if request.method in SAFE_CSRF_METHODS:
        return

    token = request.form.get('csrf_token') or request.headers.get('X-CSRFToken')
    session_token = session.get('_csrf_token')

    if not token or not session_token or token != session_token:
        raise ValidationError('Сессия формы устарела. Повторите действие ещё раз.')


def normalize_status(value: str | None, allowed: tuple[str, ...] | list[str], default: str) -> str:
    raw = normalize_whitespace(value).lower()
    allowed_values = {str(item).strip().lower() for item in allowed if item}
    if raw in allowed_values:
        return raw
    return default
