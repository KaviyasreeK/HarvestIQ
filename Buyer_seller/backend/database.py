import json
import sqlite3
from config import DB_PATH


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    # ── Sellers ──────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS sellers (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            phone      TEXT    NOT NULL,
            product    TEXT    NOT NULL,
            quantity   REAL    NOT NULL,
            price      REAL    NOT NULL,
            city       TEXT    NOT NULL,
            district   TEXT    NOT NULL,
            state      TEXT    NOT NULL,
            village    TEXT,
            latitude   REAL,
            longitude  REAL,
            seller_language TEXT DEFAULT 'en',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Migrate existing sellers table: add seller_language if missing
    try:
        c.execute("ALTER TABLE sellers ADD COLUMN seller_language TEXT DEFAULT 'en'")
    except Exception:
        pass  # Column already exists — safe to ignore


    # ── Buyers ───────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS buyers (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            name              TEXT  NOT NULL,
            phone             TEXT  NOT NULL,
            product           TEXT  NOT NULL,
            required_quantity REAL  NOT NULL,
            budget            REAL  NOT NULL,
            city              TEXT  NOT NULL,
            district          TEXT  NOT NULL,
            state             TEXT  NOT NULL,
            latitude          REAL,
            longitude         REAL,
            created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Match History ─────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS match_history (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            buyer_id         INTEGER NOT NULL,
            buyer_name       TEXT,
            seller_ids       TEXT,
            seller_names     TEXT,
            product          TEXT,
            government_price REAL,
            is_multi_seller  INTEGER DEFAULT 0,
            distance_km      REAL,
            travel_time      TEXT,
            transport_cost   REAL,
            effective_price  REAL,
            fairness_score   REAL,
            recommendation   TEXT,
            match_data       TEXT,
            created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (buyer_id) REFERENCES buyers(id)
        )
    """)

    # ── Commodity Price Cache (daily) ─────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS commodity_prices (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            commodity      TEXT    NOT NULL,
            state          TEXT    NOT NULL,
            district       TEXT    NOT NULL,
            min_price      REAL,
            max_price      REAL,
            modal_price    REAL,
            market         TEXT,
            variety        TEXT,
            arrival_date   TEXT,
            api_commodity  TEXT,
            api_state      TEXT,
            api_district   TEXT,
            fetched_at     DATE   NOT NULL DEFAULT (date('now')),
            UNIQUE(commodity, state, district, fetched_at)
        )
    """)

    # ── Cached Matches ────────────────────────────────────────────────────
    # Stores the pre-computed match result for each seller/buyer.
    # is_stale=1 means a new registration happened since last calculation;
    # the stale result is returned immediately while a background refresh runs.
    c.execute("""
        CREATE TABLE IF NOT EXISTS cached_matches (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type   TEXT    NOT NULL,   -- 'seller' or 'buyer'
            entity_id     INTEGER NOT NULL,
            product       TEXT    NOT NULL,
            match_data    TEXT    NOT NULL,   -- full JSON blob of match result
            is_stale      INTEGER DEFAULT 0, -- 0=fresh, 1=needs refresh
            calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(entity_type, entity_id)
        )
    """)

    # Clear outdated match cache so all entries re-compute with current Govt MSP/Live prices
    c.execute("DELETE FROM cached_matches")
    c.execute("DELETE FROM commodity_prices")

    conn.commit()
    conn.close()
    print("✅ Database initialised.")


# ─────────────────────────────────────────────────────────────────────────────
# Cached Match helpers
# ─────────────────────────────────────────────────────────────────────────────

def get_cached_match(entity_type: str, entity_id: int) -> dict | None:
    """Return cached match dict or None. Includes is_stale and calculated_at."""
    try:
        conn = get_db()
        row = conn.execute(
            "SELECT * FROM cached_matches WHERE entity_type=? AND entity_id=?",
            (entity_type, entity_id),
        ).fetchone()
        conn.close()
        if row:
            d = dict(row)
            d["match_data"] = json.loads(d["match_data"])
            return d
    except Exception as e:
        print(f"Cache read error: {e}")
    return None


def save_cached_match(entity_type: str, entity_id: int, product: str, result: dict):
    """Insert or replace a cached match result and mark it as fresh."""
    try:
        conn = get_db()
        conn.execute(
            """INSERT INTO cached_matches (entity_type, entity_id, product, match_data, is_stale)
               VALUES (?, ?, ?, ?, 0)
               ON CONFLICT(entity_type, entity_id)
               DO UPDATE SET match_data=excluded.match_data,
                             product=excluded.product,
                             is_stale=0,
                             calculated_at=CURRENT_TIMESTAMP""",
            (entity_type, entity_id, product, json.dumps(result, default=str)),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Cache save error: {e}")


def mark_product_caches_stale(entity_type: str, product: str):
    """
    When a new seller/buyer registers, mark all cached matches of the
    OPPOSITE entity type for the same product as stale.
    e.g. new seller → stale all buyer caches for that product (their seller pool changed)
    e.g. new buyer  → stale all seller caches for that product (their buyer pool changed)
    """
    try:
        conn = get_db()
        conn.execute(
            "UPDATE cached_matches SET is_stale=1 WHERE entity_type=? AND product=?",
            (entity_type, product),
        )
        conn.commit()
        conn.close()
        print(f"  ♻ Marked {entity_type} match caches stale for product '{product}'")
    except Exception as e:
        print(f"Cache stale-mark error: {e}")


def get_match_status_map(entity_type: str) -> dict[int, dict]:
    """
    Return a dict of {entity_id: {status, calculated_at}} for all cached matches
    of the given type. Used to annotate the seller/buyer list with cache status.
    """
    try:
        conn = get_db()
        rows = conn.execute(
            "SELECT entity_id, is_stale, calculated_at FROM cached_matches WHERE entity_type=?",
            (entity_type,),
        ).fetchall()
        conn.close()
        return {
            r["entity_id"]: {
                "status": "stale" if r["is_stale"] else "fresh",
                "calculated_at": r["calculated_at"],
            }
            for r in rows
        }
    except Exception as e:
        print(f"Status map error: {e}")
        return {}
