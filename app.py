from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DB_PATH = Path(__file__).with_name("digo_sale.db")

PRODUCTS = [
    ("DS001", "Gaming Mouse X7", "RGB yoritishli, 7 tugmali gaming sichqoncha.", 189000, "🖱️", "Aksessuarlar"),
    ("DS002", "Mechanical Keyboard K87", "Mexanik klaviatura, ixcham dizayn.", 459000, "⌨️", "Aksessuarlar"),
    ("DS003", "Wireless Headphones", "Bluetooth quloqchin, tiniq ovoz.", 329000, "🎧", "Audio"),
    ("DS004", "Gaming Monitor 24″", "24 dyuym, Full HD monitor.", 1799000, "🖥️", "Monitorlar"),
    ("DS005", "Laptop Stand Pro", "Noutbuk uchun mustahkam taglik.", 219000, "💻", "Aksessuarlar"),
    ("DS006", "USB-C Hub 6-in-1", "Ko‘p portli USB-C adapter.", 279000, "🔌", "Aksessuarlar"),
    ("DS007", "Smart Watch S9", "Kundalik foydalanish uchun aqlli soat.", 599000, "⌚", "Gadjetlar"),
    ("DS008", "Portable Speaker", "Ixcham, simsiz Bluetooth karnay.", 249000, "🔊", "Audio"),
]

def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT,
                price INTEGER NOT NULL, emoji TEXT, category TEXT
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer TEXT NOT NULL, phone TEXT NOT NULL,
                address TEXT NOT NULL, items TEXT NOT NULL,
                total INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        count = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            db.executemany(
                "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)", PRODUCTS
            )

def get_cart():
    return session.setdefault("cart", {})

def cart_details():
    cart = get_cart()
    if not cart:
        return [], 0
    with connect_db() as db:
        ids = list(cart.keys())
        placeholders = ",".join("?" for _ in ids)
        rows = db.execute(
            f"SELECT * FROM products WHERE id IN ({placeholders})", ids
        ).fetchall()
    items, total = [], 0
    for product in rows:
        qty = int(cart.get(product["id"], 0))
        subtotal = product["price"] * qty
        total += subtotal
        items.append({"product": product, "qty": qty, "subtotal": subtotal})
    return items, total

@app.context_processor
def inject_cart_count():
    return {"cart_count": sum(int(v) for v in session.get("cart", {}).values())}

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sql = "SELECT * FROM products WHERE 1=1"
    params = []
    if q:
        sql += " AND (name LIKE ? OR description LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if category:
        sql += " AND category = ?"
        params.append(category)
    with connect_db() as db:
        products = db.execute(sql + " ORDER BY name", params).fetchall()
        categories = [r["category"] for r in db.execute(
            "SELECT DISTINCT category FROM products ORDER BY category"
        )]
    return render_template("index.html", products=products, categories=categories,
                           q=q, selected_category=category)

@app.route("/product/<product_id>")
def product_detail(product_id):
    with connect_db() as db:
        product = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if product is None:
        flash("Mahsulot topilmadi.", "error")
        return redirect(url_for("index"))
    return render_template("product.html", product=product)

@app.post("/cart/add/<product_id>")
def add_to_cart(product_id):
    with connect_db() as db:
        product = db.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone()
    if not product:
        flash("Mahsulot topilmadi.", "error")
    else:
        cart = get_cart()
        cart[product_id] = int(cart.get(product_id, 0)) + 1
        session["cart"] = cart
        flash("Mahsulot savatchaga qo‘shildi!", "success")
    return redirect(request.referrer or url_for("index"))

@app.route("/cart")
def cart():
    items, total = cart_details()
    return render_template("cart.html", items=items, total=total)

@app.post("/cart/update")
def update_cart():
    cart = get_cart()
    for product_id in list(cart):
        try:
            qty = int(request.form.get(product_id, 0))
        except ValueError:
            qty = 0
        if qty <= 0:
            cart.pop(product_id, None)
        else:
            cart[product_id] = min(qty, 99)
    session["cart"] = cart
    flash("Savatcha yangilandi.", "success")
    return redirect(url_for("cart"))

@app.post("/cart/remove/<product_id>")
def remove_from_cart(product_id):
    cart = get_cart()
    cart.pop(product_id, None)
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    items, total = cart_details()
    if not items:
        flash("Buyurtma berishdan oldin savatchaga mahsulot qo‘shing.", "error")
        return redirect(url_for("index"))
    if request.method == "POST":
        customer = request.form.get("customer", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        if not customer or not phone or not address:
            flash("Barcha maydonlarni to‘ldiring.", "error")
            return render_template("checkout.html", items=items, total=total)
        summary = "; ".join(
            f'{x["product"]["name"]} x{x["qty"]}' for x in items
        )
        with connect_db() as db:
            db.execute(
                "INSERT INTO orders (customer, phone, address, items, total) VALUES (?, ?, ?, ?, ?)",
                (customer, phone, address, summary, total)
            )
        session["cart"] = {}
        return render_template("success.html", customer=customer, total=total)
    return render_template("checkout.html", items=items, total=total)

@app.route("/about")
def about():
    return render_template("about.html")

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
