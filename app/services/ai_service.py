from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable
from urllib import error as urlerror
from urllib import request as urlrequest

from flask import current_app
from sqlalchemy import or_

from ..models import Category, Product
from ..validation import ValidationError, validate_optional_text

WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁё0-9]{2,}")
UPPER_BUDGET_RE = re.compile(r"(?:до|не\s*дороже|не\s*выше|max)\s*(\d+[\d\s.,]*)", re.IGNORECASE)
LOWER_BUDGET_RE = re.compile(r"(?:от|не\s*дешевле|min)\s*(\d+[\d\s.,]*)", re.IGNORECASE)
RANGE_BUDGET_RE = re.compile(r"(?:от\s*(\d+[\d\s.,]*)\s*(?:до|-|—)\s*(\d+[\d\s.,]*))", re.IGNORECASE)

STORE_TOPIC_KEYWORDS = {
    'товар', 'товары', 'каталог', 'цена', 'цены', 'стоимость', 'бюджет', 'наличие', 'магазин', 'хозмаркет',
    'заказ', 'заказы', 'доставка', 'самовывоз', 'оплата', 'оплатить', 'возврат', 'обмен', 'скидка', 'скидки',
    'промокод', 'промокоды', 'новости', 'контакты', 'адрес', 'режим', 'работы', 'гарантия', 'отзыв', 'отзывы',
    'избранное', 'корзина', 'покупка', 'купить', 'подобрать', 'подбери', 'подскажи', 'посоветуй', 'подбор',
    'инструмент', 'ремонт', 'уборка', 'кухня', 'ванная', 'сад', 'огород', 'посуда', 'грунт', 'кисть', 'лампа',
    'сантехника', 'счетчик', 'щетка', 'терка', 'сковорода', 'клей', 'стремянка', 'горшок', 'рассада',
}

ALLOWED_QUESTION_PATTERNS = (
    'есть ли', 'сколько стоит', 'что посоветуешь', 'что выбрать', 'подбери', 'подберите', 'посоветуй',
    'посоветуйте', 'покажи', 'покажите', 'нужен', 'нужна', 'нужны', 'ищу', 'хочу купить', 'есть в наличии',
    'какая цена', 'какие товары', 'какой товар', 'подойдет ли', 'можно ли заказать', 'как оформить',
    'как заказать', 'как оплатить', 'как получить', 'как вернуть',
)


@dataclass
class AIRecommendation:
    product: Product
    reason: str


@dataclass
class AIConsultantResult:
    answer: str
    recommendations: list[AIRecommendation]
    mode: str
    note: str | None = None
    follow_up: str | None = None
    candidate_count: int = 0


def _normalize_price(raw: str | None) -> Decimal | None:
    if not raw:
        return None
    cleaned = str(raw).replace(' ', '').replace(',', '.')
    try:
        value = Decimal(cleaned)
    except Exception:
        return None
    if value < 0:
        return None
    return value


def _extract_budget(question: str) -> tuple[Decimal | None, Decimal | None]:
    min_price = None
    max_price = None

    range_match = RANGE_BUDGET_RE.search(question)
    if range_match:
        min_price = _normalize_price(range_match.group(1))
        max_price = _normalize_price(range_match.group(2))
        return min_price, max_price

    upper = UPPER_BUDGET_RE.search(question)
    lower = LOWER_BUDGET_RE.search(question)
    if upper:
        max_price = _normalize_price(upper.group(1))
    if lower:
        min_price = _normalize_price(lower.group(1))
    return min_price, max_price


