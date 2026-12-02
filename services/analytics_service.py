import math
from config import ABC_A_LIMIT, ABC_B_LIMIT, DEFAULT_DEMAND_DAYS, ILLIQUID_DAYS
from database import queries


def _classify_abc_group(prev_cum, new_cum):
    """Присвоює групу A (<=80%), B (80-95%) або C (>95%)."""
    if prev_cum == 0 or new_cum <= ABC_A_LIMIT:
        return "A"
    if new_cum <= ABC_B_LIMIT:
        return "B"
    return "C"


async def run_abc_analysis(pool, date_from, date_to):
    """
    Виконує ABC-аналіз асортименту за формулою (3.5).
    Повертає позиції, підсумки за групами A/B/C та загальний виторг.
    """
    rows = await queries.get_abc_sales_data(pool, date_from, date_to)
    total_revenue = round(sum(float(r["revenue"]) for r in rows), 2)

    if not rows or total_revenue <= 0:
        return {
            "items": [],
            "groups": {
                "A": {"count": 0, "revenue": 0.0, "share": 0.0},
                "B": {"count": 0, "revenue": 0.0, "share": 0.0},
                "C": {"count": 0, "revenue": 0.0, "share": 0.0},
            },
            "total_revenue": 0.0,
        }

    items = []
    groups = {
        "A": {"count": 0, "revenue": 0.0, "share": 0.0},
        "B": {"count": 0, "revenue": 0.0, "share": 0.0},
        "C": {"count": 0, "revenue": 0.0, "share": 0.0},
    }
    cumulative = 0.0

    for idx, row in enumerate(rows, start=1):
        rev = round(float(row["revenue"]), 2)
        share = round((rev / total_revenue) * 100.0, 2)
        prev_cum = cumulative
        cumulative = round(cumulative + share, 2)
        group = _classify_abc_group(prev_cum, cumulative)

        items.append({
            "pos": idx,
            "product_id": row["product_id"],
            "sku": row["sku"],
            "name": row["name"],
            "category_name": row["category_name"],
            "unit": row["unit"],
            "sold_qty": float(row["sold_qty"]),
            "revenue": rev,
            "share": share,
            "cumulative_share": min(cumulative, 100.0),
            "abc_group": group,
        })

        groups[group]["count"] += 1
        groups[group]["revenue"] = round(groups[group]["revenue"] + rev, 2)
        groups[group]["share"] = round(groups[group]["share"] + share, 2)

    return {
        "items": items,
        "groups": groups,
        "total_revenue": total_revenue,
    }


async def calculate_critical_stocks(pool, days_t=DEFAULT_DEMAND_DAYS, only_critical=False):
    """
    Розраховує середньоденний попит Ds (3.3) та точку замовлення Zc (3.4)
    для виявлення критичних залишків і формування рекомендованого замовлення.
    """
    days_t = max(1, int(days_t))
    rows = await queries.get_demand_data(pool, days_t)
    result = []

    for row in rows:
        sold_qty = float(row["sold_qty"])
        stock_qty = float(row["stock_qty"])
        safety_stock = float(row["safety_stock"])
        lp = int(row["avg_delivery_days"] or 0)
        purchase_price = float(row["purchase_price"])

        ds = round(sold_qty / days_t, 3)
        zc = math.ceil(ds * lp + safety_stock)
        is_critical = zc > stock_qty
        recommended_qty = math.ceil(zc - stock_qty) if is_critical else 0
        estimated_cost = round(recommended_qty * purchase_price, 2)

        record = {
            "product_id": row["product_id"],
            "sku": row["sku"],
            "name": row["name"],
            "category_name": row["category_name"],
            "unit": row["unit"],
            "supplier_name": row["supplier_name"] or "Не вказано",
            "avg_delivery_days": lp,
            "stock_qty": stock_qty,
            "safety_stock": safety_stock,
            "sold_qty": sold_qty,
            "daily_demand": ds,
            "reorder_point": zc,
            "is_critical": is_critical,
            "recommended_qty": recommended_qty,
            "purchase_price": purchase_price,
            "estimated_cost": estimated_cost,
        }
        if not only_critical or is_critical:
            result.append(record)

    return result


async def run_combined_abc_and_stock_report(pool, date_from, date_to, days_t=DEFAULT_DEMAND_DAYS):
    """
    Алгоритм рис. 3.4: поєднує ABC-класифікацію асортименту
    з розрахунком середньоденного попиту Ds, точки замовлення Zc та статусу залишку.
    """
    abc_data = await run_abc_analysis(pool, date_from, date_to)
    if not abc_data["items"]:
        return {"items": [], "groups": abc_data["groups"], "total_revenue": 0.0}

    stock_rows = await calculate_critical_stocks(pool, days_t=days_t, only_critical=False)
    stock_map = {r["product_id"]: r for r in stock_rows}

    for item in abc_data["items"]:
        st = stock_map.get(item["product_id"], {})
        item["stock_qty"] = st.get("stock_qty", 0.0)
        item["daily_demand"] = st.get("daily_demand", 0.0)
        item["reorder_point"] = st.get("reorder_point", 0)
        item["is_critical"] = st.get("is_critical", False)
        item["status_text"] = "Критичний (замовити)" if item["is_critical"] else "Норма"

    return abc_data


async def get_sales_profit_report(pool, date_from, date_to, by_month=False):
    """Формує звіт про динаміку продажів та валовий прибуток за категоріями."""
    by_category = await queries.get_financial_by_category(pool, date_from, date_to)
    dynamics = await queries.get_sales_dynamics(pool, date_from, date_to, by_month=by_month)

    total_revenue = round(sum(float(r["total_revenue"] or 0) for r in by_category), 2)
    total_cost = round(sum(float(r["total_cost"] or 0) for r in by_category), 2)
    total_profit = round(sum(float(r["gross_profit"] or 0) for r in by_category), 2)

    return {
        "by_category": by_category,
        "dynamics": dynamics,
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "total_profit": total_profit,
    }


async def get_stock_balance_report(pool):
    """Відомість поточних складських залишків у закупівельних і роздрібних цінах."""
    products = await queries.get_all_products(pool)
    rows = []
    total_purchase_val = 0.0
    total_retail_val = 0.0

    for p in products:
        qty = float(p["stock_qty"])
        p_val = round(qty * float(p["purchase_price"]), 2)
        r_val = round(qty * float(p["retail_price"]), 2)
        total_purchase_val = round(total_purchase_val + p_val, 2)
        total_retail_val = round(total_retail_val + r_val, 2)
        rows.append({
            "sku": p["sku"],
            "name": p["name"],
            "category_name": p["category_name"],
            "unit": p["unit"],
            "stock_qty": qty,
            "purchase_price": float(p["purchase_price"]),
            "retail_price": float(p["retail_price"]),
            "purchase_value": p_val,
            "retail_value": r_val,
        })

    return {
        "items": rows,
        "total_purchase_value": total_purchase_val,
        "total_retail_value": total_retail_val,
    }


async def get_illiquid_report(pool, days_threshold=ILLIQUID_DAYS):
    """Відомість неліквідних («мертвих») залишків та загальна сума заморожених коштів."""
    rows = await queries.get_illiquid_products(pool, days_threshold)
    total_frozen = round(sum(float(r["frozen_amount"] or 0) for r in rows), 2)
    return {
        "items": rows,
        "total_frozen": total_frozen,
    }


async def get_supplier_comparison_report(pool, product_id=None):
    """Порівняння закупівельних цін та обсягів поставок за постачальниками."""
    return await queries.get_supplier_comparison(pool, product_id)
