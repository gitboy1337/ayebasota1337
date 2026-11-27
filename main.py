# Точка входа приложения. Здесь запускается Telegram-бот и инициализируется БД.
import asyncio
import logging
from dotenv import load_dotenv

# Загружаем .env для локального запуска; BotHost передаёт переменные сам.
load_dotenv()

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import settings
from database import init_db
from bot.handlers import router

async def main():
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    log = logging.getLogger("nft_offer_bot")

    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN не задан. Добавьте его в переменные BotHost.")
    if settings.network not in ("mainnet", "testnet"):
        raise RuntimeError("NETWORK должен быть mainnet или testnet.")

    # Проверяем критичные адреса до запуска polling.
    from ton.addresses import validate_address
    validate_address(settings.receiver_wallet, "RECEIVER_WALLET")

    await init_db()
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    me = await bot.get_me()
    log.info("\n" + "=" * 54 + "\n"
             "   TON NFT OFFERS — BOT ONLINE\n"
             f"   Bot: @{me.username}\n"
             f"   Network: {settings.network}\n"
             f"   Receiver: {settings.receiver_wallet}\n"
             f"   Admin IDs: {sorted(settings.admin_ids) or 'не заданы'}\n"
             "   Database: " + settings.database_path + "\n"
             "   Status: READY\n" + "=" * 54)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
