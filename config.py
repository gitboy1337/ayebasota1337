# Все настраиваемые параметры собраны здесь. Секреты задаются через Environment Variables.
import os
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class Settings:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    ton_api_key: str = os.getenv("TON_API_KEY", "")
    tonapi_base_url: str = os.getenv("TONAPI_BASE_URL", "https://tonapi.io/v2")
    receiver_wallet: str = os.getenv(
        "RECEIVER_WALLET",
        "UQAcEKZKyVqwJf98Rl1Er8q9AfJz2QFqhP43Ee8uw8SemHiT"
    )
    network: str = os.getenv("NETWORK", "mainnet").lower()
    default_attached_ton: Decimal = Decimal(os.getenv("DEFAULT_ATTACHED_TON", "0.050000001"))
    forward_amount_nano: int = int(os.getenv("FORWARD_AMOUNT_NANO", "0"))
    database_path: str = os.getenv("DATABASE_PATH", "data/offers.sqlite3")
    offer_ttl_hours: int = int(os.getenv("OFFER_TTL_HOURS", "24"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    admin_ids_raw: str = os.getenv("ADMIN_IDS", "")
    service_title: str = os.getenv("SERVICE_TITLE", "TON NFT Offers")

    @property
    def admin_ids(self):
        return {int(x.strip()) for x in self.admin_ids_raw.split(",") if x.strip().isdigit()}

settings = Settings()
