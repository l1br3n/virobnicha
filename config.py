import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

# Підключення до MySQL (.env або значення за замовчуванням)
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "db": os.getenv("DB_NAME", "fop_forysyak_db"),
    "charset": "utf8mb4",
}

COMPANY_NAME = "ФОП Форисяк Володимир Васильович"

# Ролі користувачів
ROLE_ADMIN = "адміністратор"
ROLE_SELLER = "продавець-консультант"

# Дозволені вкладки/дії для ролей
ROLE_PERMISSIONS = {
    ROLE_ADMIN: {
        "catalog_view", "catalog_edit", "suppliers_manage",
        "invoices_manage", "sales_create", "sales_view",
        "analytics_view", "export_reports", "users_manage",
    },
    ROLE_SELLER: {
        "catalog_view", "sales_create",
    },
}

# Константи довідників та аналітики
UNITS = ("шт.", "м", "пог. м", "кг", "уп.")
PAYMENT_METHODS = ("готівка", "безготівковий розрахунок")

DEFAULT_DEMAND_DAYS = 30
ILLIQUID_DAYS = 60
ABC_A_LIMIT = 80.0
ABC_B_LIMIT = 95.0
