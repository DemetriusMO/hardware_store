from flask import Blueprint

admin_bp = Blueprint(
    "admin",                      # ВАЖНО: имя blueprint именно "admin"
    __name__,
    template_folder="../../templates"
)

# ВАЖНО: импорт routes ПОСЛЕ создания admin_bp
from . import routes  # noqa: F401,E402


