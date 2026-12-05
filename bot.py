import os
import time
import logging
import requests
from datetime import date, timedelta

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("gruzi27")

BOT_TOKEN = os.environ["BOT_TOKEN"]
AMADEUS_CLIENT_ID = os.environ["AMADEUS_CLIENT_ID"]
AMADEUS_CLIENT_SECRET = os.environ["AMADEUS_CLIENT_SECRET"]
CHAT_ID = os.environ.get("CHAT_ID", "").strip()
TARGET_RUB = float(os.environ.get("TARGET_RUB", "15000"))
CHECK_EVERY_HOURS = int(os.environ.get("CHECK_EVERY_HOURS", "6"))
AMADEUS_BASE = os.environ.get("AMADEUS_BASE", "https://api.amadeus.com")

TG = f"https://api.telegram.org/bot{BOT_TOKEN}"
session = requests.Session()
last_update_id = 0
last_best = None

def tg_send(text):
    if not CHAT_ID:
        log.warning("CHAT_ID is empty; cannot send scheduled fare alerts.")
        return
    r = session.post(f"{TG}/sendMessage", json={"chat_id": CHAT_ID, "text": text}, timeout=30)
    r.raise_for_status()

def amadeus_token():
    r = session.post(
        f"{AMADEUS_BASE}/v1/security/oauth2/token",
        data={
            "grant_type": "client_credentials",
            "client_id": AMADEUS_CLIENT_ID,
            "client_secret": AMADEUS_CLIENT_SECRET,
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]

def search_fares(token, origin, destination, depart_date):
    r = session.get(
        f"{AMADEUS_BASE}/v2/shopping/flight-offers",
        headers={"Authorization": f"Bearer {token}"},
        params={
            "originLocationCode": origin,
            "destinationLocationCode": destination,
            "departureDate": depart_date.isoformat(),
            "adults": 1,
            "currencyCode": "RUB",
            "max": 20,
            "nonStop": "false",
        },
        timeout=45,
    )
    if r.status_code == 400:
        log.warning("No offers / unsupported search: %s %s-%s %s: %s",
                    depart_date, origin, destination, r.status_code, r.text[:300])
        return []
    r.raise_for_status()
    out = []
    for offer in r.json().get("data", []):
        try:
            price = float(offer["price"]["grandTotal"])
            itineraries = offer.get("itineraries", [])
            segments = itineraries[0]["segments"] if itineraries else []
            stops = max(0, len(segments) - 1)
            airline = ", ".join(dict.fromkeys(s.get("carrierCode", "") for s in segments))
            out.append({"price": price, "stops": stops, "airline": airline,
                        "date": depart_date.isoformat(), "route": f"{origin}–{destination}"})
        except (KeyError, TypeError, ValueError):
            continue
    return out

def collect():
    token = amadeus_token()
    today = date(2027, 3, 19)
    outbound_dates = [today + timedelta(days=i) for i in range(3)]
    offers = []
    # MOW is Amadeus city code for Moscow; TBS = Tbilisi; BUS = Batumi.
    for d in outbound_dates:
        for dest in ("TBS", "BUS"):
            offers.extend(search_fares(token, "MOW", dest, d))
    offers.extend(search_fares(token, "BUS", "MOW", date(2027, 3, 25)))
    return sorted(offers, key=lambda x: x["price"])

def format_offer(x):
    return (f'{x["route"]}, {x["date"]}: {x["price"]:,.0f} RUB '
            f'({x["stops"]} перес., {x["airline"] or "авиакомпания не указана"})')

def scheduled_check():
    global last_best
    try:
        offers = collect()
        if not offers:
            tg_send("✈️ Проверка завершена, но Amadeus не вернул доступных предложений. "
                    "Это не означает, что рейсов нет: источник может не покрывать все тарифы.")
            return
        cheapest = offers[0]
        msg = "✈️ Самые дешёвые найденные варианты (Amadeus):\n" + "\n".join(
            format_offer(x) for x in offers[:5]
        )
        if cheapest["price"] <= TARGET_RUB:
            msg = "🎯 Найден билет в пределах целевого бюджета на отдельный сегмент!\n" + msg
        if last_best is None or cheapest["price"] < last_best:
            tg_send(msg)
            last_best = cheapest["price"]
    except Exception:
        log.exception("Fare check failed")
        tg_send("⚠️ Не удалось проверить цены. Посмотри журнал Background Worker в Render.")

def handle_updates():
    global last_update_id
    try:
        r = session.get(f"{TG}/getUpdates", params={"offset": last_update_id + 1, "timeout": 20}, timeout=30)
        r.raise_for_status()
        for update in r.json().get("result", []):
            last_update_id = update["update_id"]
            message = update.get("message", {})
            chat_id = str(message.get("chat", {}).get("id", ""))
            text = message.get("text", "").strip()
            if text == "/start":
                tg_send_to(chat_id,
                    "Привет! Я Gruzi27bot ✈️\n"
                    "Отслеживаю варианты Москва → Тбилиси/Батуми 19–21 марта 2027 "
                    "и Батуми → Москва 25 марта.\n"
                    "Чтобы получать автоматические уведомления, добавь этот Chat ID "
                    "в переменную CHAT_ID в Render. Команда /chatid покажет его.")
            elif text == "/chatid":
                tg_send_to(chat_id, f"Твой CHAT_ID: {chat_id}\nСкопируй его в Render → Environment → CHAT_ID.")
            elif text == "/check":
                tg_send_to(chat_id, "Запускаю проверку цен. Результат придёт отдельным сообщением.")
                scheduled_check()
    except Exception:
        log.exception("Telegram polling failed")

def tg_send_to(chat_id, text):
    r = session.post(f"{TG}/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=30)
    r.raise_for_status()

def main():
    log.info("Gruzi27bot started")
    # Poll Telegram continuously; check fares at configured interval.
    next_check = 0
    while True:
        handle_updates()
        if time.time() >= next_check:
            if CHAT_ID:
                scheduled_check()
            else:
                log.info("Set CHAT_ID after sending /chatid to the bot.")
            next_check = time.time() + CHECK_EVERY_HOURS * 3600
        time.sleep(1)

if __name__ == "__main__":
    main()
