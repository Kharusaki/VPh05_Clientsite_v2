# Aurelia — учебный сервис заявок (Docker)

Мини-сервис приёма заявок: клиент выбирает услугу, указывает сроки и бюджет
(ползунком или напрямую в поле суммы над ним), отправляет заявку.
Администратор входит в закрытую панель по JWT, управляет каталогом услуг,
смотрит заявки по «температуре» лида и статистику поведения
(время на странице, клики, возвраты, heatmap курсора).

Сайт открывается **только по HTTPS через Nginx (порт 443)**. Backend и
PostgreSQL не публикуются на хосте.

Дизайн: Tenor Sans для заголовков, Manrope для интерфейса, нейтральное фото
светлого офиса как фон с мягкими подложками, глубокие тёплые градиенты и
золотые акценты.

## 1. Состав проекта

| Контейнер | Образ | Назначение |
| --- | --- | --- |
| `nginx` | собственный образ на `nginx:1.27-alpine` + OpenSSL | Единственная публичная точка: HTTPS/443, `/api/*` → backend, статика → frontend. |
| `frontend` | multi-stage `node:22-alpine` → `nginx:1.27-alpine` | Главная, `/admin`, `/admin/stats`, собранные Webpack-ом. |
| `backend` | `python:3.12-slim` | FastAPI: JWT, CRUD услуг, заявки, метрики, статистика, PostgreSQL. |
| `db` | `postgres:16-alpine` | PostgreSQL 16, только внутренняя сеть. |

Схема запросов:

```text
Браузер → https://localhost (Nginx :443)
            ├── /                 → frontend:80 (index.html)
            ├── /admin            → frontend:80 (admin.html)
            ├── /admin/stats      → frontend:80 (stats.html)
            ├── /api/*            → backend:8000  (префикс /api снимается)
            ├── /docs, /redoc, /openapi.json → 404 (снаружи закрыты)
            └── /health           → Nginx отвечает "ok"

backend → db:5432 (только внутри Docker-сети)
```

Наружу опубликован **только `${HTTPS_PORT:-443}:443`**. У `backend`,
`frontend` и `db` нет `ports`, только `expose` внутри сети `internal`.
Сервисы `pgAdmin` и registry в продакшн-конфигурации отсутствуют.

Самоподписанный сертификат создаётся автоматически при первом запуске
скриптом `nginx/entrypoint-cert.sh` в именованном volume `nginx_certs`.
Chromium покажет предупреждение о самоподписанном сертификате — примите его
для локальной проверки; `curl` используйте с `-k`.

## 2. Требования

- Docker Desktop / Docker Engine + Compose v2 (`docker compose`).
- PowerShell 7+ на Windows.
- Свободный порт `443` на хосте (или другой — через `HTTPS_PORT`).
- Интернет при первой сборке (образы, pip, npm).
- Для генерации секрета: `openssl rand -hex 32` (или PowerShell-аналог ниже).

## 3. Быстрый старт

Все команды — **из корня проекта**, где лежит `docker-compose.yml`.

```powershell
cd C:\Users\Loyos\Desktop\Вайбкод\VPh05_Clientsite_v2

# 1. Создать .env из шаблона (если ещё нет).
Copy-Item .env.example .env

# 2. Сгенерировать SECRET_KEY и записать его в .env.
$secret = -join (1..32 | ForEach-Object { '{0:x2}' -f (Get-Random -Minimum 0 -Maximum 256) })
(Get-Content .env) -replace '^SECRET_KEY=.*', "SECRET_KEY=$secret" | Set-Content .env

# 3. Проверить конфигурацию и запустить.
docker compose config
docker compose up -d --build

# 4. Дождаться healthy.
docker compose ps
```

Ожидаемый результат: `db`, `backend`, `frontend`, `nginx` — `running (healthy)`.

Адреса:

