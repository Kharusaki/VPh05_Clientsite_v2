# Aurelia — учебный сервис заявок (Docker)

Мини-сервис для приёма клиентских заявок: клиент выбирает услугу, заполняет
анкету и отправляет заявку. Данные сохраняются в PostgreSQL. Интерфейс —
светлый «элитный»: тёплый белый фон, золотые акценты, округлый шрифт Manrope
и мягкая фоновая анимация.

Проект запускается **только через Docker Compose**. Локальный запуск Python и
NPM не используется: все четыре контейнера собираются и стартуют одной
командой, а взаимодействие между ними настроено внутри Docker-сети.

## 1. Состав проекта

| Контейнер | Образ | Назначение |
| --- | --- | --- |
| `nginx` | `nginx:1.27-alpine` | Единственная публичная точка входа. Проксирует `/api/*` в `backend`, всё остальное — в `frontend`. |
| `frontend` | multi-stage: `node:22-alpine` → `nginx:1.27-alpine` | Собранный Webpack-ом сайт: главная страница и `/admin`. |
| `backend` | `python:3.12-slim` | FastAPI + SQLAlchemy: CRUD, валидация, Swagger, работа с PostgreSQL. |
| `db` | `postgres:16-alpine` | PostgreSQL 16. Наружу не публикуется, доступ только из `backend`. |

Схема запроса:

```text
Браузер → http://localhost:8080 (контейнер nginx)
             ├── /              → frontend:80 (статика)
             ├── /admin         → frontend:80 (admin.html)
             ├── /api/*         → backend:8000 (префикс /api снимается)
             └── /docs          → backend:8000 (временно, для наполнения услуг)

backend → db:5432 (только внутри Docker-сети)
```

Наружу опубликован **только порт Nginx** (`${HTTP_PORT:-8080}`). У `backend`,
`frontend` и `db` нет `ports`, только внутренняя сеть `internal`.

## 2. Требования

- Docker Desktop (Windows/macOS) или Docker Engine + Compose v2 (Linux).
- Docker Compose v2 — команда `docker compose` (не `docker-compose`).
- PowerShell 7+ на Windows.
- Интернет при первой сборке: скачиваются базовые образы и зависимости.
- Свободный порт `8080` на хосте (или другой, см. `HTTP_PORT`).

Проверка окружения:

```powershell
docker --version
docker compose version
docker info
```

## 3. Быстрый старт

> Все команды выполняются **из корня проекта** — там, где лежит
> `docker-compose.yml`. Если вы находитесь в `backend` или `frontend`,
> вернитесь в корень: `cd ..`.

```powershell
cd C:\Users\Loyos\Desktop\Вайбкод\VPh05_Clientsite_v2

# 1. (Необязательно) создать .env для смены паролей/порта.
#    Без .env проект использует значения по умолчанию из docker-compose.yml.
Copy-Item .env.example .env

# 2. Проверить, что Compose корректно разобрал конфигурацию.
docker compose config

# 3. Собрать образы и запустить контейнеры.
docker compose up -d --build

# 4. Дождаться статуса healthy у всех контейнеров.
docker compose ps
```

Ожидаемый результат `docker compose ps`: у `db`, `backend`, `frontend` и
`nginx` состояние `running (healthy)`.

Адреса после запуска:

| Что | Адрес |
| --- | --- |
| Клиентский сайт | `http://localhost:8080` |
| Админ-панель (без авторизации) | `http://localhost:8080/admin` |
| Swagger (временно) | `http://localhost:8080/docs` |
| OpenAPI | `http://localhost:8080/openapi.json` |
| Healthcheck Nginx | `http://localhost:8080/health` |

Если порт `8080` занят, укажите другой в `.env`:

```dotenv
HTTP_PORT=8090
```

и перезапустите: `docker compose up -d`.

## 4. Как контейнеры взаимодействуют

- Все сервисы подключены к одной bridge-сети `internal`.
- Внутри сети контейнеры обращаются друг к другу **по имени сервиса**:
  `db:5432`, `backend:8000`, `frontend:80`. Эти имена не нужно менять —
  они совпадают с именами сервисов в `docker-compose.yml`.
- Порядок запуска задан через `depends_on` + `healthcheck`:
  1. `db` становится `healthy` (проверка `pg_isready`);
  2. стартует `backend`, который ждёт базу и создаёт таблицы с повторами
     (15 попыток по 2 секунды — переживает медленный старт PostgreSQL);
  3. `backend` и `frontend` становятся `healthy`;
  4. стартует `nginx`.
