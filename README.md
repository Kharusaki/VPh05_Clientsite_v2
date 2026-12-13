# Aurelia — учебный сервис заявок

Мини-сервис для приёма клиентских заявок: клиент выбирает услугу из списка,
заполняет анкету и отправляет заявку. Данные сохраняются в PostgreSQL.
Интерфейс выполнен в светлой «элитной» стилистике: тёплый белый фон,
золотые акценты, округлый шрифт Manrope и мягкая фоновая анимация.

## 1. Описание проекта

Проект работает в Docker Compose и состоит из четырёх контейнеров:

| Контейнер | Назначение |
| --- | --- |
| `nginx` | Единственная публичная точка входа. Отдаёт статику через `frontend` и проксирует `/api/*` в `backend`. |
| `frontend` | Nginx с собранным через NPM статическим сайтом (`dist/`): главная страница и `/admin`. |
| `backend` | FastAPI + SQLAlchemy. CRUD-операции, валидация, Swagger и работа с PostgreSQL. |
| `db` | PostgreSQL 16. Наружу не публикуется, доступ только из `backend`. |

Схема запроса:

```text
Браузер → http://localhost:8080
             ├── /              → frontend (статика)
             ├── /api/*         → backend (FastAPI)
             └── /docs          → backend (временно, для наполнения услуг)

backend → db:5432 (только внутри Docker-сети)
```

Услуги **не создаются кодом и не заполняются демо-данными**. Их вручную
добавляет пользователь через Swagger. `GET /admin-settings/` отдаёт полный
список услуг, а главная страница подтягивает его в выпадающий список.

## 2. Структура проекта

```text
.
├── docker-compose.yml          # backend, db, frontend, nginx
├── .env.example                # пример переменных окружения
├── .gitignore
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt        # зафиксированные версии зависимостей
│   ├── main.py                 # FastAPI, CORS, OpenAPI, обработка ошибок
│   ├── core/
│   │   └── database.py         # engine, сессии, create_all
│   ├── models/                 # SQLAlchemy-модели + CRUD-классы
│   │   ├── admin_setting.py
│   │   ├── application.py
│   │   └── behavior_metric.py
│   ├── routes/                 # роутеры по моделям
│   │   ├── admin_settings.py
│   │   ├── applications.py
│   │   └── behavior_metrics.py
│   └── schemas/                # Pydantic-схемы запросов и ответов
├── frontend/
│   ├── Dockerfile              # multi-stage: Node build → Nginx
│   ├── package.json
│   ├── package-lock.json
│   ├── webpack.config.js       # MiniCssExtractPlugin, два HTML-шаблона
│   ├── nginx.conf              # раздача dist и fallback для /admin
│   └── src/
│       ├── index.html          # главная: шапка бизнеса + форма
│       ├── admin.html          # страница настроек без авторизации
│       ├── index.js            # загрузка услуг, ползунок, POST заявки
│       ├── admin.js            # список услуг из API
│       ├── api.js              # общий клиент /api и форматирование
│       └── styles.css          # белая тема, золото, анимация кругов
└── nginx/
    ├── nginx.conf              # reverse proxy и статика
    └── snippets/
        └── docs.conf           # временный доступ к Swagger
```

## 3. Требования

- Docker Engine / Docker Desktop и Docker Compose v2.
- Node.js 20+ и NPM — для локальной разработки фронтенда.
- Python 3.12+ — для локального запуска бэкенда (проверено на 3.14).
- PostgreSQL 16 — для локальной проверки без Docker.
- PowerShell 7+ на Windows.
- Для удалённого запуска — SSH-доступ к Ubuntu-серверу с Docker.

## 4. Локальный запуск и тестирование до упаковки в Docker (PowerShell)

### 4.1. Подготовка

```powershell
git clone <URL-репозитория> VPh05_Clientsite_v2
cd VPh05_Clientsite_v2
```

### 4.2. PostgreSQL локально

Создайте пользователя и базу (один раз). Если PostgreSQL установлен локально:

```powershell
psql -U postgres -c "CREATE USER app_user WITH PASSWORD 'app_password';"
psql -U postgres -c "CREATE DATABASE applications_db OWNER app_user;"
```

Альтернатива — временный контейнер только с базой:

```powershell
docker run -d --name aurelia-postgres-dev `
  -e POSTGRES_DB=applications_db `
  -e POSTGRES_USER=app_user `
  -e POSTGRES_PASSWORD=app_password `
  -p 5432:5432 postgres:16-alpine
```

### 4.3. Бэкенд

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# Для локального запуска без Nginx Swagger должен обращаться к корню API.
$env:DATABASE_URL = "postgresql+psycopg://app_user:app_password@localhost:5432/applications_db"
$env:PUBLIC_API_PREFIX = ""
$env:CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"

python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Проверка API в другом окне PowerShell:

