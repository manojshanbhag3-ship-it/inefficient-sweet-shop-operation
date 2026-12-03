import ipaddress
import os
import re
import json
import sqlite3
import secrets
from contextlib import contextmanager
from pathlib import Path
from datetime import date, datetime

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
from supabase import create_client, Client

supabase: Client | None = None

if SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY:
    supabase = create_client(
        SUPABASE_URL,
        SUPABASE_PUBLISHABLE_KEY
    )
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
SHOPKEEPER_EMAIL = os.environ.get("SUGAR_BLISS_SHOPKEEPER_EMAIL", "").strip().lower()
ACCESS_COOKIE = "sugar_bliss_access"
REFRESH_COOKIE = "sugar_bliss_refresh"
REFRESH_COOKIE_SECONDS = 30 * 24 * 60 * 60
PASSWORD_MIN_LENGTH = 12
DATABASE_PATH = BASE_DIR / "sugar_bliss.sqlite3"
SWEET_PRICES = {
    "gulab": ("Gulab Jamun", 320), "katli": ("Kaju Katli", 760),
    "laddu": ("Motichoor Laddu", 480), "barfi": ("Pista Barfi", 560),
    "jalebi": ("Crispy Jalebi", 300), "peda": ("Kesar Peda", 520),
    "rasgulla": ("Rasgulla", 360), "mysore": ("Mysore Pak", 600),
    "soan": ("Soan Papdi", 420), "roll": ("Kaju Pista Roll", 680),
    "badam-halwa": ("Badam Halwa", 900), "bombay-halwa": ("Bombay Halwa", 480),
    "milk-peda": ("Milk Peda", 520),
    "besan-laddu": ("Besan Laddu", 450),
    "dry-fruit-barfi": ("Dry Fruit Barfi", 900),
}
RECIPES_PER_KG = {
    "gulab": [
        ("Khoya", 600, "g"), ("Maida", 100, "g"), ("Baking powder", 0.5, "tsp"),
        ("Milk", 2, "tbsp"), ("Sugar", 500, "g"), ("Water", 600, "ml"),
        ("Cardamom", 0.5, "tsp"), ("Rose water", 1, "tbsp"), ("Oil/ghee for frying (estimated)", 500, "ml"),
    ],
    "katli": [
        ("Cashews", 700, "g"), ("Sugar", 300, "g"), ("Water", 150, "ml"),
        ("Ghee", 1, "tbsp"), ("Silver leaf", 1, "leaf"),
    ],
    "laddu": [
        ("Besan", 350, "g"), ("Sugar", 450, "g"), ("Water", 300, "ml"),
        ("Cardamom", 0.5, "tsp"), ("Orange food colour", 0, "tsp"), ("Melon seeds", 2, "tbsp"),
        ("Oil/ghee for frying (estimated)", 350, "ml"),
    ],
    "barfi": [
        ("Pistachios", 500, "g"), ("Sugar", 300, "g"), ("Water", 150, "ml"),
        ("Milk powder", 100, "g"), ("Ghee", 1, "tbsp"), ("Cardamom", 0.5, "tsp"),
    ],
    "jalebi": [
        ("Maida", 400, "g"), ("Yogurt", 100, "g"), ("Water", 550, "ml"),
        ("Baking powder", 0.5, "tsp"), ("Sugar", 500, "g"), ("Lemon juice", 1, "tsp"),
        ("Cardamom/saffron", 0, "tsp"), ("Oil/ghee for frying (estimated)", 500, "ml"),
    ],
    "peda": [
        ("Khoya", 750, "g"), ("Sugar", 200, "g"), ("Ghee", 1, "tbsp"),
        ("Saffron", 0.25, "tsp"), ("Milk", 1, "tbsp"), ("Cardamom", 0.5, "tsp"),
    ],
    "rasgulla": [
        ("Full-fat milk", 2, "L"), ("Lemon juice/vinegar", 3.5, "tbsp"),
        ("Sugar", 400, "g"), ("Water", 2, "L"), ("Cardamom/rose water", 0, "tsp"),
    ],
    "mysore": [
        ("Besan", 330, "g"), ("Sugar", 650, "g"), ("Ghee", 650, "g"), ("Water", 250, "ml"),
    ],
    "soan": [
        ("Besan", 300, "g"), ("Maida", 300, "g"), ("Ghee", 400, "g"), ("Sugar", 500, "g"),
        ("Water", 200, "ml"), ("Milk", 2, "tbsp"), ("Cardamom", 0.5, "tsp"),
        ("Pistachios", 2, "tbsp"),
    ],
    "roll": [
        ("Cashews", 500, "g"), ("Pistachios", 250, "g"), ("Sugar", 350, "g"), ("Water", 150, "ml"),
        ("Ghee", 1, "tbsp"), ("Cardamom", 0.5, "tsp"), ("Silver leaf", 1, "leaf"),
    ],
    "badam-halwa": [
        ("Almonds", 400, "g"), ("Sugar", 300, "g"), ("Ghee", 200, "g"), ("Milk", 250, "ml"),
        ("Saffron", 0.25, "tsp"), ("Cardamom", 0.5, "tsp"),
    ],
    "bombay-halwa": [
        ("Cornflour", 200, "g"), ("Sugar", 450, "g"), ("Water", 700, "ml"), ("Ghee", 150, "g"),
        ("Mixed nuts", 50, "g"), ("Cardamom", 0.5, "tsp"), ("Food colour", 0, "tsp"),
    ],
    "milk-peda": [
        ("Khoya", 750, "g"), ("Sugar", 200, "g"), ("Ghee", 1, "tbsp"),
        ("Cardamom", 0.5, "tsp"), ("Pistachios", 2, "tbsp"),
    ],
    "besan-laddu": [
        ("Besan", 450, "g"), ("Ghee", 250, "g"), ("Powdered sugar", 250, "g"),
        ("Cardamom", 0.5, "tsp"), ("Chopped nuts", 50, "g"),
    ],
    "dry-fruit-barfi": [
        ("Mixed dates, figs, raisins and nuts", 750, "g"), ("Ghee", 2, "tbsp"),
        ("Desiccated coconut", 100, "g"), ("Poppy seeds", 2, "tbsp"),
        ("Cardamom", 0.5, "tsp"), ("Water for binding", 1.5, "tbsp"),
    ],
}
PAYMENT_METHODS = {"Cash at pickup", "UPI online", "Card online"}
REMOVED_INGREDIENTS = {"Rose water", "Saffron", "Cardamom/saffron", "Cardamom/rose water"}
INGREDIENT_ALIASES = {
    "Full-fat milk": "Milk",
    "Warm milk": "Milk",
    "Sugar (syrup)": "Sugar",
    "Powdered sugar": "Sugar",
    "Water (syrup)": "Water",
    "Water for binding": "Water",
    "Oil/ghee for frying (estimated)": "Oil/ghee for frying",
    "Orange food colour": "Food colour",
    "Cornflour": "Corn flour",
}

