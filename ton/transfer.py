# Формирование TEP-62 transfer body и ссылки для TON-кошелька.
# Бот не получает seed phrase/private key и не подписывает транзакции.
import base64
import secrets
from decimal import Decimal, InvalidOperation

from tonsdk.boc import Cell

from config import settings
from ton.addresses import validate_address, friendly_address

NFT_TRANSFER_OPCODE = 0x5FCC3D14

def ton_to_nano(value: Decimal) -> int:
    try:
        amount = Decimal(value) * Decimal(1_000_000_000)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Некорректное значение DEFAULT_ATTACHED_TON.")
    if amount != amount.to_integral_value() or amount <= 0:
        raise ValueError("DEFAULT_ATTACHED_TON должен быть положительным числом до 9 знаков после запятой.")
    return int(amount)

def build_nft_transfer_payload(new_owner: str, response_destination: str,
                               query_id: int | None = None,
                               forward_amount_nano: int = 0) -> str:
    """Вернуть стандартный Base64 BOC тела TEP-62 transfer."""
    owner = validate_address(new_owner, "new_owner")
    response = validate_address(response_destination, "response_destination")
    if query_id is None:
        query_id = secrets.randbits(64)
    if not (0 <= query_id < 2**64):
        raise ValueError("query_id должен помещаться в uint64.")
    if not (0 <= forward_amount_nano < 2**120):
        raise ValueError("Некорректный forward_amount.")

    body = Cell()
    body.bits.write_uint(NFT_TRANSFER_OPCODE, 32)
    body.bits.write_uint(query_id, 64)
    body.bits.write_address(owner)
    body.bits.write_address(response)
    body.bits.write_bit(0)  # custom_payload: none
    body.bits.write_grams(forward_amount_nano)
    body.bits.write_bit(0)  # forward_payload: empty cell inline (Either left)
    return base64.b64encode(body.to_boc(False)).decode("ascii")

def build_ton_transfer_link(nft_address: str, new_owner: str,
                            response_destination: str) -> str:
    """Сформировать ton://transfer deep link с URL-safe BOC в параметре bin."""
    nft = validate_address(nft_address, "NFT item")
    network = "-3" if settings.network == "testnet" else "-239"
    nft_friendly = nft.to_string(
        is_user_friendly=True,
        is_url_safe=True,
        is_bounceable=True,
        is_test_only=(network == "-3"),
    )
    boc = build_nft_transfer_payload(
        new_owner, response_destination,
        forward_amount_nano=settings.forward_amount_nano,
    )
    # Deep-link bin использует URL-safe Base64; удаляем padding для безопасного URL.
    bin_value = base64.urlsafe_b64encode(base64.b64decode(boc)).decode("ascii").rstrip("=")
    amount = ton_to_nano(settings.default_attached_ton)
    return f"ton://transfer/{nft_friendly}?amount={amount}&bin={bin_value}"

def describe_transfer(nft_address: str, new_owner: str, response_destination: str) -> dict:
    return {
        "destination_contract": friendly_address(nft_address, settings.network == "testnet"),
        "new_owner": friendly_address(new_owner, settings.network == "testnet"),
        "response_destination": friendly_address(response_destination, settings.network == "testnet"),
        "attached_nano": ton_to_nano(settings.default_attached_ton),
        "forward_amount_nano": settings.forward_amount_nano,
    }
