from flask import Blueprint

# Создаём blueprint "main"
main_bp = Blueprint(
    "main",
    __name__,
    template_folder="../../templates",
)

# ВАЖНО: импортируем routes ПОСЛЕ создания main_bp,
# чтобы зарегистрировались маршруты @main_bp.route(...)
from . import routes  # noqa: F401,E402
