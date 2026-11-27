# Telegram-команды и callback-обработчики.
# Кнопку «Принять» нажимает участник; ссылку передачи получает создатель оффера.
import html
import logging

from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message, CallbackQuery, InlineQuery, InlineQueryResultArticle,
    InputTextMessageContent,
)
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from config import settings
from bot.keyboards import offer_keyboard, wallet_keyboard
from services.offers import (
    parse_offer_args, create_new_offer, accept_offer, check_offer, build_offer_transfer_link,
)
from database import get_offer, list_user_offers, reject_offer_once

router = Router()
log = logging.getLogger("nft_offer_bot")

def safe(value):
    return html.escape(str(value or ""))

def format_price(value):
    from decimal import Decimal, InvalidOperation
    try:
        raw = str(value or "0").replace(" GRAM", "").replace(",", ".")
        number = Decimal(raw)
        if not number.is_finite():
            return safe(value)
        rendered = format(number, "f")
        if "." in rendered:
            rendered = rendered.rstrip("0").rstrip(".")
        return rendered
    except (InvalidOperation, ValueError):
        return safe(value)

def offer_text(offer_id, nft, price, fragment_url=None, username=None):
    display_name = f"@{safe(username)}" if username else "Пользователь"
    fragment_line = f"{safe(fragment_url)}\n\n" if fragment_url else ""
    amount = format_price(price) if price else None
    price_line = f"Предложение: <b>{amount} ◆ GRAM</b>" if amount else "Цена не указана"
    collection = safe(nft.get("collection") or "Коллекция не определена")
    return (
        fragment_line
        + f"{display_name} предлагает Вам\n"
        + f"коллекционный предмет <b>{safe(nft.get('name'))}</b>\n"
        + f"Коллекция: <b>{collection}</b>\n"
        + price_line + "\n\n"
        + f"Предложение активно ещё {settings.offer_ttl_hours} ч.\n"
        + f"<code>ID: {safe(offer_id)}</code>"
    )

async def notify_admins(bot, message_text):
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(admin_id, message_text)
        except Exception as exc:
            log.warning("Не удалось отправить уведомление админу %s: %s", admin_id, exc)

@router.message(CommandStart())
async def start(message: Message):
    me = await message.bot.get_me()
    username = me.username or "YourBot"
    await message.answer(
        f"Добро пожаловать в {safe(settings.service_title)}!\n\n"
        "Создавайте предложения по TON NFT. Владелец открывает подготовленную ссылку в совместимом кошельке и подтверждает транзакцию вручную.\n\n"
        "Создать предложение:\n<code>/offer NFT_ITEM_ADDRESS 250 https://fragment.com/number/88809379370</code>\n\n"
        "Inline Mode:\n"
        f"<code>@{safe(username)} NFT_ITEM_ADDRESS 250</code>\n\n"
        "Цена в GRAM пока информационная. Бот не является сервисом Fragment."
    )

@router.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "<b>КОМАНДЫ</b>\n"
        "/start — запуск\n"
        "/help — справка\n"
        "/offer NFT_ITEM_ADDRESS [PRICE] [FRAGMENT_URL] — создать предложение\n"
        "/transfer OFFER_ID — открыть передачу для владельца NFT\n"
        "/status OFFER_ID — проверить статус\n"
        "/myoffers — мои предложения\n"
        "/wallet — настроенный кошелёк-получатель\n"
        "/terms — безопасность\n\n"
        "<b>Примеры</b>\n"
        "<code>/offer EQ... 250</code>\n"
        "<code>/offer EQ... 250 https://fragment.com/number/88809379370</code>\n"
        "<code>/offer EQ... 250 https://fragment.com/username/example</code>\n\n"
        "Укажите адрес NFT item-контракта."
    )

@router.message(Command("wallet"))
async def wallet_cmd(message: Message):
    await message.answer(
        "Настроенный новый владелец NFT (RECEIVER_WALLET):\n"
        f"<code>{safe(settings.receiver_wallet)}</code>\n\n"
        "Это адрес, на который перейдёт NFT после подтверждения владельцем."
    )

@router.message(Command("terms"))
async def terms_cmd(message: Message):
    await message.answer(
        "<b>УСЛОВИЯ И БЕЗОПАСНОСТЬ</b>\n"
        "• Цена в GRAM — только информационная, оплаты нет.\n"
        "• NFT переводится напрямую через TEP-62. Аукционов нет.\n"
        "• Владелец NFT открывает ссылку в TON-кошельке и сам подтверждает транзакцию.\n"
        "• Новый владелец — RECEIVER_WALLET.\n"
        "• Перед подписью проверьте NFT-контракт, сеть, сумму и адрес получателя.\n"
        "• Никогда не вводите seed phrase или private key."
    )

