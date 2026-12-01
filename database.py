# database.py — async SQLite layer via aiosqlite
import secrets
import string
import aiosqlite
from datetime import datetime, date, timedelta
from typing import Optional

DB = "botfactory.db"


# ─── Schema ─────────────────────────────────────────────────────────────────

async def init_db():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id          INTEGER PRIMARY KEY,
                username         TEXT    DEFAULT '',
                full_name        TEXT    DEFAULT '',
                is_premium       INTEGER DEFAULT 0,
                premium_until    TEXT    DEFAULT NULL,
                daily_seconds    INTEGER DEFAULT 0,
                daily_bots       INTEGER DEFAULT 0,
                usage_reset_date TEXT    DEFAULT '',
                total_bots       INTEGER DEFAULT 0,
                joined_at        TEXT    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS bots (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                bot_name    TEXT    DEFAULT 'My Bot',
                description TEXT    NOT NULL,
                created_at  TEXT    DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );

            CREATE TABLE IF NOT EXISTS gift_requests (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                username    TEXT    DEFAULT '',
                card_code   TEXT    NOT NULL,
                plan        TEXT    DEFAULT '1month',
                status      TEXT    DEFAULT 'pending',
                created_at  TEXT    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS payments (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER NOT NULL,
                method          TEXT    NOT NULL,
                stars_amount    INTEGER DEFAULT 0,
                plan            TEXT    DEFAULT '1month',
                telegram_charge TEXT    DEFAULT '',
                created_at      TEXT    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS tiktok_submissions (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL,
                username      TEXT    DEFAULT '',
                tiktok_url    TEXT    NOT NULL,
                views_claimed INTEGER DEFAULT 0,
                status        TEXT    DEFAULT 'pending',
                days_granted  INTEGER DEFAULT 0,
                promo_key     TEXT    DEFAULT NULL,
                submitted_at  TEXT    DEFAULT CURRENT_TIMESTAMP,
                reviewed_at   TEXT    DEFAULT NULL
            );

            CREATE TABLE IF NOT EXISTS promo_keys (
                key_code   TEXT    PRIMARY KEY,
                days       INTEGER NOT NULL,
                label      TEXT    DEFAULT '',
                created_at TEXT    DEFAULT CURRENT_TIMESTAMP,
                used_by    INTEGER DEFAULT NULL,
                used_at    TEXT    DEFAULT NULL
            );
        """)
        await db.commit()

        # Safe migrations — add new columns to existing deployments
        for col_sql in [
            "ALTER TABLE users ADD COLUMN media_banned INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN is_lifetime  INTEGER DEFAULT 0",
        ]:
            try:
                await db.execute(col_sql)
                await db.commit()
            except Exception:
                pass  # column already exists


# ─── Users ───────────────────────────────────────────────────────────────────

async def get_or_create_user(user_id: int, username: str, full_name: str) -> dict:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
            row = await cur.fetchone()
        if not row:
            await db.execute(
                "INSERT INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
                (user_id, username, full_name)
            )
            await db.commit()
            async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
                row = await cur.fetchone()
        return dict(row)


async def get_user(user_id: int) -> Optional[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
            row = await cur.fetchone()
        return dict(row) if row else None


async def get_all_users() -> list[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users ORDER BY joined_at DESC") as cur:
            rows = await cur.fetchall()
        return [dict(r) for r in rows]


# ─── Usage / rate limiting ────────────────────────────────────────────────────

def _today() -> str:
    return str(date.today())


async def get_daily_usage(user_id: int) -> tuple[int, int]:
    """Returns (seconds_used_today, bots_created_today)."""
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT daily_seconds, daily_bots, usage_reset_date FROM users WHERE user_id = ?",
            (user_id,)
        ) as cur:
            row = await cur.fetchone()
        if not row or row["usage_reset_date"] != _today():
            return 0, 0
        return row["daily_seconds"], row["daily_bots"]


async def add_usage(user_id: int, seconds: int):
    today = _today()
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT usage_reset_date FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()

        if row and row["usage_reset_date"] == today:
            await db.execute(
                "UPDATE users SET daily_seconds = daily_seconds + ?, daily_bots = daily_bots + 1,"
                " total_bots = total_bots + 1 WHERE user_id = ?",
                (seconds, user_id)
            )
        else:
            await db.execute(
                "UPDATE users SET daily_seconds = ?, daily_bots = 1, total_bots = total_bots + 1,"
                " usage_reset_date = ? WHERE user_id = ?",
                (seconds, today, user_id)
            )
        await db.commit()


# ─── Premium ──────────────────────────────────────────────────────────────────

async def is_premium(user_id: int) -> bool:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT is_premium, is_lifetime, premium_until FROM users WHERE user_id = ?",
            (user_id,)
        ) as cur:
            row = await cur.fetchone()
        if not row or not row["is_premium"]:
            return False
        if row["is_lifetime"]:
            return True  # lifetime never expires
        if row["premium_until"]:
            until = datetime.strptime(row["premium_until"], "%Y-%m-%d")
            if datetime.now() > until:
                async with aiosqlite.connect(DB) as db2:
                    await db2.execute(
                        "UPDATE users SET is_premium = 0, premium_until = NULL WHERE user_id = ?",
                        (user_id,)
                    )
                    await db2.commit()
                return False
        return True


async def grant_premium(user_id: int, months: int = 1):
    until = (datetime.now() + timedelta(days=30 * months)).strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "UPDATE users SET is_premium = 1, premium_until = ? WHERE user_id = ?",
            (until, user_id)
        )
        await db.commit()


async def grant_premium_days(user_id: int, days: int):
    """Grant premium for an exact number of days. Extends existing premium if active."""
    user = await get_user(user_id)
    base = datetime.now()
    if user and user.get("is_premium") and user.get("premium_until"):
        try:
            current_until = datetime.strptime(user["premium_until"], "%Y-%m-%d")
            if current_until > base:
                base = current_until  # extend from current expiry
        except ValueError:
            pass
    until = (base + timedelta(days=days)).strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "UPDATE users SET is_premium = 1, premium_until = ? WHERE user_id = ?",
            (until, user_id)
        )
        await db.commit()


async def grant_lifetime_premium(user_id: int):
    """Grant permanent (lifetime) premium — never expires."""
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "UPDATE users SET is_premium = 1, is_lifetime = 1, premium_until = NULL"
            " WHERE user_id = ?",
            (user_id,)
        )
        await db.commit()


# ─── Media ban ────────────────────────────────────────────────────────────────

async def is_media_banned(user_id: int) -> bool:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT media_banned FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
        return bool(row and row["media_banned"])


async def set_media_ban(user_id: int, banned: bool):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "UPDATE users SET media_banned = ? WHERE user_id = ?",
            (1 if banned else 0, user_id)
        )
        await db.commit()


# ─── Bot history ──────────────────────────────────────────────────────────────

async def save_bot(user_id: int, bot_name: str, description: str):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO bots (user_id, bot_name, description) VALUES (?, ?, ?)",
            (user_id, bot_name, description)
        )
        await db.commit()


async def get_user_bots(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM bots WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
            (user_id,)
        ) as cur:
            rows = await cur.fetchall()
        return [dict(r) for r in rows]


# ─── Gift cards ───────────────────────────────────────────────────────────────

async def save_gift_request(user_id: int, username: str, card_code: str, plan: str) -> int:
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "INSERT INTO gift_requests (user_id, username, card_code, plan) VALUES (?, ?, ?, ?)",
            (user_id, username, card_code, plan)
        )
        await db.commit()
        return cur.lastrowid


async def get_pending_gift_requests() -> list[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM gift_requests WHERE status = 'pending' ORDER BY created_at DESC"
        ) as cur:
            rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def resolve_gift_request(request_id: int, action: str) -> Optional[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM gift_requests WHERE id = ?", (request_id,)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            return None
        await db.execute(
            "UPDATE gift_requests SET status = ? WHERE id = ?", (action, request_id)
        )
        await db.commit()
        return dict(row)


# ─── Payments ─────────────────────────────────────────────────────────────────

async def log_payment(user_id: int, method: str, stars: int, plan: str, charge_id: str = ""):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO payments (user_id, method, stars_amount, plan, telegram_charge)"
            " VALUES (?, ?, ?, ?, ?)",
            (user_id, method, stars, plan, charge_id)
        )
        await db.commit()


# ─── TikTok submissions ───────────────────────────────────────────────────────

async def save_tiktok_submission(
    user_id: int, username: str, tiktok_url: str, views_claimed: int
) -> int:
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "INSERT INTO tiktok_submissions (user_id, username, tiktok_url, views_claimed)"
            " VALUES (?, ?, ?, ?)",
            (user_id, username, tiktok_url, views_claimed)
        )
        await db.commit()
        return cur.lastrowid


async def get_pending_tiktok_submissions() -> list[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM tiktok_submissions WHERE status = 'pending' ORDER BY submitted_at DESC"
        ) as cur:
            rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def resolve_tiktok_submission(
    sub_id: int, status: str, days_granted: int = 0, promo_key: str = ""
) -> Optional[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM tiktok_submissions WHERE id = ?", (sub_id,)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            return None
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(
            "UPDATE tiktok_submissions SET status=?, days_granted=?, promo_key=?, reviewed_at=?"
            " WHERE id=?",
            (status, days_granted, promo_key, now, sub_id)
        )
        await db.commit()
        return dict(row)


async def get_user_tiktok_submission_count(user_id: int) -> int:
    """Returns how many pending/approved submissions the user has in the last 30 days."""
    async with aiosqlite.connect(DB) as db:
        cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
        async with db.execute(
            "SELECT COUNT(*) FROM tiktok_submissions"
            " WHERE user_id = ? AND status != 'rejected' AND submitted_at >= ?",
            (user_id, cutoff)
        ) as cur:
            row = await cur.fetchone()
        return row[0] if row else 0


# ─── Promo keys ───────────────────────────────────────────────────────────────

def _generate_key() -> str:
    chars = string.ascii_uppercase + string.digits
    segs = ["".join(secrets.choice(chars) for _ in range(4)) for _ in range(3)]
    return f"BF-{'-'.join(segs)}"


async def create_promo_key(days: int, label: str = "") -> str:
    """Generate a unique promo key for the given number of days. Returns the key string."""
    async with aiosqlite.connect(DB) as db:
        for _ in range(10):  # collision guard
            key = _generate_key()
            try:
                await db.execute(
                    "INSERT INTO promo_keys (key_code, days, label) VALUES (?, ?, ?)",
                    (key, days, label)
                )
                await db.commit()
                return key
            except Exception:
                continue  # key collision, try again
    raise RuntimeError("Could not generate a unique promo key after 10 attempts.")


async def redeem_promo_key(key_code: str, user_id: int) -> Optional[int]:
    """
    Attempts to redeem a key for user_id.
    Returns the number of days granted, or None if key is invalid/already used.
    """
    key_code = key_code.strip().upper()
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM promo_keys WHERE key_code = ?", (key_code,)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            return None   # key doesn't exist
        if row["used_by"] is not None:
            return None   # already redeemed
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(
            "UPDATE promo_keys SET used_by = ?, used_at = ? WHERE key_code = ?",
            (user_id, now, key_code)
        )
        await db.commit()
        return row["days"]
