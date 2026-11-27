# Отчёт о проверке изменённого проекта

## Удалено

- Mini App: `web/index.html` и `web/assets/icon.png`.
- HTTP-сервер Mini App, manifest и API: `webapp.py`.
- Запуск HTTP-сервера из `main.py`.
- Поля `PUBLIC_BASE_URL` и `PORT`, HTTPS-проверка и ссылки на web app.
- TON Connect обработчики, требующие connected wallet, а также обработка callback об отправке от TON Connect.

`aiohttp` оставлен: он используется `ton/tonapi.py` для запросов к TonAPI. `tonsdk` оставлен: он используется для адресов и TEP-62 BOC.

## Изменено

- `ton/transfer.py` теперь формирует TEP-62 BOC и ссылку `ton://transfer/{NFT_ITEM}?amount={NANO}&bin={BOC}`. BOC для `bin` преобразуется в URL-safe Base64 без padding.
- `services/offers.py` формирует ссылку для конкретного оффера без подключения кошелька. `CONFIRMED` устанавливается только после проверки фактического owner через TonAPI.
- `bot/handlers.py` отправляет владельцу оффера кнопку обычного открытия кошелька; `/transfer` повторно выдаёт эту ссылку.
- `bot/keyboards.py` сохраняет две кнопки после принятия: открытие кошелька и проверка передачи.
- `main.py`, `config.py`, `.env.example`, `Procfile`, `Dockerfile`, `README_RU.md` и `PROGRAMMER_NOTES_RU.md` обновлены под polling без web-сервера.
- `tests/test_transfer.py` дополнен проверкой deep link и BOC.

## Сохранено

Создание офферов, `/offer`, Inline Mode, информация о NFT, отображение цены GRAM и Fragment-ссылок, кнопки Accept/Reject, атомарная защита от повторного принятия/отклонения, сроки действия, SQLite, `/status`, `/myoffers`, `/wallet`, `/terms`, уведомления и TonAPI.

Существующая проверка неизменности on-chain владельца при принятии оффера сохранена. Она не требует TON Connect и предотвращает принятие устаревшего предложения.

## Проверки

- `compileall` для проекта — **успешно**.
- Разбор всех Python-файлов через `ast.parse` — **успешно**.
- Поиск оставшихся ссылок на runtime TON Connect / Mini App / web server — **успешно**: в исполняемом коде таких ссылок нет.
- Проверка конфигурации без `PUBLIC_BASE_URL` — **успешно**: `config.py` больше не читает эту переменную.
- `unittest discover` — **не выполнено успешно**: тестовый импорт остановился на `ModuleNotFoundError: tonsdk`.
- Установка `aiogram`, `aiosqlite` и `tonsdk` для тестирования — **не удалась**, так как среда не имеет доступа к PyPI. Эти зависимости перечислены в `requirements.txt` и устанавливаются на BotHost обычной командой `pip install -r requirements.txt`.
- Полные импорты, Telegram keyboard tests, сценарии SQLite/handlers, запуск polling и BotHost — **не удалось выполнить** из-за отсутствия `aiogram`, `aiosqlite` и `tonsdk` в текущей среде.
- Формирование и реальная передача NFT через Keeper/другой кошелёк — **не проверялись**. Проверка должна быть выполнена на testnet с тестовым NFT.

## Важное замечание

Нажатие кнопки или открытие deep link не меняет статус на `CONFIRMED`. Подтверждение выставляется только после того, как TonAPI показывает заданный `RECEIVER_WALLET` текущим владельцем NFT. Совместимость `ton://transfer` и отображение бинарного BOC зависят от кошелька; перед mainnet требуется ручной testnet-тест.


## Дополнительное изменение
- Убрана блокирующая проверка `interfaces` на наличие `nft_item` при чтении NFT из TonAPI. Если TonAPI вернул данные NFT и адрес владельца, отсутствие этого маркера больше не мешает созданию предложения.