- `backend` получает строку подключения из переменной `DATABASE_URL`
  (`...@db:5432/...`) — никакого `localhost` между контейнерами нет.
- Браузер обращается только к Nginx. Фронтенд всегда запрашивает `/api/...`,
  Nginx снимает префикс `/api` и отправляет запрос в `backend`.
- В OpenAPI задан `servers: /api`, поэтому кнопка **Try it out** в Swagger
  работает через Nginx, а не напрямую в бэкенд.

Проверить связность вручную:

```powershell
# Nginx видит backend
docker compose exec nginx wget -qO- http://backend:8000/health

# Nginx видит frontend
docker compose exec nginx wget -qO- http://frontend/

# Backend видит базу (запрос проходит через SQLAlchemy)
docker compose exec backend python -c "from core.database import engine; from sqlalchemy import text; print(engine.connect().execute(text('SELECT 1')).scalar())"
```

Ожидаемые ответы: `{"status":"ok"}`, HTML главной страницы и `1`.

## 5. Создание типов услуг через Swagger

Типы услуг **не создаются кодом** и не заполняются демо-данными: их вручную
добавляет пользователь — иначе выпадающий список на сайте будет пустым.

| Метод | Адрес через Nginx | Назначение |
| --- | --- | --- |
| `GET` | `/api/service-types/` | Список типов услуг |
| `POST` | `/api/service-types/` | Создать тип услуги |
| `DELETE` | `/api/service-types/{id}` | Удалить тип услуги |
| `GET` | `/api/service-requests/` | Список заявок на услуги |
| `POST` | `/api/service-requests/` | Создать заявку на услугу |
| `DELETE` | `/api/service-requests/{id}` | Удалить заявку и её метрики |
| `GET` | `/api/behavior-metrics/` | Список поведенческих метрик |
| `POST` | `/api/behavior-metrics/` | Сохранить метрики заявки |
| `DELETE` | `/api/behavior-metrics/{id}` | Удалить запись метрик |

Старые адреса `/api/admin-settings/` и `/api/applications/` продолжают
работать для обратной совместимости, но скрыты из Swagger.

### Создание

1. Откройте `http://localhost:8080/docs`.
2. Найдите `POST /service-types/` → **Try it out**.
3. Отправьте тело:

```json
{
  "service_name": "Стратегическая сессия",
  "budget_min": 150000,
  "budget_max": 300000
}
```

4. Повторите для ещё двух типов услуг с другими диапазонами. Поле
   `budget_range` необязательно: при отсутствии оно сформируется как
   `150 000 – 300 000 ₽`.
5. Выполните `GET /service-types/` → **Execute**: должен вернуться полный
   список.
6. Обновите главную страницу — типы услуг появятся в выпадающем списке, а
   ползунок бюджета подстроится под выбранный.

### Удаление

- В Swagger: `DELETE /service-types/{id}` → укажите `id` → **Execute**.
- Или на странице `http://localhost:8080/admin`: кнопка «Удалить» на карточке.
- Если по типу услуги уже есть заявки, API вернёт `409` и не даст удалить
  запись, чтобы не потерять историю. Сначала удалите заявки
  (`DELETE /service-requests/{id}`).

## 6. Проверка работы сайта

1. Откройте `http://localhost:8080`.
2. Убедитесь, что загрузились стили: белый/тёплый фон, золотые кнопки,
   плавающие круги, форма с ползунком.
3. Выберите тип услуги — диапазон и подпись бюджета подстроятся.
4. Заполните минимальный набор полей:
   - имя и фамилия (`client_name`);
   - телефон или e-mail (`contact`);
   - бюджет (ползунок формирует `budget`);
   - комментарий (`comment`) — необязательно.
5. Нажмите «Отправить заявку». Должно появиться сообщение:
   **«Заявка отправлена! Мы свяжемся с вами в ближайшее время.»**
6. После успешной заявки фронтенд автоматически отправляет поведенческие
   метрики (`POST /behavior-metrics/`).
7. Откройте `http://localhost:8080/admin` — страница настроек без авторизации
   покажет каталог типов услуг и позволит удалить неиспользуемые записи.

## 7. Проверка данных в PostgreSQL

Порт базы наружу не проброшен — смотрите данные через `docker compose exec`:

```powershell
# Последние заявки
docker compose exec db psql -U app_user -d applications_db `
  -c "SELECT id, client_name, contact, service_id, budget, comment, created_at FROM applications ORDER BY id DESC;"