```powershell
# Healthcheck
Invoke-RestMethod http://127.0.0.1:8000/health

# Swagger UI и OpenAPI
(Invoke-WebRequest http://127.0.0.1:8000/docs -UseBasicParsing).StatusCode
(Invoke-WebRequest http://127.0.0.1:8000/openapi.json -UseBasicParsing).StatusCode

# Список услуг (сначала будет пустым — это нормально)
Invoke-RestMethod http://127.0.0.1:8000/admin-settings/

# Список заявок
Invoke-RestMethod http://127.0.0.1:8000/applications/
```

Создание услуги через PowerShell. `budget_range` можно не передавать — подпись
сформируется автоматически. Для русского текста отправляйте UTF-8-байты:

```powershell
$service = @{
  service_name = "Стратегическая сессия"
  budget_min   = 150000
  budget_max   = 300000
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://127.0.0.1:8000/admin-settings/ `
  -Method Post `
  -ContentType "application/json; charset=utf-8" `
  -Body ([System.Text.Encoding]::UTF8.GetBytes($service))
```

Повторите запрос ещё для двух услуг с другими диапазонами. Затем проверьте,
что возвращается полный список:

```powershell
$services = Invoke-RestMethod http://127.0.0.1:8000/admin-settings/
$services | Format-Table id, service_name, budget_min, budget_max, budget_range
```

Создание тестовой заявки (`service_id` возьмите из предыдущего ответа):

```powershell
$application = @{
  last_name                = "Иванова"
  first_name               = "Анна"
  middle_name              = "Сергеевна"
  niche                    = "Премиальная розница"
  company_size             = "51–200 сотрудников"
  task_volume              = "Комплексный проект"
  client_role              = "Руководитель"
  business_size            = "Средний бизнес"
  need_volume              = "Несколько направлений"
  deadline                 = "1–3 месяца"
  task_type                = "Стратегия"
  product_interest         = "Стратегическая сессия"
  budget                   = "225 000 ₽"
  preferred_contact_method = "+7 900 000-00-00"
  preferred_contact_time   = "Днём (12–17)"
  comments                 = "Нужен план роста."
  service_id               = 1
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://127.0.0.1:8000/applications/ `
  -Method Post `
  -ContentType "application/json; charset=utf-8" `
  -Body ([System.Text.Encoding]::UTF8.GetBytes($application))
```

Проверка записи в локальной БД:

```powershell
psql "postgresql://app_user:app_password@localhost:5432/applications_db" `
  -c "SELECT id, last_name, first_name, service_id, budget, created_at FROM applications ORDER BY id DESC;"
```

В pgAdmin создайте подключение: host `localhost`, port `5432`, database
`applications_db`, user `app_user`, затем откройте
`Schemas → public → Tables → applications → View/Edit Data → All Rows`.

### 4.4. Фронтенд

В новом окне PowerShell:

```powershell
cd frontend
npm install
npm run dev
```

Откройте `http://localhost:3000`. Dev-сервер Webpack проксирует `/api` на
`http://localhost:8000`, поэтому форма работает без отдельного Nginx.

Проверка production-сборки:

```powershell
npm run build
Get-ChildItem dist -Recurse
```

Результат появится в `frontend/dist/`. CSS выносится в отдельный файл
`assets/*.css` через `mini-css-extract-plugin`; JS и HTML подключают его
автоматически.

## 5. Запуск через Docker Compose

В корне проекта:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps
```

Проверка контейнеров и логов:

```powershell
docker compose ps
docker compose logs -f backend
# Ctrl+C — выйти из просмотра, контейнер продолжит работать
```

Адреса:

- сайт: `http://localhost:8080`
- админ-панель (без авторизации): `http://localhost:8080/admin`
- Swagger (временно): `http://localhost:8080/docs`
- OpenAPI: `http://localhost:8080/openapi.json`
- публичный healthcheck Nginx: `http://localhost:8080/health`

Проверка API через публичный Nginx:

```powershell
Invoke-RestMethod http://localhost:8080/api/admin-settings/
Invoke-RestMethod http://localhost:8080/api/applications/
```

Бэкенд и база **не публикуют порты** на хост: у `backend` и `db` в
`docker-compose.yml` указан только `expose`/внутренняя сеть. Наружу смотрит
только `nginx` на порту `8080` (переменная `HTTP_PORT`).

### Наполнение услуг через Swagger

1. Откройте `http://localhost:8080/docs`.
2. Найдите `POST /admin-settings/` → `Try it out`.
3. Отправьте тело, например:

```json
{
  "service_name": "Стратегическая сессия",
  "budget_min": 150000,
  "budget_max": 300000
}
```

4. Повторите для ещё двух услуг с другими диапазонами. Поле `budget_range`
   необязательно: при отсутствии оно будет сформировано как
   `150 000 – 300 000 ₽`.
5. Проверьте `GET /admin-settings/` → `Execute`: должен вернуться полный список.
6. Откройте главную страницу — услуги появятся в выпадающем списке.

Swagger настроен так, что запросы из `Try it out` идут на `/api/...` и
попадают в бэкенд через Nginx. Код услуг и демо-данные в проекте отсутствуют.

## 6. Тестирование через веб-интерфейс

1. Откройте `http://localhost:8080`.
2. Убедитесь, что загрузились стили: белый/тёплый фон, золотая кнопка,
   плавающие круги, форма с ползунком.
3. Выберите услугу. Диапазон ползунка и подпись бюджета подстроятся под
   `budget_min` / `budget_max` выбранной услуги.
4. Заполните контакты, бизнес-поля, способ связи и остальные обязательные поля.
5. Нажмите «Отправить заявку».
6. Должно появиться сообщение: **«Заявка отправлена! Мы свяжемся с вами в
   ближайшее время.»**
7. Проверьте запись в БД:

```powershell
docker compose exec db psql -U app_user -d applications_db `
  -c "SELECT id, last_name, first_name, service_id, budget, preferred_contact_method, created_at FROM applications ORDER BY id DESC;"
```

8. Проверьте поведенческие метрики (они отправляются автоматически после
   успешной заявки):

```powershell
docker compose exec db psql -U app_user -d applications_db `
  -c "SELECT id, application_id, time_on_page, button_clicks, return_count, created_at FROM behavior_metrics ORDER BY id DESC;"
```

9. Проверьте, что в логах бэкенда нет ошибок:

```powershell
docker compose logs --tail=100 backend
```

Ожидаемые строки: `Application created: id=...` и `Behavior metric created: ...`.

## 7. Отладка

Основные команды:

```powershell
docker compose ps
docker compose logs -f backend
docker compose logs -f nginx
docker compose logs -f frontend
docker compose exec nginx nginx -t
docker compose exec nginx wget -qO- http://frontend/
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').read())"
```

Типовые проблемы:

- **404 на CSS/JS.** Проверьте, что файлы есть в `frontend/dist/assets/`, а
  `frontend/nginx.conf` раздаёт `/assets/` из `/usr/share/nginx/html`.
  Пересоберите: `docker compose up -d --build frontend nginx`.
- **405 Method Not Allowed.** Убедитесь, что POST идёт на
  `/api/applications/` и что в Nginx нет `return`/неверного `proxy_pass`.
- **307 Temporary Redirect.** Фронтенд использует эндпоинты с завершающим
  слешем. Бэкенд дополнительно принимает и вариант без слеша, но при ручных
  запросах лучше всегда указывать `/api/applications/`,
  `/api/admin-settings/`, `/api/behavior-metrics/`.
- **Internal Server Error при создании заявки.** Смотрите
  `docker compose logs -f backend`: там будет полный traceback SQLAlchemy
  (например, несуществующий `service_id` или несовпадение типов).
- **Список услуг пуст.** Это ожидаемо до ручного заполнения через Swagger.
  Создайте услуги и обновите страницу.
- **Swagger открывается, но Try it out падает.** Проверьте, что запрос идёт на
  `/api/...` (в OpenAPI задан `servers: /api`) и что контейнер `backend`
  healthy: `docker compose ps`.
- **Порт 8080 занят.** Измените `HTTP_PORT` в `.env`, например на `8090`, и
  выполните `docker compose up -d`.

## 8. Известные ограничения

- Бэкенд приватный: порт `8000` не опубликован, доступ только через Nginx.
  База данных также не публикует `5432`; для проверки используйте
  `docker compose exec db psql` или временно пробросьте порт осознанно.
- `/docs`, `/openapi.json` и `/redoc` открыты **временно** для первичного
  наполнения услуг. После настройки закройте их:

  ```powershell
  Rename-Item .\nginx\snippets\docs.conf docs.conf.disabled
  docker compose exec nginx nginx -s reload
  ```

  После этого Nginx перестанет проксировать Swagger в бэкенд.
- Авторизации пока нет: `/admin` — внутренняя страница настроек, не
  предназначенная для публикации. Добавление auth запланировано позже.
- Нет Alembic-миграций: таблицы создаются через
  `Base.metadata.create_all` при старте. Для учебного контура этого достаточно.
- Нет HTTPS/домена и rate limiting. Для production нужен внешний reverse proxy
  с TLS и ограничениями доступа.
- Поведенческие метрики приблизительные: время на странице, клики, точки
  курсора (сэмплирование) и количество возвратов. Метрики отправляются один
  раз после успешной заявки; при сетевой ошибке заявка всё равно остаётся
  сохранённой.
- Услуги в БД и скриншоты добавляет пользователь. Проект не создаёт
  демо-услуги, fixtures и не прикладывает изображения.
