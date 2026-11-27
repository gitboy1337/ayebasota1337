# SQLite-хранилище. В BotHost каталог DATABASE_PATH должен быть постоянным (persistent storage).
import aiosqlite
from pathlib import Path
from config import settings

async def init_db():
    Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(settings.database_path) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS offers (
            offer_id TEXT PRIMARY KEY,
            creator_id INTEGER NOT NULL,
            chat_id INTEGER,
            nft_address TEXT NOT NULL,
            nft_name TEXT,
            collection_name TEXT,
            image_url TEXT,
            fragment_url TEXT,
            item_label TEXT,
            original_owner TEXT NOT NULL,
            receiver_wallet TEXT NOT NULL,
            display_price TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            expires_at TEXT NOT NULL,
            transfer_link TEXT,
            last_error TEXT
        )
        """)
        # Мягкая миграция старой базы: добавляем поля для Fragment-ссылки и подписи предмета.
        cur = await db.execute("PRAGMA table_info(offers)")
        columns = {row[1] for row in await cur.fetchall()}
        if "fragment_url" not in columns:
            await db.execute("ALTER TABLE offers ADD COLUMN fragment_url TEXT")
        if "item_label" not in columns:
            await db.execute("ALTER TABLE offers ADD COLUMN item_label TEXT")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_offers_creator ON offers(creator_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_offers_status ON offers(status)")
        await db.commit()

async def create_offer(row):
    async with aiosqlite.connect(settings.database_path) as db:
        await db.execute("""
        INSERT INTO offers (
            offer_id, creator_id, chat_id, nft_address, nft_name, collection_name,
            image_url, fragment_url, item_label, original_owner, receiver_wallet, display_price, status, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'CREATED', ?)
        """, (
            row["offer_id"], row["creator_id"], row.get("chat_id"), row["nft_address"],
            row.get("nft_name"), row.get("collection_name"), row.get("image_url"),
            row.get("fragment_url"), row.get("item_label"), row["original_owner"], row["receiver_wallet"], row.get("display_price"),
            row["expires_at"]
        ))
        await db.commit()

async def get_offer(offer_id):
    async with aiosqlite.connect(settings.database_path) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM offers WHERE offer_id=?", (offer_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

async def update_offer(offer_id, status=None, transfer_link=None, last_error=None):
    fields, values = [], []
    if status is not None:
        fields.append("status=?"); values.append(status)
    if transfer_link is not None:
        fields.append("transfer_link=?"); values.append(transfer_link)
    if last_error is not None:
        fields.append("last_error=?"); values.append(last_error[:500])
    if not fields:
        return
    values.append(offer_id)
    async with aiosqlite.connect(settings.database_path) as db:
        await db.execute(f"UPDATE offers SET {', '.join(fields)} WHERE offer_id=?", values)
        await db.commit()

async def list_user_offers(user_id, limit=10):
    async with aiosqlite.connect(settings.database_path) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM offers WHERE creator_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        )
        return [dict(r) for r in await cur.fetchall()]


async def claim_offer_for_accept(offer_id):
    """Атомарно резервирует оффер: только один callback может принять его."""
    async with aiosqlite.connect(settings.database_path) as db:
        cur = await db.execute(
            "UPDATE offers SET status='PENDING_WALLET_APPROVAL' "
            "WHERE offer_id=? AND status='CREATED'",
            (offer_id,)
        )
        await db.commit()
        return cur.rowcount == 1

async def reject_offer_once(offer_id):
    """Атомарно отклоняет только ещё не обработанный оффер."""
    async with aiosqlite.connect(settings.database_path) as db:
        cur = await db.execute(
            "UPDATE offers SET status='REJECTED' WHERE offer_id=? AND status='CREATED'",
            (offer_id,)
        )
        await db.commit()
        return cur.rowcount == 1