# Поведенческие метрики (1:1 к заявке)
docker compose exec db psql -U app_user -d applications_db `
  -c "SELECT id, application_id, time_on_page, button_clicks, return_count, created_at FROM behavior_metrics ORDER BY id DESC;"

# Типы услуг
docker compose exec db psql -U app_user -d applications_db `
  -c "SELECT id, service_name, budget_min, budget_max, budget_range FROM admin_settings ORDER BY id;"
```

Если в `.env` вы меняли `POSTGRES_USER` / `POSTGRES_DB`, подставьте свои
значения в командах.

Проверка API через публичный Nginx:

```powershell
Invoke-RestMethod http://localhost:8080/api/service-types/
Invoke-RestMethod http://localhost:8080/api/service-requests/
Invoke-RestMethod http://localhost:8080/api/behavior-metrics/

# Удаление (204 No Content — тело ответа пустое)
Invoke-RestMethod http://localhost:8080/api/service-requests/1 -Method Delete
Invoke-RestMethod http://localhost:8080/api/service-types/1 -Method Delete
```

## 8. Пересборка и обновление

```powershell
# Пересобрать всё и перезапустить
docker compose up -d --build

# Пересобрать только backend и frontend
docker compose build backend frontend
docker compose up -d

# Полная пересборка без кэша (если изменились зависимости)
docker compose build --no-cache
docker compose up -d

# Остановить и удалить контейнеры (данные в volume сохраняются)
docker compose down

# Удалить и данные PostgreSQL (volume)
docker compose down -v
```

После изменения Python-кода достаточно `docker compose up -d --build backend`.
После изменения фронтенда — `docker compose up -d --build frontend nginx`.

### Изменение схемы базы

Alembic-миграций нет: таблицы создаются через `Base.metadata.create_all` при
старте `backend`. Если вы изменили поля модели, `create_all` **не обновит**
уже существующую таблицу. Для чистой пересборки:

```powershell
docker compose down -v
docker compose up -d --build
```

Если нужно сохранить каталог типов услуг и пересоздать только заявки:

```powershell
docker compose exec db psql -U app_user -d applications_db `
  -c "DROP TABLE IF EXISTS behavior_metrics, applications CASCADE;"
docker compose restart backend
```

Заявки и метрики будут удалены, типы услуг останутся.

## 9. Сборка: типовые проблемы

### 9.1. `ReadTimeoutError` / `Max retries exceeded` при `pip install`

Это не ошибка кода, а обрыв сети до `files.pythonhosted.org`. В Dockerfile
уже включены повторы и увеличенный таймаут (`PIP_RETRIES=10`,
`PIP_DEFAULT_TIMEOUT=120`), а скачанные колёса кэшируются между сборками.

Что делать:

1. Просто повторите сборку — кэш pip подхватит уже скачанные пакеты:

   ```powershell
   docker compose build backend
   ```

2. Если PyPI стабильно недоступен, используйте доверенное зеркало:

   ```powershell
   $env:PIP_INDEX_URL = "https://mirror.yandex.ru/pypi/simple"
   docker compose build backend
   Remove-Item Env:PIP_INDEX_URL
   ```

   Либо передайте аргумент только для одной сборки:

   ```powershell
   docker compose build --build-arg PIP_INDEX_URL=https://mirror.yandex.ru/pypi/simple backend
   ```

3. Проверьте VPN/прокси и DNS Docker Desktop. Иногда помогает перезапуск
   Docker Desktop и `docker builder prune -f`.

### 9.2. Ошибка `npm` при сборке frontend

Повторите `docker compose build frontend`. Если сеть нестабильна, можно
указать зеркало npm на время сборки через `frontend/.npmrc` с
`registry=https://registry.npmjs.org/` (или адрес корпоративного зеркала) и
пересобрать.

### 9.3. `Copy-Item: не удается найти путь ...\.env.example`

Команда выполнена не из корня проекта. Перейдите в папку с
`docker-compose.yml` и повторите. `.env` вообще необязателен: без него
используются значения по умолчанию (`applications_db`, `app_user`,
`app_password`, порт `8080`).

### 9.4. Порт занят

`Bind for 0.0.0.0:8080 failed: port is already allocated` — измените
`HTTP_PORT` в `.env` и выполните `docker compose up -d`.

### 9.5. Сайт открывается, но `/api` отвечает 502/504

```powershell
docker compose ps
docker compose logs --tail=100 backend
docker compose logs --tail=100 nginx
```