def _extract_keywords(question: str) -> list[str]:
    words = [word.lower() for word in WORD_RE.findall(question)]
    stopwords = {
        'для', 'или', 'как', 'что', 'это', 'мне', 'нужен', 'нужна', 'нужны', 'подбери', 'посоветуй',
        'товар', 'товары', 'есть', 'хочу', 'надо', 'чтобы', 'the', 'and', 'with', 'tool', 'tools',
        'бюджет', 'цена', 'стоимость', 'недорого', 'дешево', 'дорого', 'лучше', 'какой', 'какие',
        'пожалуйста', 'подскажешь', 'посоветуешь', 'нужно', 'ищу', 'подбор',
    }
    result: list[str] = []
    for word in words:
        if word in stopwords or len(word) < 2:
            continue
        if word not in result:
            result.append(word)
    return result[:10]


def _strict_catalog_matches(question: str, keywords: list[str]) -> list[Product]:
    query = Product.query.join(Category)
    like_conditions = []
    for word in keywords:
        pattern = f'%{word}%'
        like_conditions.extend([
            Product.name.ilike(pattern),
            Product.description.ilike(pattern),
            Category.name.ilike(pattern),
        ])
    if like_conditions:
        query = query.filter(or_(*like_conditions))
    else:
        return []
    return query.limit(12).all()


def _is_store_related(question: str) -> bool:
    lowered = question.lower().strip()
    if not lowered:
        return False

    keywords = _extract_keywords(question)
    if any(word in STORE_TOPIC_KEYWORDS for word in keywords):
        return True

    if any(pattern in lowered for pattern in ALLOWED_QUESTION_PATTERNS):
        return True

    strict_matches = _strict_catalog_matches(question, keywords)
    if strict_matches:
        scored = [
            _candidate_score(product, question, keywords)
            for product in strict_matches
        ]
        if scored and max(scored) >= 6:
            return True

    return False


def _refusal_result() -> AIConsultantResult:
    return AIConsultantResult(
        answer=(
            'Я консультирую только по товарам нашего магазина и вопросам, связанным с магазином: '
            'каталог, наличие, цены, доставка, оплата, заказы, скидки и похожие темы. '
            'На другие темы я не отвечаю.'
        ),
        recommendations=[],
        mode='policy_refusal',
        note='Запрос не относится к товарам магазина или работе магазина.',
        follow_up='Спросите меня о товаре, категории, цене, наличии, доставке или заказе.',
        candidate_count=0,
    )


def _candidate_score(product: Product, question: str, keywords: Iterable[str]) -> int:
    question_lower = question.lower()
    text_name = (product.name or '').lower()
    text_desc = (product.description or '').lower()
    text_category = (product.category.name if product.category else '').lower()
    combined = f"{text_name} {text_desc} {text_category}"

    score = 0
    for word in keywords:
        if word in text_name:
            score += 6
        if word in text_category:
            score += 4
        if word in text_desc:
            score += 2

    if product.stock and product.stock > 0:
        score += 2
    if product.reviews_count:
        score += min(product.reviews_count, 5)
    score += int(product.average_rating)

    semantic_rules = [
        ('уборк', ['щет', 'губк', 'ведр', 'тряп', 'швабр', 'моющ']),
        ('кухн', ['кух', 'мойк', 'раков', 'губк', 'моющ']),
        ('ванн', ['ванн', 'раков', 'сантех', 'смес', 'труб']),
        ('ремонт', ['молот', 'отверт', 'инстру', 'крепеж']),
    ]
    for anchor, tokens in semantic_rules:
        if anchor in question_lower and any(token in combined for token in tokens):
            score += 3

    return score


def find_candidate_products(question: str, limit: int | None = None) -> list[Product]:
    limit = limit or current_app.config.get('AI_CONSULTANT_MAX_CANDIDATES', 12)
    min_price, max_price = _extract_budget(question)
    keywords = _extract_keywords(question)

    query = Product.query.join(Category)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    if keywords:
        like_conditions = []
        for word in keywords:
            pattern = f'%{word}%'
            like_conditions.extend([
                Product.name.ilike(pattern),
                Product.description.ilike(pattern),
                Category.name.ilike(pattern),
            ])
        query = query.filter(or_(*like_conditions))

    products = query.order_by(Product.stock.desc(), Product.id.desc()).limit(max(limit * 3, 18)).all()
    if not products:
        products = Product.query.join(Category).order_by(Product.stock.desc(), Product.id.desc()).limit(max(limit * 2, 12)).all()

    products = sorted(
        products,
        key=lambda item: (_candidate_score(item, question, keywords), item.stock or 0, item.id),
        reverse=True,
    )
    return products[:limit]