app = FastAPI(title="Sugar Bliss")


def ingredient_stock_id(name: str, unit: str) -> str:
    ingredient_slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{ingredient_slug}--{unit.lower()}"


def normalized_recipe_ingredient(name: str, amount: float, unit: str):
    if name in REMOVED_INGREDIENTS:
        return None
    name = INGREDIENT_ALIASES.get(name, name)
    if unit == "g":
        return name, amount / 1000, "kg"
    if unit == "ml":
        return name, amount / 1000, "L"
    if unit == "L":
        return name, amount, "L"
    spoon_conversions = {
        ("Baking powder", "tsp"): (0.004, "kg"),
        ("Cardamom", "tsp"): (0.002, "kg"),
        ("Ghee", "tbsp"): (0.015, "kg"),
        ("Milk", "tbsp"): (0.015, "L"),
        ("Melon seeds", "tbsp"): (0.01, "kg"),
        ("Poppy seeds", "tbsp"): (0.009, "kg"),
        ("Pistachios", "tbsp"): (0.008, "kg"),
        ("Lemon juice", "tsp"): (0.005, "L"),
        ("Lemon juice/vinegar", "tbsp"): (0.015, "L"),
        ("Water", "tbsp"): (0.015, "L"),
        ("Food colour", "tsp"): (0, "kg"),
        ("Silver leaf", "leaf"): (0, "kg"),
    }
    conversion = spoon_conversions.get((name, unit))
    if conversion:
        factor, stock_unit = conversion
        return name, amount * factor, stock_unit
    raise ValueError(f"No kg or L stock conversion is defined for {name} ({unit}).")


