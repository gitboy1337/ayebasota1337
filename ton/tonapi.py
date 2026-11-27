# Чтение NFT и владельца через TonAPI.
# TonAPI используется для получения метаданных и текущего владельца; отсутствие nft_item в interfaces не блокирует оффер.
import aiohttp
from config import settings

class TonAPIError(RuntimeError):
    pass

def _owner_address(data):
    owner = data.get("owner")
    if isinstance(owner, dict):
        return owner.get("address")
    if isinstance(owner, str):
        return owner
    return None

async def get_nft(address: str) -> dict:
    headers = {}
    if settings.ton_api_key:
        headers["Authorization"] = f"Bearer {settings.ton_api_key}"
    timeout = aiohttp.ClientTimeout(total=20)
    base = settings.tonapi_base_url.rstrip("/")
    if settings.network == "testnet" and "testnet" not in base:
        base = "https://testnet.tonapi.io/v2"
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        async with session.get(f"{base}/nfts/{address}") as response:
            if response.status == 404:
                raise ValueError("NFT item не найден в TonAPI.")
            if response.status == 429:
                raise TonAPIError("TonAPI ограничил частоту запросов. Повторите позже.")
            if response.status >= 500:
                raise TonAPIError(f"TonAPI временно недоступен (HTTP {response.status}).")
            if response.status != 200:
                body = await response.text()
                raise TonAPIError(f"TonAPI вернул HTTP {response.status}: {body[:200]}")
            data = await response.json()

    interfaces = data.get("interfaces") or []
    # Не требуем от TonAPI явного маркера nft_item: некоторые ответы API
    # не содержат interfaces, хотя endpoint вернул данные контракта.
    owner = _owner_address(data)
    if not owner:
        raise ValueError("TonAPI не вернул текущего владельца NFT.")
    metadata = data.get("metadata") or {}
    collection = data.get("collection") or {}
    image = metadata.get("image") or metadata.get("image_url")
    if image and image.startswith("ipfs://"):
        image = "https://ipfs.io/ipfs/" + image[7:]
    if image and not image.startswith("https://"):
        image = None
    return {
        "address": address,
        "name": metadata.get("name") or data.get("name") or "TON NFT",
        "collection": collection.get("name") or collection.get("address") or "Не определена",
        "owner": owner,
        "image": image,
        "interfaces": interfaces,
        "raw": data,
    }
