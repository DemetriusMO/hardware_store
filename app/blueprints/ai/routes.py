from flask import current_app, flash, render_template, request, session

from . import ai_bp
from ...services.ai_service import get_consultation
from ...validation import ValidationError, validate_optional_text


HISTORY_SESSION_KEY = 'ai_consultant_history'


def _get_history() -> list[dict]:
    history = session.get(HISTORY_SESSION_KEY, [])
    if not isinstance(history, list):
        return []
    cleaned: list[dict] = []
    for item in history:
        if not isinstance(item, dict):
            continue
        role = 'assistant' if item.get('role') == 'assistant' else 'user'
        text = validate_optional_text(item.get('text'), max_len=2000)
        if text:
            cleaned.append({'role': role, 'text': text})
    return cleaned[-12:]


@ai_bp.route('/assistant', methods=['GET', 'POST'])
def assistant():
    if not current_app.config.get('AI_ASSISTANT_ENABLED', True) and request.method == 'GET':
        flash('AI-консультант сейчас работает только в локальном демонстрационном режиме.', 'warning')

    history = _get_history()
    result = None
    question = (request.args.get('q') or '').strip()

    if request.method == 'POST':
        action = (request.form.get('action') or '').strip().lower()
        if action == 'clear':
            session.pop(HISTORY_SESSION_KEY, None)
            session.modified = True
            flash('История AI-консультанта очищена.', 'success')
            history = []
        elif action == 'delete_message':
            raw_index = (request.form.get('message_index') or '').strip()
            try:
                index = int(raw_index)
            except (TypeError, ValueError):
                flash('Не удалось определить сообщение для удаления.', 'warning')
            else:
                if 0 <= index < len(history):
                    deleted = history.pop(index)
                    session[HISTORY_SESSION_KEY] = history[-12:]
                    session.modified = True
                    label = 'ответ консультанта' if deleted.get('role') == 'assistant' else 'ваш запрос'
                    flash(f'Удалено: {label}.', 'success')
                else:
                    flash('Сообщение для удаления не найдено.', 'warning')
        else:
            question = (request.form.get('question') or '').strip()
            try:
                result = get_consultation(question, history=history)
            except ValidationError as exc:
                flash(str(exc), 'warning')
            else:
                history.append({'role': 'user', 'text': question})
                history.append({'role': 'assistant', 'text': result.answer})
                session[HISTORY_SESSION_KEY] = history[-12:]
                session.modified = True
                current_app.logger.info('AI-консультант обработал запрос: %s', question[:120])
    elif question:
        try:
            result = get_consultation(question, history=history)
        except ValidationError as exc:
            flash(str(exc), 'warning')

    return render_template(
        'ai_assistant.html',
        history=history,
        result=result,
        question=question,
        ai_enabled=bool(current_app.config.get('AI_ASSISTANT_ENABLED', True)),
        ai_provider=(current_app.config.get('AI_PROVIDER') or 'ollama'),
        ollama_model=(current_app.config.get('OLLAMA_MODEL') or 'gemma3:4b'),
    )