def _serialize_products(products: Iterable[Product]) -> list[dict]:
    serialized: list[dict] = []
    for product in products:
        serialized.append({
            'id': product.id,
            'name': product.name,
            'category': product.category.name if product.category else '',
            'price': f'{Decimal(product.price):.2f}',
            'stock': int(product.stock or 0),
            'rating': f'{product.average_rating}',
            'reviews_count': int(product.reviews_count),
            'description': (product.description or '')[:220],
        })
    return serialized


def _make_local_recommendations(candidates: list[Product], question: str) -> list[AIRecommendation]:
    recommendations: list[AIRecommendation] = []
    lowered_question = question.lower()
    for index, product in enumerate(candidates[:4], start=1):
        reasons = []
        if product.stock and product.stock > 0:
            reasons.append('есть в наличии')
        else:
            reasons.append('сейчас нет в наличии, но товар близок по смыслу запроса')
        if product.reviews_count:
            reasons.append(f'рейтинг {product.average_rating} при {product.reviews_count} отзывах')
        if product.category:
            reasons.append(f'категория: {product.category.name.lower()}')
        if 'до ' in lowered_question or 'от ' in lowered_question:
            reasons.append(f'цена {Decimal(product.price):.2f} ₽')
        recommendations.append(AIRecommendation(product=product, reason=f'Вариант {index}: ' + ', '.join(reasons) + '.'))
    return recommendations


def _local_consultation(question: str, candidates: list[Product], note: str | None = None) -> AIConsultantResult:
    if not candidates:
        return AIConsultantResult(
            answer='Сейчас я не нашёл подходящих товаров в каталоге. Попробуйте уточнить задачу: назначение, категорию или бюджет.',
            recommendations=[],
            mode='fallback',
            note=note or 'Показан локальный подбор по каталогу.',
            follow_up='Опишите, где будете использовать товар и какой у вас бюджет.',
            candidate_count=0,
        )

    recommendations = _make_local_recommendations(candidates, question)
    return AIConsultantResult(
        answer='Я подобрал несколько товаров из каталога, которые ближе всего к вашему запросу. Сначала посмотрите на первые позиции — они лучше всего совпали по названию, описанию, категории и наличию.',
        recommendations=recommendations,
        mode='fallback',
        note=note or f"Сейчас используется локальный режим подбора. Проверьте, что Ollama запущен и модель {(current_app.config.get('OLLAMA_MODEL') or 'gemma3:4b')} доступна.",
        follow_up='Могу точнее подобрать товары, если укажете бюджет, место использования или важные свойства.',
        candidate_count=len(candidates),
    )


def _extract_message_content(payload: dict) -> str:
    message = payload.get('message') or {}
    content = message.get('content')
    if isinstance(content, str) and content.strip():
        return content.strip()
    raise RuntimeError('Ollama вернул ответ без текста.')


