import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, os.pardir))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///' + os.path.join(BASE_DIR, 'app.db'))
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'products')
    ALLOWED_IMAGE_EXT = {'png', 'jpg', 'jpeg', 'webp'}
    MAX_IMAGE_SIZE = int(os.environ.get('MAX_IMAGE_SIZE', str(5 * 1024 * 1024)))
    MAX_CONTENT_LENGTH = int(os.environ.get('MAX_CONTENT_LENGTH', str(8 * 1024 * 1024)))
    IMAGE_MAX_DIMENSION = int(os.environ.get('IMAGE_MAX_DIMENSION', '1400'))
    DEFAULT_PRODUCT_IMAGE = os.environ.get('DEFAULT_PRODUCT_IMAGE', '/static/images/product-placeholder.svg')

    CATALOG_PER_PAGE = int(os.environ.get('CATALOG_PER_PAGE', '9'))
    CATALOG_PER_PAGE_OPTIONS = [9, 18, 27]
    NEWS_PER_PAGE = int(os.environ.get('NEWS_PER_PAGE', '6'))
    NEWS_PER_PAGE_OPTIONS = [6, 12, 18]
    ADMIN_PRODUCTS_PER_PAGE = int(os.environ.get('ADMIN_PRODUCTS_PER_PAGE', '10'))
    ADMIN_ORDERS_PER_PAGE = int(os.environ.get('ADMIN_ORDERS_PER_PAGE', '10'))
    ADMIN_NEWS_PER_PAGE = int(os.environ.get('ADMIN_NEWS_PER_PAGE', '10'))
    ADMIN_CALLBACKS_PER_PAGE = int(os.environ.get('ADMIN_CALLBACKS_PER_PAGE', '10'))
    ADMIN_PROMOCODES_PER_PAGE = int(os.environ.get('ADMIN_PROMOCODES_PER_PAGE', '10'))
    ACCOUNT_ORDERS_PER_PAGE = int(os.environ.get('ACCOUNT_ORDERS_PER_PAGE', '10'))
    NOTIFICATIONS_PER_PAGE = int(os.environ.get('NOTIFICATIONS_PER_PAGE', '15'))

    STORE_PHONE = os.environ.get('STORE_PHONE', '+7 (999) 123-45-67')
    STORE_VK_URL = os.environ.get('STORE_VK_URL', 'https://vk.com/club235153993')
    STORE_LAT = float(os.environ.get('STORE_LAT', '51.688125'))
    STORE_LON = float(os.environ.get('STORE_LON', '35.271882'))

    STORE_EMAIL = os.environ.get('STORE_EMAIL', '')

    MAIL_ENABLED = os.environ.get('MAIL_ENABLED', '0') in {'1', 'true', 'True'}
    MAIL_SUPPRESS_SEND = os.environ.get('MAIL_SUPPRESS_SEND', '0') in {'1', 'true', 'True'}
    MAIL_HOST = os.environ.get('MAIL_HOST', '')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', '587'))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', '1') not in {'0', 'false', 'False'}
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', os.environ.get('MAIL_USERNAME', 'no-reply@localhost'))
    MAIL_ADMIN_RECIPIENTS = [item.strip() for item in os.environ.get('MAIL_ADMIN_RECIPIENTS', os.environ.get('STORE_EMAIL', '')).split(',') if item.strip()]

    CSRF_ENABLED = os.environ.get('CSRF_ENABLED', '1') not in {'0', 'false', 'False'}

    AI_ASSISTANT_ENABLED = os.environ.get('AI_ASSISTANT_ENABLED', '1') not in {'0', 'false', 'False'}
    AI_PROVIDER = os.environ.get('AI_PROVIDER', 'ollama').strip().lower() or 'ollama'
    OLLAMA_BASE_URL = os.environ.get('OLLAMA_BASE_URL', 'http://localhost:11434/api').rstrip('/')
    OLLAMA_MODEL = os.environ.get('OLLAMA_MODEL', 'gemma3:4b')
    OLLAMA_TIMEOUT_SECONDS = int(os.environ.get('OLLAMA_TIMEOUT_SECONDS', '90'))
    AI_CONSULTANT_MAX_CANDIDATES = int(os.environ.get('AI_CONSULTANT_MAX_CANDIDATES', '12'))
    AI_CONSULTANT_HISTORY_MESSAGES = int(os.environ.get('AI_CONSULTANT_HISTORY_MESSAGES', '8'))

    GUEST_CHECKOUT_USERNAME = os.environ.get('GUEST_CHECKOUT_USERNAME', '__guest_checkout__')

    LOG_DIR = os.environ.get('LOG_DIR', os.path.join(PROJECT_ROOT, 'logs'))
    LOG_FILE = os.environ.get('LOG_FILE', 'app.log')
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
    LOG_MAX_BYTES = int(os.environ.get('LOG_MAX_BYTES', str(1 * 1024 * 1024)))
    LOG_BACKUP_COUNT = int(os.environ.get('LOG_BACKUP_COUNT', '5'))
    ENABLE_FILE_LOGGING = os.environ.get('ENABLE_FILE_LOGGING', '1') not in {'0', 'false', 'False'}
