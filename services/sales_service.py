import aiomysql


def calculate_gross_profit(items):
    """Формула (3.2): G = sum((Pr_i - Pp_i) * Q_i)."""
    return round(
        sum((float(i["sale_price"]) - float(i["purchase_price_at_sale"])) * float(i["quantity"]) for i in items),
        2,
    )


async def register_sale(pool, user_id, payment_method, items):
    """
    Оформлює чек реалізації в єдиній транзакції:
    перевіряє залишок на складі, фіксує продаж, списує товари та оновлює дату останнього продажу.
    items: [{"product_id": int, "quantity": float, "sale_price": float | None}, ...]
    """
    if not items:
        raise ValueError("Чек не може бути порожнім.")

    async with pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                prepared = []
                total_amount = 0.0

                for item in items:
                    product_id = int(item["product_id"])
                    qty = float(item["quantity"])
                    if qty <= 0:
                        raise ValueError("Кількість товару для продажу має бути більшою за 0.")

                    await cursor.execute(
                        """
                        SELECT product_id, name, purchase_price, retail_price, stock_qty
                        FROM products
                        WHERE product_id = %s
                        FOR UPDATE
                        """,
                        (product_id,),
                    )
                    prod = await cursor.fetchone()
                    if not prod:
                        raise ValueError(f"Товар ID={product_id} не знайдено.")

                    available = float(prod["stock_qty"])
                    if available < qty:
                        raise ValueError(
                            f"Недостатньо товару «{prod['name']}» на складі (доступно: {available:g})."
                        )

                    sale_price = (
                        float(item["sale_price"])
                        if item.get("sale_price") is not None
                        else float(prod["retail_price"])
                    )
                    if sale_price < 0:
                        raise ValueError("Ціна продажу не може бути від'ємною.")

                    line_total = round(qty * sale_price, 2)
                    total_amount = round(total_amount + line_total, 2)
                    prepared.append({
                        "product_id": product_id,
                        "quantity": qty,
                        "sale_price": sale_price,
                        "purchase_price_at_sale": float(prod["purchase_price"]),
                        "line_total": line_total,
                    })

                gross_profit = calculate_gross_profit(prepared)

                await cursor.execute(
                    """
                    INSERT INTO sales (sale_datetime, user_id, payment_method, total_amount, gross_profit)
                    VALUES (NOW(), %s, %s, %s, %s)
                    """,
                    (user_id, payment_method, total_amount, gross_profit),
                )
                sale_id = cursor.lastrowid

                for row in prepared:
                    await cursor.execute(
                        """
                        INSERT INTO sale_items (
                            sale_id, product_id, quantity, sale_price, purchase_price_at_sale, line_total
                        )
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            sale_id,
                            row["product_id"],
                            row["quantity"],
                            row["sale_price"],
                            row["purchase_price_at_sale"],
                            row["line_total"],
                        ),
                    )
                    await cursor.execute(
                        """
                        UPDATE products
                        SET stock_qty = stock_qty - %s,
                            last_sale_date = CURDATE()
                        WHERE product_id = %s
                        """,
                        (row["quantity"], row["product_id"]),
                    )

            await conn.commit()
            return sale_id
        except Exception:
            await conn.rollback()
            raise
