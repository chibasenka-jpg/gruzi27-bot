# Gruzi27bot — мониторинг авиабилетов

## Что отслеживает
- Москва (MOW) → Тбилиси (TBS) или Батуми (BUS), 19–21 марта 2027
- Батуми (BUS) → Москва (MOW), 25 марта 2027
- 1 взрослый, без багажа (API возвращает доступные тарифы; багаж нужно проверять в условиях тарифа)

## Важные ограничения
- Используется Amadeus Self-Service Flight Offers API. Он не охватывает абсолютно все авиакомпании/агрегаторы и может не возвращать часть тарифов.
- 15 000 RUB — желаемый бюджет за всю поездку туда-обратно. В этой первой версии сравнение ведётся по отдельным сегментам; итоговую цену поездки нужно подтвердить по выбранным билетам.
- Цены/наличие меняются. Результаты API не являются гарантией наличия тарифа при покупке.
- Amadeus API требует отдельной регистрации и API credentials.

## Настройка Render
Создайте Background Worker из этого репозитория:
- Build Command: `pip install -r requirements.txt`
- Start Command: `python bot.py`

В Environment добавьте:
- `BOT_TOKEN` — токен из BotFather (никому не сообщайте)
- `AMADEUS_CLIENT_ID` — ключ Amadeus
- `AMADEUS_CLIENT_SECRET` — секрет Amadeus
- `CHAT_ID` — получите командой `/chatid` у своего бота
- `TARGET_RUB` = `15000`
- `CHECK_EVERY_HOURS` = `6`

После первого запуска откройте Telegram, отправьте боту `/start`, затем `/chatid`. Значение Chat ID добавьте в Render Environment и перезапустите worker.

## Команды
- `/start` — приветствие
- `/chatid` — показать Chat ID для настройки уведомлений
- `/check` — вручную проверить цены

## Получение Amadeus API credentials
Зарегистрируйтесь в Amadeus for Developers и создайте приложение для Flight Offers Search. Вставьте Client ID и Client Secret в секретные переменные Render, не в GitHub и не в чат.