NORMALIZED_RECIPES_PER_KG = {
    sweet_id: [
        normalized
        for ingredient in recipe
        if (normalized := normalized_recipe_ingredient(*ingredient)) is not None
    ]
    for sweet_id, recipe in RECIPES_PER_KG.items()
}


def migrate_ingredient_stock(connection):
    version_row = connection.execute("SELECT value FROM settings WHERE key = ?", ("ingredientStockVersion",)).fetchone()
    if version_row and int(json.loads(version_row["value"])) >= 2:
        return

    stock_row = connection.execute("SELECT value FROM settings WHERE key = ?", ("ingredientStock",)).fetchone()
    old_stock = json.loads(stock_row["value"]) if stock_row else {}
    valid_ids = {ingredient["id"] for ingredient in ingredient_catalog()}
    conversions = {}
    for recipe in RECIPES_PER_KG.values():
        for name, _, unit in recipe:
            normalized = normalized_recipe_ingredient(name, 1, unit)
            if normalized:
                target_name, factor, target_unit = normalized
                conversions[ingredient_stock_id(name, unit)] = (
                    ingredient_stock_id(target_name, target_unit),
                    factor,
                )
            else:
                conversions[ingredient_stock_id(name, unit)] = (None, 0)

    migrated = {ingredient_id: 0 for ingredient_id in valid_ids}
    for old_id, quantity in old_stock.items():
        if old_id in valid_ids:
            migrated[old_id] += float(quantity)
            continue
        target = conversions.get(old_id)
        if target and target[0]:
            migrated[target[0]] += float(quantity) * target[1]

    for key, value in (
        ("ingredientStock", migrated),
        ("ingredientStockVersion", 2),
    ):
        connection.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )


def ingredient_catalog():
    ingredients = {}
    for recipe in NORMALIZED_RECIPES_PER_KG.values():
        for name, _, unit in recipe:
            ingredient_id = ingredient_stock_id(name, unit)
            ingredients[ingredient_id] = {"id": ingredient_id, "name": name, "unit": unit}
    return sorted(ingredients.values(), key=lambda item: (item["name"].lower(), item["unit"]))


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    role: str


class OrderRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=7, max_length=20)
    pickup: str
    pickupTime: str | None = None
    paymentMethod: str = Field(min_length=1, max_length=40)
    paymentReported: bool = False
    notifyReady: bool = False
    items: list[dict]


class OrderUpdate(BaseModel):
    status: str | None = None
    paid: bool | None = None
    paymentMethod: str | None = None


class ShopSettings(BaseModel):
    uplift: int = Field(ge=0, le=300)
    forecastOverrides: dict[str, int]
    availability: dict[str, bool]


class IngredientStockUpdate(BaseModel):
    quantity: float = Field(ge=0, le=1000000000)


@contextmanager
def db_connection():
    if DATABASE_URL:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as error:
            raise RuntimeError("Install psycopg to use the hosted PostgreSQL database.") from error

        database_url = DATABASE_URL.replace("postgres://", "postgresql://", 1)
        separator = "&" if "?" in database_url else "?"
        if "sslmode=" not in database_url:
            database_url += f"{separator}sslmode=require"

        class PostgresConnection:
            def __init__(self, raw_connection):
                self.raw_connection = raw_connection

            def execute(self, sql, parameters=()):
                return self.raw_connection.execute(sql.replace("?", "%s"), parameters)

            def commit(self):
                self.raw_connection.commit()

            def rollback(self):
                self.raw_connection.rollback()

            def close(self):
                self.raw_connection.close()

        connection = PostgresConnection(psycopg.connect(database_url, row_factory=dict_row, connect_timeout=10))
    else:
        connection = sqlite3.connect(DATABASE_PATH, timeout=10)
        connection.row_factory = sqlite3.Row
    try:
        yield connection
    except Exception:
        connection.rollback()
        raise
    else:
        connection.commit()
    finally:
        connection.close()