| Что | Адрес |
| --- | --- |
| Клиентский сайт | `https://localhost` |
| Админ-панель | `https://localhost/admin` |
| Статистика пользователей | `https://localhost/admin/stats` |
| Health Nginx | `https://localhost/health` |
| Swagger / OpenAPI | снаружи закрыты (`404`) |

Если 443 занят, задайте `HTTPS_PORT=8443` в `.env` и перезапустите
`docker compose up -d`. Проверка: `https://localhost:8443`.

## 4. Переменные окружения

Файл `.env` в Git не коммитится (см. `.gitignore`). Основные переменные:

| Переменная | Назначение | По умолчанию |
| --- | --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | учётные данные PostgreSQL | `applications_db` / `app_user` / `app_password` |
| `DATABASE_URL` | строка подключения бэкенда; формируется в `docker-compose.yml` как `...@db:5432/...` | внутри Compose |
| `SECRET_KEY` | ключ подписи JWT | **обязательно заменить** |
| `TOKEN_TTL_HOURS` | срок жизни JWT, часов | `12` |
| `HTTPS_PORT` | публичный порт Nginx | `443` |
| `PIP_INDEX_URL` | зеркало PyPI при сборке backend | `https://pypi.org/simple` |

Генерация ключа:

```powershell
# Вариант 1 (если установлен OpenSSL):
openssl rand -hex 32

# Вариант 2 (чистый PowerShell):
-join (1..32 | ForEach-Object { '{0:x2}' -f (Get-Random -Minimum 0 -Maximum 256) })
```

## 5. Админ-панель

### 5.1. Первый администратор

1. Откройте `https://localhost/admin`.
2. На странице входа будет кнопка **«Зарегистрироваться»** — она видна,
   пока в таблице `admins` нет ни одной записи.
3. Укажите логин (латинские буквы/цифры/`.`/`-`/`_`, от 3 символов) и пароль
   (не короче 8 символов). После регистрации кнопка исчезает.
4. JWT сохраняется в `localStorage` под ключом `aurelia_admin_token`. Все
   защищённые запросы отправляются с заголовком
   `Authorization: Bearer <token>`. Токен живёт `TOKEN_TTL_HOURS` часов.
5. Кнопка «Выйти» удаляет токен и возвращает форму входа.

Проверка состояния доступна через публичный
`GET /api/auth/check`:

```json
{ "has_admin": false, "registration_open": true, "app_name": "Aurelia Advisory" }
```

API авторизации:

| Метод | Адрес | Описание |
| --- | --- | --- |
| `GET` | `/api/auth/check` | есть ли администратор (для кнопки регистрации) |
| `POST` | `/api/auth/register` | регистрация **только первого** админа |
| `POST` | `/api/auth/login` | вход, возвращает JWT |
| `GET` | `/api/auth/me` | текущий администратор по Bearer-токену |

Пример входа через Swagger (внутри контура) или `curl -k`:

```powershell
$body = @{ username = "admin"; password = "strong-pass-123" } | ConvertTo-Json
$auth = Invoke-RestMethod -SkipCertificateCheck `
  -Uri https://localhost/api/auth/login -Method Post `
  -ContentType "application/json" -Body $body
$auth.access_token
Invoke-RestMethod -SkipCertificateCheck `
  -Uri https://localhost/api/auth/me `
  -Headers @{ Authorization = "Bearer $($auth.access_token)" }
```

> В Windows PowerShell 5.1 параметр `-SkipCertificateCheck` отсутствует.
> Используйте PowerShell 7+ или `curl.exe -k`.

### 5.2. CRUD услуг

В админ-панели есть таблица «Каталог и бюджетные диапазоны»:

- «Добавить услугу» → модальное окно с названием и бюджетом `от/до`;
- «Изменить» → редактирование записи;
- «Удалить» → удаление с подтверждением.

Операции идут через `/api/service-types/` (POST/PUT/DELETE) с Bearer-токеном.
Публичный `GET /api/service-types/` доступен без токена — им пользуется форма
на главной. Старые адреса `/api/admin-settings/` работают, но скрыты из
OpenAPI.

Проверка в PowerShell:

```powershell
$token = $auth.access_token
$headers = @{ Authorization = "Bearer $token" }

