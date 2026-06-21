from __future__ import annotations

from decimal import Decimal

from sqlalchemy import asc, func, or_, desc

from ..extensions import db
from ..models import Category, Product, News, ProductReview
from ..validation import ValidationError, parse_decimal, validate_slug


def _review_stats_subquery():
    return (
        db.session.query(
            ProductReview.product_id.label('product_id'),
            func.avg(ProductReview.rating).label('avg_rating'),
            func.count(ProductReview.id).label('reviews_count'),
        )
        .filter(ProductReview.is_approved.is_(True))
        .group_by(ProductReview.product_id)
        .subquery()
    )


def _sort_options(stats):
    return {
        'newest': {'label': 'Сначала новые', 'order_by': [Product.id.desc()]},
        'price_asc': {'label': 'Сначала дешевле', 'order_by': [Product.price.asc(), Product.id.desc()]},
        'price_desc': {'label': 'Сначала дороже', 'order_by': [Product.price.desc(), Product.id.desc()]},
        'name_asc': {'label': 'По названию', 'order_by': [Product.name.asc()]},
        'stock_desc': {'label': 'По наличию', 'order_by': [Product.stock.desc(), Product.id.desc()]},
        'rating_desc': {'label': 'По рейтингу', 'order_by': [desc(func.coalesce(stats.c.avg_rating, 0)), desc(func.coalesce(stats.c.reviews_count, 0)), Product.id.desc()]},
        'reviews_desc': {'label': 'По отзывам', 'order_by': [desc(func.coalesce(stats.c.reviews_count, 0)), desc(func.coalesce(stats.c.avg_rating, 0)), Product.id.desc()]},
    }


def get_homepage_context() -> dict:
    categories = Category.query.order_by(asc(Category.name)).all()
    featured_products = Product.query.order_by(Product.id.desc()).limit(6).all()
    latest_news = (
        News.query.filter_by(is_published=True)
        .order_by(News.created_at.desc())
        .limit(3)
        .all()
    )
    category_counts = dict(
        db.session.query(Category.id, func.count(Product.id))
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.id)
        .all()
    )
    return {
        'categories': categories,
        'category_counts': category_counts,
        'featured_products': featured_products,
        'latest_news': latest_news,
    }


def get_related_products(product: Product, limit: int = 4) -> list[Product]:
    if not product.category_id:
        return []
    return (
        Product.query.filter(Product.category_id == product.category_id, Product.id != product.id)
        .order_by(Product.id.desc())
        .limit(limit)
        .all()
    )


def get_catalog_context(args, default_per_page: int) -> dict:
    q = (args.get('q') or '').strip()
    category_slug = (args.get('category') or '').strip()
    price_from_raw = (args.get('price_from') or '').strip()
    price_to_raw = (args.get('price_to') or '').strip()
    sort = (args.get('sort') or 'newest').strip().lower()
    in_stock = (args.get('in_stock') or '').strip().lower() in {'1', 'true', 'on', 'yes'}
    rating_from_raw = (args.get('rating_from') or '').strip()

    try:
        page = max(int(args.get('page', 1) or 1), 1)
    except (TypeError, ValueError):
        page = 1

    per_page_options = [9, 18, 27]
    try:
        per_page = int(args.get('per_page', default_per_page) or default_per_page)
    except (TypeError, ValueError):
        per_page = default_per_page
    if per_page not in per_page_options:
        per_page = default_per_page if default_per_page in per_page_options else 9

    price_from = None
    price_to = None
    warnings: list[str] = []

    try:
        if price_from_raw:
            price_from = parse_decimal(price_from_raw, 'Цена от', min_value=Decimal('0.00'))
        if price_to_raw:
            price_to = parse_decimal(price_to_raw, 'Цена до', min_value=Decimal('0.00'))
        if price_from is not None and price_to is not None and price_from > price_to:
            raise ValidationError('Поле «Цена от» не может быть больше поля «Цена до».')
    except ValidationError as exc:
        warnings.append(str(exc))
        price_from_raw = ''
        price_to_raw = ''
        price_from = None
        price_to = None

    rating_from = None
    if rating_from_raw:
        try:
            rating_from = max(1, min(5, int(rating_from_raw)))
        except (TypeError, ValueError):
            warnings.append('Фильтр рейтинга должен быть числом от 1 до 5.')
            rating_from_raw = ''

    normalized_category_slug = ''
    if category_slug:
        try:
            normalized_category_slug = validate_slug(category_slug, 'Категория')
        except ValidationError:
            warnings.append('Некорректная категория в фильтре. Показываем все товары.')
            normalized_category_slug = ''

    stats = _review_stats_subquery()
    sort_options = _sort_options(stats)
    if sort not in sort_options:
        sort = 'newest'

    query = Product.query.join(Category).outerjoin(stats, stats.c.product_id == Product.id)

    if q:
        like = f'%{q}%'
        query = query.filter(
            or_(
                Product.name.ilike(like),
                Product.description.ilike(like),
                Category.name.ilike(like),
            )
        )

    if price_from is not None:
        query = query.filter(Product.price >= price_from)
    if price_to is not None:
        query = query.filter(Product.price <= price_to)
    if normalized_category_slug:
        query = query.filter(Category.slug == normalized_category_slug)
    if in_stock:
        query = query.filter(Product.stock > 0)
    if rating_from is not None:
        query = query.filter(func.coalesce(stats.c.avg_rating, 0) >= rating_from)

    products = query.order_by(*sort_options[sort]['order_by']).paginate(page=page, per_page=per_page, error_out=False)

    categories = Category.query.order_by(Category.name.asc()).all()
    category_counts = dict(
        db.session.query(Category.slug, func.count(Product.id))
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.slug)
        .all()
    )
    active_category = next((c for c in categories if c.slug == normalized_category_slug), None)

    return {
        'products': products,
        'categories': categories,
        'category_counts': category_counts,
        'active_category': active_category,
        'q': q,
        'price_from': price_from_raw,
        'price_to': price_to_raw,
        'category_slug': normalized_category_slug,
        'sort': sort,
        'sort_options': [(key, value['label']) for key, value in sort_options.items()],
        'in_stock': in_stock,
        'rating_from': rating_from_raw,
        'per_page': per_page,
        'per_page_options': per_page_options,
        'warnings': warnings,
    }