def init_database():
    with db_connection() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL, name TEXT NOT NULL,
            phone TEXT NOT NULL, pickup TEXT NOT NULL, pickup_time TEXT NOT NULL DEFAULT '',
            payment_method TEXT NOT NULL,
            items TEXT NOT NULL, total REAL NOT NULL, status TEXT NOT NULL,
            paid INTEGER NOT NULL DEFAULT 0, notify_ready INTEGER NOT NULL DEFAULT 0,
            payment_reported INTEGER NOT NULL DEFAULT 0,
            paid_at TEXT, created TEXT NOT NULL)""")
        if DATABASE_URL:
            order_columns = {row["column_name"] for row in connection.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'orders'")}
        else:
            order_columns = {row["name"] for row in connection.execute("PRAGMA table_info(orders)")}
        if "payment_reported" not in order_columns:
            connection.execute("ALTER TABLE orders ADD COLUMN payment_reported INTEGER NOT NULL DEFAULT 0")
        if "pickup_time" not in order_columns:
            connection.execute("ALTER TABLE orders ADD COLUMN pickup_time TEXT NOT NULL DEFAULT ''")
        if "paid_at" not in order_columns:
            connection.execute("ALTER TABLE orders ADD COLUMN paid_at TEXT")
        if "ingredients_deducted" not in order_columns:
            connection.execute("ALTER TABLE orders ADD COLUMN ingredients_deducted INTEGER NOT NULL DEFAULT 0")
            connection.execute("UPDATE orders SET ingredients_deducted = 1 WHERE status != 'Received'")
        connection.execute("""CREATE TABLE IF NOT EXISTS sales (
            id TEXT PRIMARY KEY, items TEXT NOT NULL, total REAL NOT NULL,
            day TEXT NOT NULL, created TEXT NOT NULL)""")
        connection.execute("""CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
        defaults = {
            "uplift": 20, "forecastOverrides": {}, "availability": {},
            "ingredientStock": {}, "ingredientStockVersion": 1,
        }
        for key, value in defaults.items():
            connection.execute("INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO NOTHING", (key, json.dumps(value)))
        migrate_ingredient_stock(connection)
        if DATABASE_URL:
            for table in ("orders", "sales", "settings"):
                connection.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


init_database()


def read_settings(connection):
    values = {row["key"]: json.loads(row["value"]) for row in connection.execute("SELECT key, value FROM settings")}
    valid_ids = set(SWEET_PRICES)
    forecast_overrides = values.get("forecastOverrides", {})
    availability = values.get("availability", {})
    stock_values = values.get("ingredientStock", {})
    ingredient_stock = {item["id"]: float(stock_values.get(item["id"], 0)) for item in ingredient_catalog()}
    return {
        "uplift": values.get("uplift", 20),
        "forecastOverrides": {key: value for key, value in forecast_overrides.items() if key in valid_ids},
        "availability": {key: value for key, value in availability.items() if key in valid_ids},
        "ingredientStock": ingredient_stock,
        "ingredients": ingredient_catalog(),
        "recipesPerKg": {
            sweet_id: [{"name": name, "amount": amount, "unit": unit} for name, amount, unit in recipe]
            for sweet_id, recipe in NORMALIZED_RECIPES_PER_KG.items()
        },
    }


def order_from_row(row):
    pickup_time = row["pickup_time"] if "pickup_time" in row.keys() else ""
    paid_at = row["paid_at"] if "paid_at" in row.keys() else None
    return {"id": row["id"], "name": row["name"], "phone": row["phone"], "pickup": row["pickup"],
            "pickupTime": pickup_time,
            "paymentMethod": row["payment_method"], "items": json.loads(row["items"]), "total": row["total"],
            "status": row["status"], "paid": bool(row["paid"]), "paymentReported": bool(row["payment_reported"]),
            "paidAt": paid_at, "notifyReady": bool(row["notify_ready"]), "created": row["created"],
            "ingredientsDeducted": bool(row["ingredients_deducted"])}