@router.message(Command("offer"))
async def offer_cmd(message: Message):
    raw = (message.text or "").partition(" ")[2].strip()
    try:
        address, price, fragment_url, item_label = parse_offer_args(raw)
        offer_id, nft = await create_new_offer(address, price, message.from_user.id,
                                                message.chat.id, fragment_url, item_label)
        await notify_admins(message.bot, f"🆕 Создано NFT-предложение\nID: {offer_id}\nNFT: {safe(nft['name'])}\nСоздатель: {message.from_user.id}")
        caption = offer_text(offer_id, nft, price, fragment_url)
        # При Fragment URL не прикрепляем NFT-фото: Telegram должен строить preview именно ссылки.
        if nft.get("image") and not fragment_url:
            try:
                await message.answer_photo(photo=nft["image"], caption=caption,
                                           reply_markup=offer_keyboard(offer_id))
                return
            except Exception as exc:
                log.warning("Не удалось отправить NFT image: %s", exc)
        await message.answer(caption, reply_markup=offer_keyboard(offer_id),
                             disable_web_page_preview=not bool(fragment_url))
    except ValueError as exc:
        await message.answer(f"⚠️ {safe(exc)}")
    except Exception:
        log.exception("offer command failed")
        await message.answer("Не удалось создать предложение. Проверьте NFT item-адрес и доступность TonAPI.")

@router.message(Command("transfer"))
async def transfer_cmd(message: Message):
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Использование: <code>/transfer OFFER_ID</code>")
        return
    offer_id = parts[1].strip().upper()
    offer = await get_offer(offer_id)
    if not offer:
        await message.answer("Предложение не найдено.")
        return
    if offer["creator_id"] != message.from_user.id:
        await message.answer("Открыть подтверждение может только создатель предложения.")
        return
    if offer["status"] not in ("PENDING_WALLET_APPROVAL", "SUBMITTED"):
        await message.answer(f"Сейчас передача недоступна. Статус: {safe(offer['status'])}")
        return
    try:
        _, link = await build_offer_transfer_link(offer_id)
        await message.answer(
            "Откройте ссылку в кошельке, проверьте NFT и адрес получателя, затем подтвердите транзакцию вручную.",
            reply_markup=wallet_keyboard(offer_id, link),
        )
    except ValueError as exc:
        await message.answer(safe(exc))

@router.message(Command("status"))
async def status_cmd(message: Message):
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Использование: <code>/status OFFER_ID</code>")
        return
    try:
        offer, confirmed = await check_offer(parts[1].strip().upper())
        await message.answer(
            f"Предложение <code>{offer['offer_id']}</code>\n"
            f"Статус: <b>{safe(offer['status'])}</b>\n"
            f"NFT: <code>{safe(offer['nft_address'])}</code>\n"
            f"Новый владелец: <code>{safe(offer['receiver_wallet'])}</code>\n"
            + ("Передача подтверждена: TonAPI показывает нового владельца."
               if confirmed else "Передача пока не подтверждена.")
        )
    except ValueError as exc:
        await message.answer(safe(exc))
    except Exception:
        log.exception("status check failed")
        await message.answer("Не удалось проверить состояние NFT через TonAPI.")

@router.message(Command("myoffers"))
async def myoffers_cmd(message: Message):
    rows = await list_user_offers(message.from_user.id)
    if not rows:
        await message.answer("У вас пока нет созданных предложений.")
        return
    lines = ["<b>Последние предложения:</b>"]
    for row in rows:
        lines.append(
            f"• <code>{safe(row['offer_id'])}</code> — {safe(row['nft_name'])} — "
            f"<b>{safe(row['status'])}</b>"
        )
    lines.append("\nПосле принятия: <code>/transfer OFFER_ID</code>")
    await message.answer("\n".join(lines))

