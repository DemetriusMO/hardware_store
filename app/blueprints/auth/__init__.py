from flask import Blueprint

# Blueprint "auth"
auth_bp = Blueprint(
    "auth",
    __name__,
    template_folder="../../templates"
)

# ВАЖНО: чтобы маршруты зарегистрировались
from . import routes  # noqa: F401,E402