def deduct_ingredients_for_order(connection, items):
    stock_query = "SELECT value FROM settings WHERE key = ?"
    if DATABASE_URL:
        stock_query += " FOR UPDATE"
    stock_row = connection.execute(stock_query, ("ingredientStock",)).fetchone()
    stock_values = json.loads(stock_row["value"]) if stock_row else {}
    stock = {ingredient["id"]: float(stock_values.get(ingredient["id"], 0)) for ingredient in ingredient_catalog()}
    required = {}
    for item in items:
        for ingredient_name, amount, unit in NORMALIZED_RECIPES_PER_KG.get(item["id"], []):
            if amount <= 0:
                continue
            ingredient_id = ingredient_stock_id(ingredient_name, unit)
            required[ingredient_id] = required.get(ingredient_id, 0) + amount * float(item["quantity"])
    for ingredient_id, amount in required.items():
        stock[ingredient_id] = round(stock[ingredient_id] - amount, 5)
    connection.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        ("ingredientStock", json.dumps(stock)),
    )


def priced_items(items):
    if not items:
        raise HTTPException(status_code=400, detail="Add at least one valid sweet to the order.")
    result = []
    seen = set()
    for item in items:
        sweet_id = str(item.get("id", ""))
        quantity = item.get("quantity")
        if sweet_id not in SWEET_PRICES or sweet_id in seen:
            raise HTTPException(status_code=400, detail="The order contains an invalid sweet.")
        try:
            quantity = float(quantity)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Enter a valid quantity.")
        if not 0 < quantity <= 100:
            raise HTTPException(status_code=400, detail="Each quantity must be between 0 and 100 kg.")
        name, price = SWEET_PRICES[sweet_id]
        result.append({"id": sweet_id, "name": name, "quantity": quantity, "price": price, "total": round(price * quantity, 2)})
        seen.add(sweet_id)
    return result


def authenticated_user(request: Request, required_role: str):
    if is_local_test_request(request):
        return {"id": f"local-test-{required_role}", "email": "local-test@localhost"}
    user = get_valid_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in first.")
    if role_for_user(user) != required_role:
        raise HTTPException(status_code=403, detail="This account cannot access this feature.")
    return user


def supabase_auth_request(method: str, path: str, payload=None, access_token=None):
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise HTTPException(
            status_code=503,
            detail="Supabase is not configured. Copy .env.example to .env and add your project URL and publishable key.",
        )

    headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Content-Type": "application/json",
    }
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"

    try:
        result = httpx.request(
            method,
            f"{SUPABASE_URL}/auth/v1{path}",
            headers=headers,
            json=payload,
            timeout=15,
        )
    except (httpx.TimeoutException, httpx.TransportError) as error:
        raise HTTPException(status_code=502, detail="Could not connect to Supabase Auth.") from error

    try:
        body = result.json() if result.content else {}
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}

    if not result.is_success:
        message = body.get("msg") or body.get("message") or body.get("error_description")
        if result.status_code >= 500:
            raise HTTPException(status_code=502, detail="Supabase Auth could not complete the request.")
        raise HTTPException(
            status_code=result.status_code,
            detail=message or "Supabase Auth rejected the request.",
        )
    return body


def normalize_email(email: str) -> str:
    value = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    return value


def role_for_user(user) -> str:
    email = str(user.get("email", "")).strip().lower()
    return "shopkeeper" if SHOPKEEPER_EMAIL and email == SHOPKEEPER_EMAIL else "customer"


def public_user(user):
    metadata = user.get("user_metadata") or {}
    email = str(user.get("email", "")).strip().lower()
    role = role_for_user(user)
    name = "Shopkeeper" if role == "shopkeeper" else str(metadata.get("name") or email)
    return {"id": user.get("id"), "name": name, "email": email, "role": role}


def cookie_is_secure() -> bool:
    return os.environ.get("SUGAR_BLISS_COOKIE_SECURE") == "1"