# Список услуг (публичный)
Invoke-RestMethod -SkipCertificateCheck https://localhost/api/service-types/

# Создание
$service = @{
  service_name = "Тестовая услуга"
  budget_min = 100000
  budget_max = 250000
} | ConvertTo-Json
Invoke-RestMethod -SkipCertificateCheck https://localhost/api/service-types/ `
  -Method Post -Headers $headers -ContentType "application/json" -Body $service

# Обновление
$update = @{
  service_name = "Тестовая услуга (обновлена)"
  budget_min = 120000
  budget_max = 280000
} | ConvertTo-Json
Invoke-RestMethod -SkipCertificateCheck https://localhost/api/service-types/1 `
  -Method Put -Headers $headers -ContentType "application/json" -Body $update

# Удаление
Invoke-RestMethod -SkipCertificateCheck https://localhost/api/service-types/1 `
  -Method Delete -Headers $headers
```

Если по услуге уже есть заявки, удаление вернёт `409` — это защита истории.

Финальные 5 услуг создаёт **пользователь через интерфейс**. В коде нет
fixtures и демо-данных; тестовые записи, созданные при проверке, удаляются.

### 5.3. Тестовые лиды

В админ-панели есть кнопки:

- **«Прогрузить тестовые данные»** — создаёт 10 тестовых заявок (4 горячих, 3 тёплых, 3 холодных) с разными критериями;
- **Удалить тестовые данные** — удаляет только тестовые заявки (обычные не затрагиваются).

Тестовые записи помечаются префиксом `[ТЕСТОВЫЕ ДАННЫЕ]` в комментарии.
Перед созданием старые тестовые записи очищаются, чтобы не плодить дубликаты.

Ручной запуск скрипта из контейнера backend:

```powershell
docker compose exec backend python scripts/seed_test_leads.py seed
docker compose exec backend python scripts/seed_test_leads.py clear
```

Скрипт находится в папке `scripts/seed_test_leads.py` (и дублируется в `backend/scripts/` для запуска внутри контейнера).

### 5.4. Заявки и «температура» лида

Админ-панель показывает заявки, отсортированные по убыванию балла. У каждой
заявки есть цветной бейдж и кнопка «Просмотр» с полной карточкой: все поля,
обоснование балла и метрики сессии.

Прозрачная формула (максимум 100 баллов):

| Блок | правил | Баллы |
| --- | --- | --- |
| Срочность `urgency` | `high` / `normal` / `low` | 45 / 25 / 10 |
| Бюджет | ≥500 000 / ≥250 000 / ≥100 000 / ≥50 000 / >0 | 25 / 18 / 10 / 6 / 2 |
| Активность | время ≥120 с / ≥45 с / >0; клики ≥8 / ≥3 / >0; возвраты ≥2 / ≥1 | до 20 |
| Полнота данных | телефон/e-mail + комментарий ≥10 символов | до 10 |

Пороги: **горячий** ≥70, **тёплый** ≥38, остальные — холодные.

### 5.5. Где хранится администратор и как его удалить

Логин и пароль администратора лежат **в базе данных**, в таблице `admins`.
Поэтому одна и та же учётная запись видна во всех браузерах на устройстве.
`localStorage` каждого браузера хранит только JWT под ключом
`aurelia_admin_token`, а не саму запись.

Просмотр администраторов:

```powershell
docker compose exec -T db psql -U app_user -d applications_db `
  -c "SELECT id, username, created_at FROM admins ORDER BY id;"
```

Удаление администратора (например, чтобы заново открыть регистрацию):

