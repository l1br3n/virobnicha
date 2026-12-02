import hashlib
import aiomysql


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# --- Користувачі ---

async def get_user_by_login(pool, login):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                "SELECT user_id, full_name, login, password_hash, role FROM users WHERE login = %s",
                (login,),
            )
            return await cursor.fetchone()


async def get_all_users(pool):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute("SELECT user_id, full_name, login, role FROM users ORDER BY full_name")
            return await cursor.fetchall()


async def add_user(pool, full_name, login, password, role):
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                "INSERT INTO users (full_name, login, password_hash, role) VALUES (%s, %s, %s, %s)",
                (full_name, login, hash_password(password), role),
            )
            await conn.commit()
            return cursor.lastrowid


# --- Категорії ---

async def get_all_categories(pool):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute("SELECT category_id, name, description FROM categories ORDER BY name")
            return await cursor.fetchall()


async def add_category(pool, name, description=""):
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                "INSERT INTO categories (name, description) VALUES (%s, %s)",
                (name, description),
            )
            await conn.commit()
            return cursor.lastrowid


# --- Постачальники ---

async def get_all_suppliers(pool):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                "SELECT supplier_id, name, contact_person, phone, email, avg_delivery_days FROM suppliers ORDER BY name"
            )
            return await cursor.fetchall()


async def search_suppliers(pool, search_term):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            like = f"%{search_term}%"
            await cursor.execute(
                """
                SELECT supplier_id, name, contact_person, phone, email, avg_delivery_days
                FROM suppliers
                WHERE name LIKE %s OR phone LIKE %s
                ORDER BY name
                """,
                (like, like),
            )
            return await cursor.fetchall()


async def add_supplier(pool, name, contact_person, phone, email, avg_delivery_days):
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                """
                INSERT INTO suppliers (name, contact_person, phone, email, avg_delivery_days)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (name, contact_person, phone, email, avg_delivery_days),
            )
            await conn.commit()
            return cursor.lastrowid


# --- Товари ---

async def get_all_products(pool, category_id=None, stock_state="all", sort_by="p.name ASC"):
    allowed_sorts = {
        "name_asc": "p.name ASC",
        "name_desc": "p.name DESC",
        "price_asc": "p.retail_price ASC",
        "price_desc": "p.retail_price DESC",
        "stock_asc": "p.stock_qty ASC",
        "stock_desc": "p.stock_qty DESC",
    }
    order_sql = allowed_sorts.get(sort_by, "p.name ASC")

    sql = """
        SELECT p.product_id, p.sku, p.name, p.category_id, c.name AS category_name,
               p.unit, p.purchase_price, p.markup_percent, p.retail_price,
               p.stock_qty, p.safety_stock, p.last_sale_date
        FROM products p
        JOIN categories c ON p.category_id = c.category_id
        WHERE 1=1
    """
    params = []

    if category_id is not None:
        sql += " AND p.category_id = %s"
        params.append(category_id)
    if stock_state == "in_stock":
        sql += " AND p.stock_qty > 0"
    elif stock_state == "out_of_stock":
        sql += " AND p.stock_qty <= 0"
    elif stock_state == "low":
        sql += " AND p.stock_qty <= p.safety_stock"

    sql += f" ORDER BY {order_sql}"

    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(sql, params)
            return await cursor.fetchall()


async def search_products(pool, search_term):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            like = f"%{search_term}%"
            await cursor.execute(
                """
                SELECT p.product_id, p.sku, p.name, p.category_id, c.name AS category_name,
                       p.unit, p.purchase_price, p.markup_percent, p.retail_price,
                       p.stock_qty, p.safety_stock, p.last_sale_date
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                WHERE p.sku LIKE %s OR p.name LIKE %s
                ORDER BY p.name
                """,
                (like, like),
            )
            return await cursor.fetchall()


async def add_product(pool, sku, name, category_id, unit, purchase_price, markup_percent, retail_price, stock_qty, safety_stock):
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                """
                INSERT INTO products (
                    sku, name, category_id, unit, purchase_price,
                    markup_percent, retail_price, stock_qty, safety_stock
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (sku, name, category_id, unit, purchase_price, markup_percent, retail_price, stock_qty, safety_stock),
            )
            await conn.commit()
            return cursor.lastrowid