def set_auth_cookies(response: Response, session):
    access_token = session.get("access_token")
    refresh_token = session.get("refresh_token")
    if not access_token or not refresh_token:
        raise HTTPException(status_code=502, detail="Supabase did not return a complete sign-in session.")

    try:
        access_seconds = int(session.get("expires_in", 3600))
    except (TypeError, ValueError):
        access_seconds = 3600

    cookie_options = {
        "httponly": True,
        "secure": cookie_is_secure(),
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=max(60, access_seconds),
        **cookie_options,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=REFRESH_COOKIE_SECONDS,
        **cookie_options,
    )


def clear_auth_cookies(response: Response):
    cookie_options = {
        "httponly": True,
        "secure": cookie_is_secure(),
        "samesite": "lax",
        "path": "/",
    }
    response.delete_cookie(ACCESS_COOKIE, **cookie_options)
    response.delete_cookie(REFRESH_COOKIE, **cookie_options)


def get_valid_user(request: Request):
    access_token = request.cookies.get(ACCESS_COOKIE)
    if not access_token:
        return None
    result = supabase_auth_request("GET", "/user", access_token=access_token)
    return result if result.get("id") else None


def is_local_test_request(request: Request) -> bool:
    if os.environ.get("SUGAR_BLISS_LOCAL_TEST_MODE") != "1" or not request.client:
        return False
    try:
        client_is_loopback = ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        return False
    hostname = (request.url.hostname or "").lower()
    if hostname == "localhost":
        return client_is_loopback
    try:
        return client_is_loopback and ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


@app.post("/api/auth/register")
def register(body: RegisterRequest, response: Response):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Enter your name.")
    email = normalize_email(body.email)
    if SHOPKEEPER_EMAIL and email == SHOPKEEPER_EMAIL:
        raise HTTPException(
            status_code=403,
            detail="Create the shopkeeper account from Supabase Dashboard, not customer sign-up.",
        )

    result = supabase_auth_request(
        "POST",
        "/signup",
        payload={
            "email": email,
            "password": body.password,
            "data": {"name": name},
        },
    )
    user = result.get("user") or result
    session = result.get("session") or result
    if session.get("access_token") and session.get("refresh_token"):
        set_auth_cookies(response, session)
        return {"user": public_user(user)}

    return {
        "user": None,
        "message": "If registration succeeded, check your email for a confirmation link, then sign in.",
    }


@app.post("/api/auth/login")
def login(body: LoginRequest, response: Response):
    if body.role not in ("customer", "shopkeeper"):
        raise HTTPException(status_code=400, detail="Invalid account type.")
    email = normalize_email(body.email)
    result = supabase_auth_request(
        "POST",
        "/token?grant_type=password",
        payload={"email": email, "password": body.password},
    )
    user = result.get("user") or {}
    actual_role = role_for_user(user)
    if actual_role != body.role:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    set_auth_cookies(response, result)
    return {"user": public_user(user)}


@app.get("/api/auth/me")
def current_session(request: Request, response: Response):
    if is_local_test_request(request):
        role = request.query_params.get("role", "customer")
        if role not in ("customer", "shopkeeper"):
            return {"user": None}
        return {
            "user": {
                "id": f"local-test-{role}",
                "name": "Local test",
                "email": "local-test@localhost",
                "role": role,
            },
            "localTestMode": True,
        }
    access_token = request.cookies.get(ACCESS_COOKIE)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if not access_token:
        return {"user": None}

    try:
        user = get_valid_user(request)
        return {"user": public_user(user) if user else None}
    except HTTPException as error:
        if error.status_code not in (400, 401, 403):
            raise

    if not refresh_token:
        clear_auth_cookies(response)
        return {"user": None}

    try:
        refreshed = supabase_auth_request(
            "POST",
            "/token?grant_type=refresh_token",
            payload={"refresh_token": refresh_token},
        )
    except HTTPException as error:
        if error.status_code not in (400, 401, 403):
            raise
        clear_auth_cookies(response)
        return {"user": None}

    user = refreshed.get("user") or {}
    set_auth_cookies(response, refreshed)
    return {"user": public_user(user) if user.get("id") else None}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    access_token = request.cookies.get(ACCESS_COOKIE)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if not access_token and refresh_token:
        try:
            refreshed = supabase_auth_request(
                "POST",
                "/token?grant_type=refresh_token",
                payload={"refresh_token": refresh_token},
            )
            access_token = refreshed.get("access_token")
        except HTTPException as error:
            if error.status_code not in (400, 401, 403):
                raise
    if access_token:
        try:
            supabase_auth_request("POST", "/logout", access_token=access_token)
        except HTTPException as error:
            if error.status_code not in (400, 401, 403):
                raise
    clear_auth_cookies(response)
    return {"ok": True}