```powershell
docker compose exec -T db psql -U app_user -d applications_db `
  -c "DELETE FROM admins; ALTER SEQUENCE admins_id_seq RESTART WITH 1;"
```

После этого проверьте:

```powershell
curl.exe -k https://localhost/api/auth/check
# {"has_admin":false,"registration_open":true,"app_name":"Aurelia Advisory"}
```

Старые JWT станут недействительными: сервер проверяет администратора по `id`
из токена. Если браузер ещё держит токен, нажмите **«Выйти»** в панели или
очистите его вручную:

```js
localStorage.removeItem('aurelia_admin_token')
```

Отдельного API для удаления администратора нет — это сделано намеренно,
регистрация разрешена только для первого администратора. Физически данные
лежат в Docker-volume `elite-applications_postgres_data`; редактировать файлы
volume вручную не нужно, используйте `psql` через `docker compose exec`.

## 6. Метрики и статистика

### 6.1. Что собирается

Клиентский скрипт `frontend/src/tracker.js`:

- ведёт счётчик активного времени на странице (без учёта скрытой вкладки);
- считает клики по кнопкам, ссылкам и полям формы, запоминает их названия;
- сэмплирует координаты курсора (не чаще раза в 300 мс) для heatmap;
- считает возвраты на страницу;
- отправляет данные раз в минуту, при уходе со страницы (`pagehide` /
  `visibilitychange`, через `navigator.sendBeacon`) и сразу после успешной
  заявки;
- использует `session_id` в `sessionStorage`, поэтому повторные отправки
  обновляют одну запись;
- после отправки заявки связывает метрики с ней через `application_id` (1:1);
  метрики без заявки тоже сохраняются и участвуют в статистике.

Сбор асинхронный и пассивный: он не блокирует ввод форму.

### 6.2. Где смотреть

Откройте `https://localhost/admin/stats`:

- среднее время на странице за день / неделю / месяц;
- график среднего времени за последние 14 дней;
- heatmap курсора на canvas без тяжёлых библиотек;
- разбивка заявок по температуре (горячие / тёплые / холодные);
- таблица заявок с временем, кликами, возвратами и баллом.

API статистики (только с JWT): `GET /api/stats/overview`,
`GET /api/stats/heatmap?days=30`. Метрики: `POST /api/behavior-metrics/`
(публично), `GET/DELETE /api/behavior-metrics/...` (с JWT).

Проверка записи метрик в БД:

```powershell
docker compose exec db psql -U app_user -d applications_db `
  -c "SELECT id, session_id, application_id, time_on_page, button_clicks, return_count, jsonb_array_length(cursor_positions) AS points FROM behavior_metrics ORDER BY id DESC LIMIT 10;"
```

## 7. Безопасность

- Наружу опубликован **только порт 443** (`HTTPS_PORT`). У контейнеров
  `backend` (`8000`) и `db` (`5432`) нет `ports` в Compose: с хоста они напрямую
  недоступны. Авторитетная проверка — список опубликованных портов:

  ```powershell
  docker compose ps --format json   # у backend/db поле Ports пустое
  docker port elite-applications-db-1 5432   # ошибка: порт не опубликован
  Invoke-WebRequest -SkipCertificateCheck https://localhost/health
  ```

  `Test-NetConnection localhost -Port 8000` должен вернуть `False`.
  Порт `5432` может быть занят **другим** PostgreSQL, установленным на хосте
  вне Compose; в этом случае `TcpTestSucceeded: True` относится к нему, а не к
  контейнеру. Убедитесь, что `docker compose ps` не показывает `5432` у `db`.

- Swagger закрыт: `/docs`, `/redoc`, `/openapi.json` возвращают `404`.
- `pgAdmin` и registry в `docker-compose.yml` отсутствуют. Для локальной
  отладки их можно временно добавить в отдельном override-файле
  (`docker-compose.debug.yml`) и **не коммитить** его.
- Все API-запросы идут через префикс `/api`, Nginx снимает его и проксирует
  на `backend:8000`. Статика отдаётся `frontend:80`, CSS/JS доступны без 404.
- Защищённые эндпоинты требуют `Authorization: Bearer`; при истечении токена
  фронтенд очищает его и показывает форму входа.

### Временное включение Swagger для отладки

```powershell
# Раскомментируйте строку include /etc/nginx/snippets/docs.conf; в nginx/nginx.conf
# и временно переименуйте docs.conf.disabled → docs.conf:
Copy-Item .\nginx\snippets\docs.conf.disabled .\nginx\snippets\docs.conf
docker compose up -d --force-recreate nginx
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload

# Проверка
curl.exe -k https://localhost/docs
```

После проверки снова закомментируйте `include` и перезагрузите Nginx.

## 8. Локальный запуск и тестирование (PowerShell)

Рабочий сценарий: один терминал для Docker, второй для сборки фронтенда.

```powershell
# Терминал 1 — Docker (из корня проекта)
docker compose up --build -d backend
docker compose up --build -d frontend nginx
docker compose up -d --build
docker compose ps
docker compose logs -f backend
docker compose logs -f nginx

# Терминал 2 — сборка фронтенда (только при изменении src/)
cd frontend
npm ci
npm run build
cd ..
```

Полный Smoke-тест:

```powershell
# 1. HTTPS и API
curl.exe -k https://localhost/health
curl.exe -k https://localhost/api/service-types/
curl.exe -k -o NUL -w "%{http_code}" https://localhost/docs   # 404

# 2. Авторизация
$login = @{ username = "admin"; password = "strong-pass-123" } | ConvertTo-Json
$auth = Invoke-RestMethod -SkipCertificateCheck https://localhost/api/auth/login `
  -Method Post -ContentType "application/json" -Body $login
$token = $auth.access_token
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod -SkipCertificateCheck https://localhost/api/auth/me -Headers $headers

# 3. CRUD услуги
$newService = @{ service_name = "Проверка"; budget_min = 100000; budget_max = 200000 } | ConvertTo-Json
$created = Invoke-RestMethod -SkipCertificateCheck https://localhost/api/service-types/ `
  -Method Post -Headers $headers -ContentType "application/json" -Body $newService
Invoke-RestMethod -SkipCertificateCheck "https://localhost/api/service-types/$($created.id)" `
  -Method Put -Headers $headers -ContentType "application/json" `
  -Body (@{ service_name = "Проверка 2"; budget_min = 110000; budget_max = 220000 } | ConvertTo-Json)
Invoke-RestMethod -SkipCertificateCheck "https://localhost/api/service-types/$($created.id)" `
  -Method Delete -Headers $headers

# 4. Метрики (сессия без заявки)
$metric = @{
  session_id = "smoke-$([guid]::NewGuid().ToString('N'))"
  time_on_page = 65
  button_clicks = 3
  click_targets = @("submit-button", "service-id")
  cursor_positions = @(@{ x = 420; y = 310; t = 1000 }, @{ x = 460; y = 330; t = 1400 })
  return_count = 1
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -SkipCertificateCheck https://localhost/api/behavior-metrics/ `
  -Method Post -ContentType "application/json" -Body $metric
Invoke-RestMethod -SkipCertificateCheck https://localhost/api/stats/overview -Headers $headers