def _call_ollama_text(question: str, candidates: list[Product], history: list[dict] | None = None) -> str:
    model = (current_app.config.get('OLLAMA_MODEL') or 'gemma3:4b').strip() or 'gemma3:4b'
    base_url = (current_app.config.get('OLLAMA_BASE_URL') or 'http://localhost:11434/api').rstrip('/')
    timeout = int(current_app.config.get('OLLAMA_TIMEOUT_SECONDS', 90) or 90)

    catalog_payload = json.dumps(_serialize_products(candidates[:8]), ensure_ascii=False)
    conversation_tail = history[-int(current_app.config.get('AI_CONSULTANT_HISTORY_MESSAGES', 6) or 6):] if history else []

    messages = [
        {
            'role': 'system',
            'content': (
                'Ты — AI-консультант интернет-магазина хозтоваров «ХозМаркет». '
                'Отвечай только по-русски. Разрешены только вопросы о товарах магазина и работе магазина: каталог, цены, наличие, заказы, доставка, оплата, скидки, отзывы, контакты, новости. '
                'Если вопрос не относится к товарам или магазину, вежливо откажись и предложи задать вопрос по каталогу или заказу. '
                'Используй только товары из переданного списка. Не выдумывай товары, цены, наличие и характеристики. '
                'Дай короткий полезный ответ на 3–5 предложений и в конце задай один уточняющий вопрос, если это поможет сузить выбор.'
            ),
        }
    ]

    for message in conversation_tail:
        role = 'assistant' if message.get('role') == 'assistant' else 'user'
        text = (message.get('text') or '').strip()
        if text:
            messages.append({'role': role, 'content': text})

    user_prompt = (
        'Запрос пользователя:\n'
        f'{question.strip()}\n\n'
        'Список подходящих товаров (JSON):\n'
        f'{catalog_payload}\n\n'
        'Сначала определи, относится ли запрос к товарам магазина или работе магазина. '
        'Если нет — откажись в одном коротком абзаце без советов на постороннюю тему. '
        'Если да — кратко посоветуй, что лучше выбрать. Если товаров мало или они подходят неидеально, честно скажи об этом. '
        'Не перечисляй ID и не используй JSON в ответе.'
    )
    messages.append({'role': 'user', 'content': user_prompt})

    payload = {
        'model': model,
        'messages': messages,
        'stream': False,
        'think': False,
        'options': {'temperature': 0.2},
    }

    http_request = urlrequest.Request(
        url=f'{base_url}/chat',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )

    try:
        with urlrequest.urlopen(http_request, timeout=timeout) as response:
            raw = response.read().decode('utf-8')
    except urlerror.HTTPError as exc:
        details = exc.read().decode('utf-8', errors='ignore')
        raise RuntimeError(f'Ollama вернул ошибку {exc.code}: {details[:300]}') from exc
    except urlerror.URLError as exc:
        raise RuntimeError(f'Не удалось подключиться к Ollama: {exc.reason}') from exc

    response_payload = json.loads(raw)
    return _extract_message_content(response_payload)


def get_consultation(question: str, history: list[dict] | None = None) -> AIConsultantResult:
    normalized_question = validate_optional_text(question, max_len=600)
    if not normalized_question:
        raise ValidationError('Введите вопрос для AI-консультанта.')

    if not _is_store_related(normalized_question):
        return _refusal_result()

    candidates = find_candidate_products(normalized_question)

    if not current_app.config.get('AI_ASSISTANT_ENABLED', True):
        return _local_consultation(
            normalized_question,
            candidates,
            note='AI-консультант отключён в конфигурации. Показан локальный режим подбора.',
        )

    try:
        answer = _call_ollama_text(normalized_question, candidates, history=history)
        recommendations = _make_local_recommendations(candidates, normalized_question)
        return AIConsultantResult(
            answer=validate_optional_text(answer, max_len=2000) or 'Я подобрал несколько товаров из каталога.',
            recommendations=recommendations,
            mode='ollama',
            note='Ответ сгенерирован локальной моделью через Ollama.',
            follow_up='Если хотите, уточните бюджет, место использования или желаемую категорию, и я сужу подбор.',
            candidate_count=len(candidates),
        )
    except Exception as exc:
        current_app.logger.warning('AI-консультант перешёл в локальный режим: %s', exc)
        return _local_consultation(
            normalized_question,
            candidates,
            note=f"Не удалось получить ответ от Ollama, поэтому показан локальный подбор по каталогу. Проверьте, что Ollama запущен и модель {(current_app.config.get('OLLAMA_MODEL') or 'gemma3:4b')} установлена.",
        )
