# Кнопки карточки предложения и действий после принятия.
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def offer_keyboard(offer_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✕ Отклонить", callback_data=f"reject:{offer_id}"),
            InlineKeyboardButton(text="✓ Принять", callback_data=f"accept:{offer_id}"),
        ]
    ])

def wallet_keyboard(offer_id, link):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Открыть в Keeper / TON Wallet", url=link)],
        [InlineKeyboardButton(text="Проверить передачу NFT", callback_data=f"check:{offer_id}")],
    ])