Скорее всего `backend` ещё не стал `healthy` или упал на подключении к БД.
Дождитесь `healthy` либо перезапустите: `docker compose restart backend`.

### 9.6. Список типов услуг пуст

Это ожидаемо до ручного заполнения через Swagger (раздел 5). Создайте типы
услуг и обновите страницу.

### 9.7. Нужно сбросить окружение полностью

```powershell
docker compose down -v
docker compose up -d --build
```

## 10. Отладка

```powershell
# Состояние и healthcheck-и
docker compose ps

# Логи в реальном времени
docker compose logs -f backend
docker compose logs -f nginx
docker compose logs -f frontend
docker compose logs -f db

# Проверка синтаксиса Nginx внутри контейнера
docker compose exec nginx nginx -t

# Проверка, что Nginx отдаёт health
docker compose exec nginx wget -qO- http://127.0.0.1/health

# Healthcheck бэкенда изнутри
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').read().decode())"

# Проверка итоговой конфигурации Compose
docker compose config
```

Полезно знать:

- `backend` пишет в лог строки `Service request created: id=...` и
  `Behavior metric created: ...` — по ним видно, что заявка и метрики
  действительно сохранены.
- Swagger использует `servers: /api`, поэтому запросы из **Try it out** идут
  через Nginx. Если менять префикс, меняйте его в `nginx/nginx.conf`.
- Внутри контейнеров нет `localhost` для соседних сервисов — только имена
  `db`, `backend`, `frontend`.

## 11. Закрытие Swagger после наполнения каталога

Swagger открыт временно — отдельным файлом `nginx/snippets/docs.conf`.
Чтобы закрыть доступ:

```powershell
Rename-Item .\nginx\snippets\docs.conf docs.conf.disabled
docker compose exec nginx nginx -s reload
```

Проверка: `http://localhost:8080/docs` должен вернуть `404`, при этом сайт и
`/api/...` продолжают работать. Чтобы вернуть Swagger, переименуйте файл
обратно и снова перезагрузите Nginx.

## 12. Структура проекта

```text
.
├── docker-compose.yml          # db, backend, frontend, nginx
├── .env.example                # пример переменных окружения
├── .gitignore
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt        # зафиксированные версии зависимостей
│   ├── main.py                 # FastAPI, OpenAPI, обработка ошибок
│   ├── core/database.py        # engine, сессии, ожидание БД
│   ├── models/                 # SQLAlchemy-модели + CRUD-классы
│   ├── routes/                 # роутеры по моделям
│   └── schemas/                # Pydantic-схемы
├── frontend/
│   ├── Dockerfile              # Node build → Nginx со статикой
│   ├── nginx.conf              # раздача dist, /admin
│   ├── package.json
│   ├── package-lock.json
│   ├── webpack.config.js       # MiniCssExtractPlugin, два HTML
│   └── src/
│       ├── index.html          # главная: шапка бизнеса + форма
│       ├── admin.html          # страница настроек
│       ├── index.js            # типы услуг, ползунок, POST заявки
│       ├── admin.js            # каталог типов услуг, удаление
│       ├── api.js              # клиент /api
│       └── styles.css          # белая тема, золото, анимация кругов
└── nginx/
    ├── nginx.conf              # reverse proxy
    └── snippets/
        └── docs.conf           # временный доступ к Swagger
```

## 13. Известные ограничения

- Бэкенд и БД приватные: их порты не опубликованы, доступ только через
  Nginx (API) или `docker compose exec` (БД).
- `/docs`, `/openapi.json` и `/redoc` открыты **временно** для первичного
  наполнения каталога; после настройки их нужно закрыть (раздел 11).
- Авторизации нет: `/admin` — внутренняя страница настроек с возможностью
  удаления, не предназначенная для публикации.
- Нет Alembic-миграций: таблицы создаются через `Base.metadata.create_all` при
  старте контейнера `backend`.
- Нет HTTPS, домена и rate limiting — для production нужен внешний reverse
  proxy с TLS.
- Поведенческие метрики приблизительные (время на странице, клики, возвраты,
  сэмплирование курсора). Они отправляются один раз после успешной заявки;
  при сетевой ошибке заявка остаётся сохранённой.
- Типы услуг и скриншоты добавляет пользователь: проект не создаёт демо-услуги,
  fixtures и не прикладывает изображения.
- Старые адреса `/api/admin-settings/` и `/api/applications/` оставлены только
  для совместимости и не отображаются в Swagger; используйте
  `/api/service-types/` и `/api/service-requests/`.