@app.get("/api/customer/state")
def customer_state(request: Request):
    user = authenticated_user(request, "customer")
    with db_connection() as connection:
        settings = read_settings(connection)
        orders = [order_from_row(row) for row in connection.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY created DESC", (user["id"],))]
    return {
        "orders": orders,
        "sales": [],
        "uplift": settings["uplift"],
        "forecastOverrides": settings["forecastOverrides"],
        "availability": settings["availability"],
    }


@app.get("/api/catalog")
def catalog():
    with db_connection() as connection:
        settings = read_settings(connection)
    return {"availability": settings["availability"]}


@app.post("/api/customer/orders")
def create_customer_order(body: OrderRequest, request: Request):
    user = authenticated_user(request, "customer")
    name = body.name.strip()
    phone = re.sub(r"[^0-9+]", "", body.phone)
    if not name or len(re.sub(r"\D", "", phone)) < 7:
        raise HTTPException(status_code=400, detail="Enter your name and a valid phone number.")
    if body.paymentMethod not in PAYMENT_METHODS:
        raise HTTPException(status_code=400, detail="Choose a supported payment method.")
    if body.paymentReported and body.paymentMethod == "Cash at pickup":
        raise HTTPException(status_code=400, detail="Only online payments can be reported before pickup.")
    pickup_value = body.pickup.strip()
    try:
        if "T" in pickup_value:
            pickup_datetime = datetime.fromisoformat(pickup_value)
            pickup = pickup_datetime.date()
            pickup_time = pickup_datetime.strftime("%H:%M")
        else:
            pickup = date.fromisoformat(pickup_value)
            pickup_time = (body.pickupTime or "").strip()
            if pickup_time:
                datetime.strptime(pickup_time, "%H:%M")
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail="Choose a valid pickup date and time.") from error
    if pickup < date.today():
        raise HTTPException(status_code=400, detail="Pickup date cannot be in the past.")
    items = priced_items(body.items)
    total = round(sum(item["total"] for item in items), 2)
    order_id = "SB-" + secrets.token_hex(4).upper()
    created = datetime.now().astimezone().isoformat()
    with db_connection() as connection:
        settings = read_settings(connection)
        if any(settings["availability"].get(item["id"]) is False for item in items):
            raise HTTPException(status_code=409, detail="One of these sweets is currently sold out.")
        connection.execute("""INSERT INTO orders
            (id, user_id, name, phone, pickup, pickup_time, payment_method, items, total, status, paid, notify_ready, payment_reported, created, ingredients_deducted)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Received', 0, ?, ?, ?, 1)""",
            (order_id, user["id"], name, phone, pickup.isoformat(), pickup_time, body.paymentMethod,
             json.dumps(items), total, int(body.notifyReady), int(body.paymentReported), created))
        deduct_ingredients_for_order(connection, items)
        row = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return {"order": order_from_row(row)}


@app.get("/api/shop/state")
def shop_state(request: Request):
    authenticated_user(request, "shopkeeper")
    with db_connection() as connection:
        settings = read_settings(connection)
        orders = [order_from_row(row) for row in connection.execute("SELECT * FROM orders ORDER BY created DESC")]
        sales = [dict(row) for row in connection.execute("SELECT * FROM sales ORDER BY created DESC")]
    for sale in sales:
        sale["items"] = json.loads(sale["items"])
    return {"orders": orders, "sales": sales, **settings}


def display_stock_quantity(quantity: float, unit: str) -> str:
    rounded = round(quantity, 5)
    return f"{rounded:g} {unit}"