# 5. Проверка закрытых портов
Test-NetConnection localhost -Port 8000
Test-NetConnection localhost -Port 5432
```

SQL для проверки таблицы администраторов:

```sql
SELECT id, username, created_at FROM admins ORDER BY id;
```

DDL таблицы `admins` (создаётся автоматически при старте backend):

```sql
CREATE TABLE admins (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

## 9. Данные и миграции

- Таблицы создаются через `Base.metadata.create_all`.
- Новые колонки второй части добавляются идемпотентными
  `LIGHT_MIGRATIONS` в `backend/core/database.py` при каждом старте backend
  (`ADD COLUMN IF NOT EXISTS`, `DROP NOT NULL`, уникальный индекс по
  `session_id`) — существующие услуги и заявки не удаляются.
- Alembic не используется. Полная пересборка с очисткой данных:
  `docker compose down -v && docker compose up -d --build`.
- Старые адреса `/api/admin-settings/` и `/api/applications/` оставлены для
  совместимости, но не показаны в OpenAPI.

## 10. Отладка

```powershell
docker compose ps
docker compose logs -f backend
docker compose logs -f nginx
docker compose logs -f frontend
docker compose exec nginx nginx -t
docker compose config
```

Типовые ошибки этой части:

| Симптом | Что проверить |
| --- | --- |
| `api/auth/check` отвечает 404 | Префикс в `nginx/nginx.conf`: должен быть `location /api/ { proxy_pass http://backend_api/; }` — без лишнего `/api`. Запрос идущий на `/api/auth/check`, должен попадать в backend как `/auth/check`. Перезагрузите Nginx. |
| 401 на всех защищённых запросах | Токен в `localStorage`, заголовок `Authorization: Bearer ...`, не истёк ли `TOKEN_TTL_HOURS`, совпадает ли `SECRET_KEY` в `.env` и окружении backend. Выйдите и войдите заново. |
| Кнопка «Зарегистрироваться» не исчезает | `GET /api/auth/check` после регистрации должен вернуть `has_admin: true`; обновите страницу. Проверьте `SELECT count(*) FROM admins;`. |
| `Internal Server Error` при логине | Логи backend. Частая причина — отсутствие `pydantic[email]`/библиотек авторизации: пересоберите `docker compose up --build -d backend`. |
| `ModuleNotFoundError: jwt` / `passlib` / `bcrypt` | Пересоберите backend после изменения `requirements.txt`. |
| 404 на CSS/JS | Проверьте, что `npm run build` выполнен и Nginx отдаёт `/assets/`; посмотрите `frontend/nginx.conf`. |
| 500 при создании услуги | Логи backend + корректность `budget_min <= budget_max`. |
| Метрики не сохраняются | `POST /api/behavior-metrics/` принимает `session_id` (8–64 символа); проверьте консоль браузера и логи backend. |
| Heatmap пуст | Побыть на главной 2–3 минуты, подвигать курсором, отправить заявку; затем обновить `/admin/stats`. |
| `/docs` открывается | В `nginx/nginx.conf` закомментируйте `include .../docs.conf;` и сделайте `nginx -s reload`. |
| Порт 443 занят | Измените `HTTPS_PORT` в `.env`. |

Проверка префиксов Nginx:

```powershell
docker compose exec nginx nginx -T | Select-String -Pattern "location /api/|proxy_pass http://backend_api"
```

## 11. Чек-лист результата

- [x] Таблица `admins` создаётся, первый админ регистрируется, кнопка регистрации затем исчезает.
- [x] `GET /api/auth/me` возвращает текущего админа; JWT в `localStorage`.
- [x] Админ-панель: таблица услуг с созданием/изменением/удалением через JWT.
- [x] Метрики пишутся в `behavior_metrics`; есть `/admin/stats` со средним временем и heatmap.
- [x] Заявки ранжируются по баллу; кнопка «Просмотр» открывает карточку с метриками.
- [x] Наружу только Nginx/443; `8000` и `5432` закрыты; `/docs` закрыт; pgAdmin/registry убраны.
- [x] README обновлён; `.gitignore` исключает `node_modules/`, `dist/`, `__pycache__/`, `.env`, `*.log`, volume-данные.
- [ ] Финальные 5 услуг и скриншоты — за пользователем.

Изменения фиксируются отдельными коммитами по этапам; пуш в GitHub выполняется
только по явной просьбе пользователя.
