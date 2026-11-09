# Tourism Crowdsourcing — Backend

Серверная часть краудсорсинговой туристической платформы по объектам Республики Беларусь.
Стек: **FastAPI + MongoDB + JWT**. Полный контракт API: `docs/СПЕЦИФИКАЦИЯ_КОНТРАКТА_API_v1.1.docx`.
Интерактивная документация (Swagger) после запуска: http://localhost:8000/docs

## Запуск

1. Python 3.12, окружение и зависимости:
   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. MongoDB: нужен запущенный сервер.
   - **Локально** (рекомендуется): установить MongoDB Community Server как службу, адрес `mongodb://localhost:27017`.
   - **MongoDB Atlas** (облако): строка `mongodb+srv://...`. Если при запуске ошибка DNS
     (`LifetimeTimeout` / `SERVFAIL`), провайдер блокирует SRV-запросы — используйте локальную MongoDB.
3. Настройки:
   ```bash
   cp .env.example .env             # Windows: copy .env.example .env
   ```
   В `.env` указать `MONGO_URL` и заменить `JWT_SECRET_KEY` на случайную строку
   (`python -c "import secrets; print(secrets.token_hex(32))"`).
4. Запуск сервера:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   Проверка: http://localhost:8000/api/v1/health → `{"status":"ok","database":"ok"}`.
5. Первичное наполнение (по желанию):
   ```bash
   python -m scripts.seed_admin --email admin@example.com --username admin   # администратор
   python -m scripts.seed_demo_pois                                          # 10 демо-объектов
   ```
   Если пользователь с таким email уже есть, `seed_admin` выдаёт ему роль `admin`.

## Тесты

Используется отдельная база `tourism_test`, рабочие данные не затрагиваются. Нужна запущенная MongoDB.

```bash
pip install -r requirements-dev.txt
pytest -v
```
Другой адрес тестовой MongoDB: переменная окружения `TEST_MONGO_URL`.

## Эндпоинты (префикс `/api/v1`)

| Метод | Путь | Доступ | Назначение |
|---|---|---|---|
| POST | `/auth/register` | гость | Регистрация (роль всегда `user`) |
| POST | `/auth/login` | гость | Вход, возвращает JWT (форма, поле `username` = email) |
| GET | `/pois?bbox=...` | гость | Одобренные объекты в области карты (`category`, `limit` — необязательно) |
| POST | `/pois` | user, admin | Создать объект (user → `pending`, admin → `approved`) |
| GET | `/pois/{id}` | гость* | Детали объекта (*`pending`/`rejected` видны автору и админу, токен нужен) |
| POST | `/pois/{id}/media` | автор, admin | Загрузить фото (JPEG/PNG, до 5 МБ, до 10 на объект) |
| GET | `/admin/pois/pending` | admin | Очередь модерации (`skip`, `limit`) |
| PATCH | `/admin/pois/{id}/status` | admin | Одобрить / отклонить (для `rejected` комментарий обязателен) |
| GET | `/health` | все | Проверка сервера и БД |

## Памятка для фронтенда

- **Координаты везде `[lon, lat]`.** Яндекс Карты используют `[lat, lon]`, переворачивать нужно на фронте:
  ```js
  const [[minLat, minLon], [maxLat, maxLon]] = map.getBounds();
  const bbox = [minLon, minLat, maxLon, maxLat].join(',');
  fetch(`${API}/pois?bbox=${bbox}`);

  const [lat, lon] = e.get('coords');                      // клик по карте
  const location = { type: 'Point', coordinates: [lon, lat] };
  ```
- **Логин — не JSON, а форма:**
  ```js
  const res = await fetch(`${API}/auth/login`, {
    method: 'POST',
    body: new URLSearchParams({ username: email, password }),   // username = email
  });
  const { access_token, role } = await res.json();
  ```
- **Токен:** заголовок `Authorization: Bearer <access_token>`. Срок жизни 24 часа. При ответе `401` — удалить токен и отправить на страницу входа.
- **Загрузка фото:** `FormData` с полем `file`, заголовок `Content-Type` вручную не ставить.
  ```js
  const fd = new FormData(); fd.append('file', fileInput.files[0]);
  fetch(`${API}/pois/${id}/media`, { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: fd });
  ```
- **URL фото относительный:** показывать как `http://localhost:8000` + `url`.
- **Ошибки:** `{"detail": "строка"}`; при `422` `detail` — **массив** объектов (`detail[0].msg`, `detail[0].loc`).
- **CORS** разрешён для `http://localhost:3000` и `http://localhost:5173` (список меняется в `.env`, `CORS_ORIGINS`).
- Фронтенд игнорирует лишние поля в ответах: бэкенд может добавлять поля, но не удаляет существующие без согласования.

## Структура проекта

```
app/
  main.py          # приложение, CORS, статика, подключение роутеров
  deps.py          # get_current_user, require_admin
  core/            # config, security (JWT, bcrypt), geo, utils
  db/mongo.py      # подключение и индексы (в т.ч. 2dsphere)
  models/          # схемы Pydantic: user, poi
  routers/         # health, auth, pois, admin, media
scripts/           # seed_admin, seed_demo_pois
tests/             # pytest
static/uploads/    # загруженные фото (не в git)
docs/              # спецификация API
```

## Ограничения MVP

Не реализованы (см. раздел 6 спецификации): отзывы и рейтинги, маршруты, текстовый поиск, управление пользователями,
редактирование и удаление объектов, refresh-токены. Фото хранятся на диске сервера (`static/uploads`), а не в базе.
