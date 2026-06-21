from flask import Blueprint

orders_bp = Blueprint(
    "orders",
    __name__,
    template_folder="../../templates"
)

# Важно: чтобы зарегистрировались маршруты
from . import routes  # noqa: F401,E402

