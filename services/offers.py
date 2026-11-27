# Бизнес-логика предложений и подготовка ссылки на ручное подтверждение NFT-передачи.
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from config import settings
from database import create_offer, get_offer, update_offer, claim_offer_for_accept
from ton.tonapi import get_nft
from ton.transfer import build_ton_transfer_link
from ton.addresses import canonical_address

def utc_now():
    return datetime.now(timezone.utc)

def parse_offer_args(text: str):
    # Формат: NFT_ITEM_ADDRESS [PRICE] [GRAM] [Fragment URL или username/slug|number/digits]
    parts = text.strip().split()
    if not parts:
        raise ValueError("Формат: /offer NFT_ADDRESS [PRICE] [GRAM] [FRAGMENT_URL]")
    address = parts[0]
    price = None
    if len(parts) >= 2:
        raw_price = parts[1].replace(",", ".")
        try:
            from decimal import Decimal
            value = Decimal(raw_price)
            if not value.is_finite() or value <= 0 or value > Decimal("1000000000000"):
                raise ValueError
            rendered = format(value, "f")
            if "." in rendered:
                rendered = rendered.rstrip("0").rstrip(".")
            price = f"{rendered} GRAM"
        except Exception:
            raise ValueError("Цена должна быть положительным числом, например 250.")
    extra = parts[2:]
    if extra and extra[0].lower() in ("gram", "grams"):
        extra = extra[1:]
    fragment_url = None
    if extra:
        if len(extra) != 1:
            raise ValueError("Укажите одну Fragment-ссылку.")
        raw = extra[0].strip()
        if raw.startswith("https://"):
            from urllib.parse import urlparse
            parsed = urlparse(raw)
            if parsed.netloc.lower() != "fragment.com" or parsed.scheme != "https":
                raise ValueError("Разрешены только HTTPS-ссылки домена fragment.com.")
            path = parsed.path.strip("/")
        else:
            path = raw.strip("/")
        pieces = path.split("/")
        if len(pieces) != 2 or pieces[0] not in ("username", "number") or not pieces[1]:
            raise ValueError("Fragment: используйте /username/SLUG или /number/ЦИФРЫ.")
        if pieces[0] == "number" and not pieces[1].isdigit():
            raise ValueError("Для Fragment number допускаются только цифры.")
        if any(c in pieces[1] for c in "?#"):
            raise ValueError("Некорректный Fragment identifier.")
        fragment_url = "https://fragment.com/" + path
    return address, price, fragment_url, None

async def create_new_offer(address, price, creator_id, chat_id, fragment_url=None, item_label=None):
    nft = await get_nft(address)
    if canonical_address(nft["owner"]) == canonical_address(settings.receiver_wallet):
        raise ValueError("Этот NFT уже находится на настроенном кошельке-получателе.")
    offer_id = uuid4().hex[:12].upper()
    expires = (utc_now() + timedelta(hours=settings.offer_ttl_hours)).isoformat()
    await create_offer({
        "offer_id": offer_id,
        "creator_id": creator_id,
        "chat_id": chat_id,
        "nft_address": address,
        "nft_name": nft["name"],
        "collection_name": nft["collection"],
        "image_url": nft["image"],
        "fragment_url": fragment_url,
        "item_label": item_label,
        "original_owner": nft["owner"],
        "receiver_wallet": settings.receiver_wallet,
        "display_price": price or "Не указана",
        "expires_at": expires,
    })
    return offer_id, nft

async def accept_offer(offer_id):
    offer = await get_offer(offer_id)
    if not offer:
        raise ValueError("Предложение не найдено.")
    if offer["status"] != "CREATED":
        raise ValueError(f"Предложение уже имеет статус {offer['status']}.")
    if datetime.fromisoformat(offer["expires_at"]) < utc_now():
        await update_offer(offer_id, status="EXPIRED")
        raise ValueError("Срок предложения истёк.")
    live_nft = await get_nft(offer["nft_address"])
    if canonical_address(live_nft["owner"]) != canonical_address(offer["original_owner"]):
        await update_offer(offer_id, status="FAILED",
                           last_error="NFT owner изменился после создания предложения.")
        raise ValueError("Владелец NFT изменился. Предложение больше нельзя принять.")
    # Транзакция не подписывается на стороне принимающего. Ссылку получает создатель оффера,
    # потому что именно его кошелёк должен совпасть с on-chain владельцем.
    if not await claim_offer_for_accept(offer_id):
        raise ValueError("Предложение уже принято или отклонено другим пользователем.")
    offer["status"] = "PENDING_WALLET_APPROVAL"
    return offer, live_nft

async def build_offer_transfer_link(offer_id: str) -> tuple[dict, str]:
    """Собрать deep link для оффера без подключения или проверки кошелька."""
    offer = await get_offer(offer_id)
    if not offer:
        raise ValueError("Предложение не найдено.")
    if offer["status"] not in ("PENDING_WALLET_APPROVAL", "SUBMITTED"):
        raise ValueError(f"Передача недоступна. Текущий статус: {offer['status']}.")
    if datetime.fromisoformat(offer["expires_at"]) < utc_now():
        await update_offer(offer_id, status="EXPIRED")
        raise ValueError("Срок предложения истёк.")
    if canonical_address(offer["receiver_wallet"]) == canonical_address(offer["original_owner"]):
        raise ValueError("NFT уже принадлежит настроенному кошельку-получателю.")
    link = build_ton_transfer_link(
        nft_address=offer["nft_address"],
        new_owner=offer["receiver_wallet"],
        response_destination=offer["original_owner"],
    )
    return offer, link


async def check_offer(offer_id):
    offer = await get_offer(offer_id)
    if not offer:
        raise ValueError("Предложение не найдено.")
    if offer["status"] == "CONFIRMED":
        return offer, True
    if offer["status"] in ("REJECTED", "EXPIRED", "FAILED"):
        return offer, False
    if datetime.fromisoformat(offer["expires_at"]) < utc_now():
        await update_offer(offer_id, status="EXPIRED")
        offer["status"] = "EXPIRED"
        return offer, False
    live_nft = await get_nft(offer["nft_address"])
    live_owner = canonical_address(live_nft["owner"])
    receiver = canonical_address(offer["receiver_wallet"])
    original = canonical_address(offer["original_owner"])
    # CONFIRMED выставляется только после независимого on-chain owner-check.
    confirmed = offer["status"] in ("PENDING_WALLET_APPROVAL", "SUBMITTED") and live_owner == receiver
    if confirmed:
        await update_offer(offer_id, status="CONFIRMED")
        offer["status"] = "CONFIRMED"
    elif live_owner != original and offer["status"] in ("PENDING_WALLET_APPROVAL", "SUBMITTED"):
        await update_offer(offer_id, status="FAILED",
                           last_error="NFT перешёл на неожиданный адрес; требуется ручная проверка.")
        offer["status"] = "FAILED"
    return offer, confirmed