@router.callback_query(F.data.startswith("accept:"))
async def accept_callback(call: CallbackQuery):
    offer_id = call.data.split(":", 1)[1].upper()
    try:
        offer, nft = await accept_offer(offer_id)
        _, transfer_link = await build_offer_transfer_link(offer_id)
        keyboard = wallet_keyboard(offer_id, transfer_link)
        owner_message = (
            f"🔔 <b>Ваше NFT-предложение принято</b>\n\n"
            f"NFT: <b>{safe(offer['nft_name'])}</b>\n"
            f"Получатель: <code>{safe(offer['receiver_wallet'])}</code>\n\n"
            "Откройте ссылку в TON-кошельке, проверьте NFT и адрес получателя, "
            "затем подтвердите транзакцию вручную."
        )
        try:
            await call.bot.send_message(offer["creator_id"], owner_message, reply_markup=keyboard)
            delivered = True
        except TelegramForbiddenError:
            delivered = False
        except Exception:
            log.exception("Не удалось отправить владельцу ссылку на передачу NFT")
            delivered = False

        reply = ("Запрос принят. Владельцу NFT отправлена ссылка для подтверждения."
                 if delivered else
                 f"Запрос принят, но бот не может написать владельцу. Пусть он откроет бота через /start, затем выполнит /transfer {offer_id}.")
        if call.message:
            try:
                if call.message.photo:
                    await call.message.edit_caption(caption="🟡 <b>Предложение принято</b>\n" + safe(reply),
                                                    reply_markup=None)
                else:
                    await call.message.edit_text("🟡 <b>Предложение принято</b>\n" + safe(reply),
                                                 reply_markup=None, disable_web_page_preview=True)
            except TelegramBadRequest:
                pass
        await call.answer("Запрос передан владельцу NFT.", show_alert=True)
        await notify_admins(call.bot, f"🟢 Предложение принято\nID: {offer_id}\nNFT: {offer['nft_name']}\nПолучатель: {offer['receiver_wallet']}")
    except ValueError as exc:
        await call.answer(str(exc)[:190], show_alert=True)
    except Exception:
        log.exception("accept callback failed")
        await call.answer("Не удалось принять предложение. Попробуйте позже.", show_alert=True)

@router.callback_query(F.data.startswith("reject:"))
async def reject_callback(call: CallbackQuery):
    offer_id = call.data.split(":", 1)[1].upper()
    offer = await get_offer(offer_id)
    if not offer:
        await call.answer("Предложение не найдено.", show_alert=True)
        return
    if offer["status"] != "CREATED":
        await call.answer("Это предложение уже обработано.", show_alert=True)
        return
    if not await reject_offer_once(offer_id):
        await call.answer("Предложение уже обработано.", show_alert=True)
        return
    if call.message:
        try:
            if call.message.photo:
                await call.message.edit_caption(caption="✕ <b>Предложение отклонено.</b>", reply_markup=None)
            else:
                await call.message.edit_text("✕ <b>Предложение отклонено.</b>", reply_markup=None)
        except TelegramBadRequest:
            pass
    await call.answer("Предложение отклонено.")
    await notify_admins(call.bot, f"🔴 Предложение отклонено\nID: {offer_id}\nNFT: {offer.get('nft_name')}")

@router.callback_query(F.data.startswith("check:"))
async def check_callback(call: CallbackQuery):
    offer_id = call.data.split(":", 1)[1].upper()
    try:
        offer, confirmed = await check_offer(offer_id)
        await call.answer(
            "Передача подтверждена." if confirmed else "Пока не подтверждено. Повторите проверку позже.",
            show_alert=True,
        )
        if confirmed:
            await notify_admins(call.bot, f"✅ Передача NFT подтверждена\nID: {offer_id}\nNFT: {offer.get('nft_name')}")
    except Exception:
        log.exception("check callback failed")
        await call.answer("Не удалось проверить блокчейн-состояние.", show_alert=True)

@router.inline_query()
async def inline_query(query: InlineQuery):
    try:
        address, price, fragment_url, item_label = parse_offer_args(query.query)
        offer_id, nft = await create_new_offer(address, price, query.from_user.id, None, fragment_url, item_label)
        await notify_admins(query.bot, f"🆕 Создано NFT-предложение\nID: {offer_id}\nNFT: {safe(nft['name'])}\nСоздатель: {query.from_user.id}")
        text = offer_text(offer_id, nft, price, fragment_url, query.from_user.username)
        result = InlineQueryResultArticle(
            id=offer_id,
            title=f"{nft['name']} — {format_price(price) if price else 'без цены'}",
            description=f"{nft['collection']} · TON NFT offer",
            input_message_content=InputTextMessageContent(
                message_text=text, parse_mode="HTML", disable_web_page_preview=not bool(fragment_url)
            ),
            reply_markup=offer_keyboard(offer_id),
        )
        await query.answer([result], cache_time=0, is_personal=True)
    except ValueError as exc:
        await query.answer([InlineQueryResultArticle(
            id="bad_query", title="Проверьте формат", description=str(exc),
            input_message_content=InputTextMessageContent(message_text=f"⚠️ {safe(exc)}")
        )], cache_time=0, is_personal=True)
    except Exception:
        log.exception("inline query failed")
        await query.answer([InlineQueryResultArticle(
            id="api_error", title="Не удалось проверить NFT", description="Проверьте адрес и TonAPI.",
            input_message_content=InputTextMessageContent(message_text="Не удалось получить данные NFT. Попробуйте позже.")
        )], cache_time=0, is_personal=True)
