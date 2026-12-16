"""Tools the shopping agent can call. All data comes from store.db."""

import sqlite3
from typing import Optional

from langchain_core.tools import tool

from reviews_api import DB_PATH, get_product_rating, get_ratings_for_products


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@tool
def search_products(
    query: Optional[str] = None,
    category: Optional[str] = None,
    organic_only: bool = False,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    limit: int = 10,
) -> list[dict]:
    """Search the product catalog. Results are sorted by average rating (best first), then price.

    Args:
        query: Optional keyword(s) matched against product name/description, e.g. "manuka" or "almond".
            Do NOT put category, "organic" or price words here; use the dedicated arguments.
        category: One of: honey, oil, nuts, seeds, grains, tea, coffee, snacks, dairy-alt.
        organic_only: True to return only organic products.
        min_price: Minimum price in USD.
        max_price: Maximum price in USD (inclusive).
        min_rating: Minimum average rating on a 0-5 scale (e.g. 4.5).
        limit: Max number of results (default 10).
    """
    sql = "SELECT id, name, category, price, description, is_organic FROM products WHERE 1=1"
    params: list = []

    if category:
        sql += " AND LOWER(category) = ?"
        params.append(category.strip().lower())
    if organic_only:
        sql += " AND is_organic = 1"
    if min_price is not None:
        sql += " AND price >= ?"
        params.append(min_price)
    if max_price is not None:
        sql += " AND price <= ?"
        params.append(max_price)
    if query:
        for word in query.lower().split():
            sql += " AND (LOWER(name) LIKE ? OR LOWER(description) LIKE ?)"
            params += [f"%{word}%", f"%{word}%"]

    conn = _connect()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    if not rows:
        return []

    ratings = {r["product_id"]: r for r in get_ratings_for_products([r["id"] for r in rows])}
    results = []
    for r in rows:
        rating = ratings[r["id"]]
        if min_rating is not None and rating["average_rating"] < min_rating:
            continue
        results.append(
            {
                "id": r["id"],
                "name": r["name"],
                "category": r["category"],
                "price": r["price"],
                "organic": bool(r["is_organic"]),
                "average_rating": rating["average_rating"],
                "review_count": rating["review_count"],
                "description": r["description"],
            }
        )

    results.sort(key=lambda p: (-p["average_rating"], p["price"]))
    return results[: max(1, limit)]


@tool
def get_product_details(product_id: int) -> dict:
    """Get full details for one product, including its rating and a few customer reviews."""
    conn = _connect()
    p = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if p is None:
        conn.close()
        return {"error": f"No product with id {product_id}"}
    reviews = conn.execute(
        "SELECT reviewer_name, rating, review_text FROM reviews WHERE product_id = ? LIMIT 5",
        (product_id,),
    ).fetchall()
    conn.close()

    rating = get_product_rating(product_id)
    return {
        "id": p["id"],
        "name": p["name"],
        "category": p["category"],
        "price": p["price"],
        "organic": bool(p["is_organic"]),
        "description": p["description"],
        "average_rating": rating["average_rating"],
        "review_count": rating["review_count"],
        "sample_reviews": [dict(r) for r in reviews],
    }


@tool
def place_order(product_id: int) -> dict:
    """Place an order for ONE unit of a product by inserting a record in the orders table.
    Only call this when the user has clearly asked to order/buy a specific product."""
    conn = _connect()
    p = conn.execute("SELECT id, name, price FROM products WHERE id = ?", (product_id,)).fetchone()
    if p is None:
        conn.close()
        return {"status": "failed", "error": f"No product with id {product_id}"}

    cur = conn.execute(
        "INSERT INTO orders (product_id, product_name, price) VALUES (?, ?, ?)",
        (p["id"], p["name"], p["price"]),
    )
    order_id = cur.lastrowid
    conn.commit()
    row = conn.execute("SELECT ordered_at FROM orders WHERE id = ?", (order_id,)).fetchone()
    conn.close()
    return {
        "status": "success",
        "order_id": order_id,
        "product_id": p["id"],
        "product_name": p["name"],
        "price": p["price"],
        "ordered_at": row["ordered_at"],
    }


ALL_TOOLS = [search_products, get_product_details, place_order]