async def update_product(pool, product_id, sku, name, category_id, unit, purchase_price, markup_percent, retail_price, stock_qty, safety_stock):
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                """
                UPDATE products
                SET sku=%s, name=%s, category_id=%s, unit=%s, purchase_price=%s,
                    markup_percent=%s, retail_price=%s, stock_qty=%s, safety_stock=%s
                WHERE product_id=%s
                """,
                (sku, name, category_id, unit, purchase_price, markup_percent, retail_price, stock_qty, safety_stock, product_id),
            )
            await conn.commit()


async def delete_product(pool, product_id):
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
            await conn.commit()


# --- Прибуткові накладні ---

async def get_purchase_invoices(pool, date_from=None, date_to=None, supplier_id=None, doc_number=""):
    sql = """
        SELECT pi.invoice_id, pi.doc_number, pi.supplier_id, s.name AS supplier_name,
               pi.receipt_date, pi.total_amount, pi.note
        FROM purchase_invoices pi
        JOIN suppliers s ON pi.supplier_id = s.supplier_id
        WHERE 1=1
    """
    params = []
    if date_from:
        sql += " AND pi.receipt_date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND pi.receipt_date <= %s"
        params.append(date_to)
    if supplier_id:
        sql += " AND pi.supplier_id = %s"
        params.append(supplier_id)
    if doc_number:
        sql += " AND pi.doc_number LIKE %s"
        params.append(f"%{doc_number}%")
    sql += " ORDER BY pi.receipt_date DESC, pi.invoice_id DESC"

    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(sql, params)
            return await cursor.fetchall()


async def get_invoice_items(pool, invoice_id):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                """
                SELECT pii.item_id, p.sku, p.name AS product_name, p.unit,
                       pii.quantity, pii.batch_purchase_price, pii.line_total
                FROM purchase_invoice_items pii
                JOIN products p ON pii.product_id = p.product_id
                WHERE pii.invoice_id = %s
                """,
                (invoice_id,),
            )
            return await cursor.fetchall()


# --- Продажі (чеки) ---

async def get_sales(pool, date_from=None, date_to=None, payment_method=None):
    sql = """
        SELECT s.sale_id, s.sale_datetime, u.full_name AS cashier_name,
               s.payment_method, s.total_amount, s.gross_profit
        FROM sales s
        JOIN users u ON s.user_id = u.user_id
        WHERE 1=1
    """
    params = []
    if date_from:
        sql += " AND DATE(s.sale_datetime) >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND DATE(s.sale_datetime) <= %s"
        params.append(date_to)
    if payment_method:
        sql += " AND s.payment_method = %s"
        params.append(payment_method)
    sql += " ORDER BY s.sale_datetime DESC, s.sale_id DESC"

    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(sql, params)
            return await cursor.fetchall()


async def get_sale_items(pool, sale_id):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                """
                SELECT si.item_id, p.sku, p.name AS product_name, p.unit,
                       si.quantity, si.sale_price, si.purchase_price_at_sale, si.line_total
                FROM sale_items si
                JOIN products p ON si.product_id = p.product_id
                WHERE si.sale_id = %s
                """,
                (sale_id,),
            )
            return await cursor.fetchall()


# --- Аналітичні запити ---

async def get_abc_sales_data(pool, date_from, date_to):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                """
                SELECT p.product_id, p.sku, p.name, c.name AS category_name, p.unit,
                       SUM(si.quantity) AS sold_qty, SUM(si.line_total) AS revenue
                FROM sale_items si
                JOIN sales s ON si.sale_id = s.sale_id
                JOIN products p ON si.product_id = p.product_id
                JOIN categories c ON p.category_id = c.category_id
                WHERE DATE(s.sale_datetime) BETWEEN %s AND %s
                GROUP BY p.product_id, p.sku, p.name, c.name, p.unit
                ORDER BY revenue DESC
                """,
                (date_from, date_to),
            )
            return await cursor.fetchall()


