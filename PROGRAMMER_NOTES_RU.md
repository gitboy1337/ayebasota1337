# Заметки программисту

## Архитектура

Проект работает как Telegram polling bot. Отдельного HTTP-сервера, Mini App и TON Connect нет.

- `main.py` — инициализация SQLite и polling.
- `config.py` — переменные окружения.
- `bot/handlers.py` — команды, карточки офферов, Inline Mode, Accept/Reject, уведомления, проверка статуса.
- `bot/keyboards.py` — клавиатуры карточки и открытия кошелька.
- `services/offers.py` — создание и жизненный цикл оффера, построение transfer link, on-chain owner-check.
- `ton/tonapi.py` — чтение NFT и владельца через TonAPI.
- `ton/transfer.py` — сериализация TEP-62 BOC и `ton://transfer` deep link.
- `ton/addresses.py` — валидация и нормализация адресов.
- `database.py` — SQLite, миграции и атомарные переходы статусов.
- `tests/test_transfer.py` — тесты сериализации и ссылки.

## TEP-62 payload

TL-B:

`transfer#5fcc3d14 query_id:uint64 new_owner:MsgAddress response_destination:MsgAddress custom_payload:(Maybe ^Cell) forward_amount:(VarUInteger 16) forward_payload:(Either Cell ^Cell)`

Сериализация:
- opcode `0x5fcc3d14`;
- случайный `query_id:uint64`;
- `new_owner = RECEIVER_WALLET`;
- `response_destination = original_owner`, сохранённый при создании оффера;
- `custom_payload = none`;
- `forward_amount = FORWARD_AMOUNT_NANO`;
- `forward_payload = empty inline cell`.

Deep link:

`ton://transfer/NFT_ITEM?amount=AMOUNT_NANO&bin=URL_SAFE_BASE64_BOC`

`amount` — `DEFAULT_ATTACHED_TON` в nanotons. `bin` — URL-safe Base64 без padding от BOC, содержащего тело TEP-62. Адрес назначения сообщения — NFT item-контракт. Новый владелец NFT указан внутри тела transfer.

## Статусы

- `CREATED` — оффер создан.
- `PENDING_WALLET_APPROVAL` — оффер принят; создателю отправлена ссылка на кошелёк.
- `CONFIRMED` — TonAPI показывает `RECEIVER_WALLET` владельцем NFT.
- `REJECTED`, `EXPIRED`, `FAILED` — отклонён, истёк или требует ручной проверки.

Не переводить статус в `CONFIRMED` по нажатию кнопки, открытию кошелька или возврату из deep link. Единственное подтверждение в текущей реализации — on-chain owner-check через TonAPI. `SUBMITTED` поддерживается как legacy статус для существующих баз.

## Переменные

Обязательные: `BOT_TOKEN`, `RECEIVER_WALLET`, `NETWORK`.

Дополнительные: `TON_API_KEY`, `TONAPI_BASE_URL`, `DEFAULT_ATTACHED_TON`, `FORWARD_AMOUNT_NANO`, `DATABASE_PATH`, `OFFER_TTL_HOURS`, `ADMIN_IDS`, `SERVICE_TITLE`, `LOG_LEVEL`.

`PUBLIC_BASE_URL` и `PORT` не используются. `aiohttp` остаётся в зависимостях, поскольку используется клиентом `ton/tonapi.py`.

## Важные ограничения

- Бот не может установить, что пользователь, открывший deep link, является владельцем NFT: TON Connect wallet identity check намеренно отсутствует.
- `response_destination` — сохранённый владелец на момент создания оффера; `accept_offer` сохраняет исходную проверку неизменности владельца.
- Для production-аудита полезно отдельно добавить сверку transaction hash и execution trace, но она не входит в это точечное изменение.
- Реальная совместимость deep link с конкретной версией Keeper/другого кошелька должна быть проверена вручную на testnet.
