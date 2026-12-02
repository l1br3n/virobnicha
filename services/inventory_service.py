import aiomysql
from database import queries


def calculate_retail_price(purchase_price, markup_percent):
    """Формула (3.1): Pr = Pp * (1 + M / 100)."""
    return round(float(purchase_price) * (1.0 + float(markup_percent) / 100.0), 2)


async def authenticate_user(pool, login, password):
    """Перевіряє логін і пароль; повертає словник користувача або None."""
    user = await queries.get_user_by_login(pool, login.strip())
    if not user:
        return None
    if user["password_hash"] != queries.hash_password(password):
        return None
    return user


async def save_product(pool, sku, name, category_id, unit, purchase_price, markup_percent, stock_qty, safety_stock, product_id=None):
    """Створює або оновлює товар з автоматичним перерахунком роздрібної ціни."""
    purchase_price = float(purchase_price)
    markup_percent = float(markup_percent)
    stock_qty = float(stock_qty)
    safety_stock = float(safety_stock)
    if purchase_price < 0 or markup_percent < 0 or stock_qty < 0 or safety_stock < 0:
        raise ValueError("Ціни, націнка та залишки не можуть бути від'ємними.")

    retail_price = calculate_retail_price(purchase_price, markup_percent)

    if product_id is None:
        return await queries.add_product(
            pool, sku, name, category_id, unit,
            purchase_price, markup_percent, retail_price,
            stock_qty, safety_stock,
        )
    await queries.update_product(
        pool, product_id, sku, name, category_id, unit,
        purchase_price, markup_percent, retail_price,
        stock_qty, safety_stock,
    )
    return product_id


async def register_purchase_invoice(pool, doc_number, supplier_id, receipt_date, items, note=""):
    """
    Проводить прибуткову накладну в єдиній транзакції:
    створює заголовок та позиції, оновлює залишок, закупівельну й роздрібну ціни.
    items: [{"product_id": int, "quantity": float, "batch_purchase_price": float}, ...]
    """
    if not items:
        raise ValueError("Додайте хоча б одну позицію до прибуткової накладної.")

    prepared = []
    total_amount = 0.0
    for item in items:
        qty = float(item["quantity"])
        price = float(item["batch_purchase_price"])
        if qty <= 0 or price < 0:
            raise ValueError("Кількість має бути > 0, а закупівельна ціна >= 0.")
        line_total = round(qty * price, 2)
        total_amount = round(total_amount + line_total, 2)
        prepared.append({
            "product_id": int(item["product_id"]),
            "quantity": qty,
            "batch_purchase_price": price,
            "line_total": line_total,
        })

    async with pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                await cursor.execute(
                    """
                    INSERT INTO purchase_invoices (doc_number, supplier_id, receipt_date, total_amount, note)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (doc_number.strip(), supplier_id, receipt_date, total_amount, note.strip()),
                )
                invoice_id = cursor.lastrowid

                for row in prepared:
                    await cursor.execute(
                        "SELECT markup_percent FROM products WHERE product_id = %s FOR UPDATE",
                        (row["product_id"],),
                    )
                    prod = await cursor.fetchone()
                    if not prod:
                        raise ValueError(f"Товар ID={row['product_id']} не знайдено.")

                    new_retail = calculate_retail_price(
                        row["batch_purchase_price"], prod["markup_percent"]
                    )

                    await cursor.execute(
                        """
                        INSERT INTO purchase_invoice_items (
                            invoice_id, product_id, quantity, batch_purchase_price, line_total
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            invoice_id,
                            row["product_id"],
                            row["quantity"],
                            row["batch_purchase_price"],
                            row["line_total"],
                        ),
                    )

                    await cursor.execute(
                        """
                        UPDATE products
                        SET stock_qty = stock_qty + %s,
                            purchase_price = %s,
                            retail_price = %s
                        WHERE product_id = %s
                        """,
                        (row["quantity"], row["batch_purchase_price"], new_retail, row["product_id"]),
                    )

            await conn.commit()
            return invoice_id
        except Exception:
            await conn.rollback()
            raise