async def get_demand_data(pool, days_t=30):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                """
                SELECT p.product_id, p.sku, p.name, c.name AS category_name, p.unit,
                       p.purchase_price, p.retail_price, p.stock_qty, p.safety_stock,
                       COALESCE(sales_agg.sold_qty, 0) AS sold_qty,
                       sup.supplier_id, sup.supplier_name,
                       COALESCE(sup.avg_delivery_days, 0) AS avg_delivery_days
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                LEFT JOIN (
                    SELECT si.product_id, SUM(si.quantity) AS sold_qty
                    FROM sale_items si
                    JOIN sales s ON si.sale_id = s.sale_id
                    WHERE DATE(s.sale_datetime) >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                    GROUP BY si.product_id
                ) sales_agg ON sales_agg.product_id = p.product_id
                LEFT JOIN (
                    SELECT pii.product_id, s.supplier_id, s.name AS supplier_name, s.avg_delivery_days
                    FROM purchase_invoice_items pii
                    JOIN purchase_invoices pi ON pi.invoice_id = pii.invoice_id
                    JOIN suppliers s ON s.supplier_id = pi.supplier_id
                    WHERE pii.item_id = (
                        SELECT pii2.item_id
                        FROM purchase_invoice_items pii2
                        JOIN purchase_invoices pi2 ON pi2.invoice_id = pii2.invoice_id
                        WHERE pii2.product_id = pii.product_id
                        ORDER BY pi2.receipt_date DESC, pii2.item_id DESC
                        LIMIT 1
                    )
                ) sup ON sup.product_id = p.product_id
                ORDER BY p.name
                """,
                (days_t,),
            )
            return await cursor.fetchall()


async def get_financial_by_category(pool, date_from, date_to):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                """
                SELECT c.name AS category_name,
                       COUNT(DISTINCT s.sale_id) AS receipts_count,
                       SUM(si.quantity) AS total_qty,
                       SUM(si.line_total) AS total_revenue,
                       SUM(si.purchase_price_at_sale * si.quantity) AS total_cost,
                       SUM((si.sale_price - si.purchase_price_at_sale) * si.quantity) AS gross_profit
                FROM sale_items si
                JOIN sales s ON si.sale_id = s.sale_id
                JOIN products p ON si.product_id = p.product_id
                JOIN categories c ON p.category_id = c.category_id
                WHERE DATE(s.sale_datetime) BETWEEN %s AND %s
                GROUP BY c.category_id, c.name
                ORDER BY total_revenue DESC
                """,
                (date_from, date_to),
            )
            return await cursor.fetchall()


async def get_sales_dynamics(pool, date_from, date_to, by_month=False):
    fmt = "%Y-%m" if by_month else "%Y-%m-%d"
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                f"""
                SELECT DATE_FORMAT(s.sale_datetime, '{fmt}') AS period_label,
                       COUNT(s.sale_id) AS receipts_count,
                       SUM(s.total_amount) AS total_revenue,
                       SUM(s.gross_profit) AS gross_profit
                FROM sales s
                WHERE DATE(s.sale_datetime) BETWEEN %s AND %s
                GROUP BY period_label
                ORDER BY period_label ASC
                """,
                (date_from, date_to),
            )
            return await cursor.fetchall()


async def get_illiquid_products(pool, days_threshold=60):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(
                """
                SELECT p.product_id, p.sku, p.name, c.name AS category_name, p.unit,
                       p.stock_qty, p.purchase_price,
                       ROUND(p.stock_qty * p.purchase_price, 2) AS frozen_amount,
                       p.last_sale_date,
                       DATEDIFF(CURDATE(), p.last_sale_date) AS days_without_sale
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                WHERE p.stock_qty > 0
                  AND p.last_sale_date IS NOT NULL
                  AND DATEDIFF(CURDATE(), p.last_sale_date) > %s
                ORDER BY frozen_amount DESC
                """,
                (days_threshold,),
            )
            return await cursor.fetchall()


async def get_supplier_comparison(pool, product_id=None):
    sql = """
        SELECT s.name AS supplier_name, s.avg_delivery_days,
               p.sku, p.name AS product_name, p.unit,
               MIN(pii.batch_purchase_price) AS min_price,
               ROUND(AVG(pii.batch_purchase_price), 2) AS avg_price,
               SUM(pii.quantity) AS total_qty,
               SUM(pii.line_total) AS total_amount
        FROM purchase_invoice_items pii
        JOIN purchase_invoices pi ON pii.invoice_id = pi.invoice_id
        JOIN suppliers s ON pi.supplier_id = s.supplier_id
        JOIN products p ON pii.product_id = p.product_id
    """
    params = []
    if product_id is not None:
        sql += " WHERE p.product_id = %s"
        params.append(product_id)
    sql += " GROUP BY s.supplier_id, s.name, s.avg_delivery_days, p.product_id, p.sku, p.name, p.unit ORDER BY p.name, min_price"

    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cursor:
            await cursor.execute(sql, params)
            return await cursor.fetchall()