@app.patch("/api/shop/orders/{order_id}")
def update_order(order_id: str, body: OrderUpdate, request: Request):
    authenticated_user(request, "shopkeeper")
    if body.status is None and body.paid is None:
        raise HTTPException(status_code=400, detail="No order changes were provided.")
    if body.status is not None and body.status not in ("Received", "Preparing", "Ready", "Collected"):
        raise HTTPException(status_code=400, detail="Invalid order status.")
    if body.paymentMethod is not None and body.paymentMethod not in PAYMENT_METHODS:
        raise HTTPException(status_code=400, detail="Choose a supported payment method.")
    with db_connection() as connection:
        row = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found.")
        status = body.status if body.status is not None else row["status"]
        paid = int(body.paid) if body.paid is not None else row["paid"]
        payment_method = body.paymentMethod if body.paymentMethod is not None else row["payment_method"]
        paid_at = row["paid_at"]
        if paid and not row["paid"]:
            paid_at = datetime.now().astimezone().isoformat()
        elif not paid:
            paid_at = None
        ingredients_deducted = bool(row["ingredients_deducted"])
        if status == "Preparing" and row["status"] != "Preparing" and not ingredients_deducted:
            deduct_ingredients_for_order(connection, json.loads(row["items"]))
            ingredients_deducted = True
        connection.execute(
            "UPDATE orders SET status = ?, paid = ?, paid_at = ?, payment_method = ?, ingredients_deducted = ? WHERE id = ?",
            (status, paid, paid_at, payment_method, int(ingredients_deducted), order_id),
        )
        if status == "Collected" and row["status"] != "Collected":
            collected_at = datetime.now().astimezone()
            connection.execute(
                "INSERT INTO sales(id, items, total, day, created) VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (order_id, row["items"], row["total"], collected_at.date().isoformat(), collected_at.isoformat()),
            )
        elif status != "Collected" and row["status"] == "Collected":
            connection.execute("DELETE FROM sales WHERE id = ?", (order_id,))
        updated = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return {"order": order_from_row(updated)}


@app.put("/api/shop/ingredient-stock/{ingredient_id}")
def update_ingredient_stock(ingredient_id: str, body: IngredientStockUpdate, request: Request):
    authenticated_user(request, "shopkeeper")
    valid_ingredients = {ingredient["id"] for ingredient in ingredient_catalog()}
    if ingredient_id not in valid_ingredients:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    with db_connection() as connection:
        stock = read_settings(connection)["ingredientStock"]
        stock[ingredient_id] = body.quantity
        connection.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            ("ingredientStock", json.dumps(stock)),
        )
    return {"id": ingredient_id, "quantity": body.quantity}


@app.put("/api/shop/settings")
def update_shop_settings(body: ShopSettings, request: Request):
    authenticated_user(request, "shopkeeper")
    valid_ids = set(SWEET_PRICES)
    if set(body.availability) - valid_ids or set(body.forecastOverrides) - valid_ids:
        raise HTTPException(status_code=400, detail="Unknown sweet in shop settings.")
    values = {"uplift": body.uplift, "forecastOverrides": body.forecastOverrides, "availability": body.availability}
    with db_connection() as connection:
        for key, value in values.items():
            connection.execute("INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                               (key, json.dumps(value)))
    return values


@app.get("/", include_in_schema=False)
def customer_home():
    return FileResponse(BASE_DIR / "customer.html")


@app.get("/health", include_in_schema=False)
def health_check():
    return {"ok": True}


@app.get("/customer.html", include_in_schema=False)
def customer_page():
    return FileResponse(BASE_DIR / "customer.html")


@app.get("/shopkeeper.html", include_in_schema=False)
def shopkeeper_page():
    return FileResponse(BASE_DIR / "shopkeeper.html")


@app.get("/index.html", include_in_schema=False)
def app_page(request: Request):
    if request.query_params.get("view") == "staff" and not is_local_test_request(request):
        user = get_valid_user(request)
        if not user or role_for_user(user) != "shopkeeper":
            return RedirectResponse("/shopkeeper.html", status_code=303)
    return FileResponse(BASE_DIR / "index.html")


@app.get("/auth.js", include_in_schema=False)
def auth_script():
    return FileResponse(BASE_DIR / "auth.js", media_type="application/javascript")


app.mount("/assets", StaticFiles(directory=BASE_DIR / "assets"), name="assets")
