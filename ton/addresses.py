# Валидация и нормализация TON-адресов через tonsdk.
from tonsdk.utils import Address

def validate_address(value: str, label: str = "address") -> Address:
    try:
        addr = Address(value.strip())
        # Address constructor проверяет формат friendly/raw адреса.
        return addr
    except Exception as exc:
        raise ValueError(f"{label}: некорректный TON-адрес.") from exc

def friendly_address(value: str, test_only: bool = False) -> str:
    addr = validate_address(value)
    return addr.to_string(
        is_user_friendly=True,
        is_url_safe=True,
        is_bounceable=True,
        is_test_only=test_only,
    )


def canonical_address(value: str) -> str:
    """Единый raw-формат для сравнения TON-адресов независимо от friendly/raw записи."""
    addr = validate_address(value)
    return addr.to_string(is_user_friendly=False)
