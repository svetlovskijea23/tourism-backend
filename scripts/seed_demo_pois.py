"""Демо-данные для фронтенда: несколько одобренных объектов по Беларуси.

Запуск (нужен хотя бы один администратор, см. seed_admin):
    python -m scripts.seed_demo_pois
Повторный запуск пересоздаёт демо-объекты (они помечены полем is_demo).
Координаты приблизительные, [lon, lat].
"""
import asyncio

from app.core.utils import utcnow
from app.db import mongo

DEMO = [
    ("Брестская крепость", "Мемориальный комплекс «Брестская крепость-герой» на берегу Мухавца.", "heritage", [23.6558, 52.0833]),
    ("Мирский замок", "Замковый комплекс XVI века, объект Всемирного наследия ЮНЕСКО.", "heritage", [26.4733, 53.4511]),
    ("Несвижский замок", "Резиденция князей Радзивиллов с парком и прудами.", "heritage", [26.6917, 53.2214]),
    ("Софийский собор в Полоцке", "Один из древнейших православных храмов на территории Беларуси.", "religious", [28.7878, 55.4853]),
    ("Старый замок в Гродно", "Исторический замок на берегу Немана, сейчас музейный комплекс.", "museum", [23.8240, 53.6780]),
    ("Троицкое предместье", "Историческая часть Минска у Свислочи с яркими фасадами и кафе.", "architecture", [27.5565, 53.9087]),
    ("Национальная библиотека", "Знаменитое здание-ромбокубооктаэдр со смотровой площадкой.", "architecture", [27.6436, 53.9311]),
    ("Мемориал «Хатынь»", "Мемориальный комплекс памяти жертв Великой Отечественной войны.", "heritage", [27.9953, 54.3345]),
    ("Национальный парк «Нарочанский»", "Крупнейшее озеро Беларуси и сосновые леса вокруг.", "nature", [26.7500, 54.8500]),
    ("Беловежская пуща", "Реликтовый лес и обитание зубра, объект ЮНЕСКО.", "nature", [23.8600, 52.7000]),
]


async def main() -> None:
    await mongo.connect()
    await mongo.create_indexes()
    db = mongo.get_db()
    try:
        admin = await db.users.find_one({"role": "admin"})
        if admin is None:
            raise SystemExit("Сначала создайте администратора: python -m scripts.seed_admin --email ... --username ...")
        await db.pois.delete_many({"is_demo": True})
        now = utcnow()
        docs = [
            {
                "name": name, "description": desc, "category": cat,
                "status": "approved",
                "location": {"type": "Point", "coordinates": coords},
                "created_by": admin["_id"], "created_at": now, "updated_at": now,
                "moderator_comment": None, "media": [], "is_demo": True,
            }
            for name, desc, cat, coords in DEMO
        ]
        await db.pois.insert_many(docs)
        print(f"Добавлено демо-объектов: {len(docs)}")
    finally:
        await mongo.close()


if __name__ == "__main__":
    asyncio.run(main())
