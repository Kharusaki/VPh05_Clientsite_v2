# Деплой инфраструктуры (Docker Compose)

Документ описывает подготовку Linux-сервера и запуск инфраструктурных сервисов проекта.

## Что поднимается

`docker-compose.yml` поднимает 5 сервисов:

| Сервис | Образ | Назначение | Порт на хосте |
|---|---|---|---|
| `nginx` | `nginx:1.27-alpine` | Reverse-proxy / healthcheck | `80` (`NGINX_HTTP_PORT`) |
| `postgres` | `postgres:16-alpine` | База данных PostgreSQL | только внутри Docker-сети |
| `pgadmin` | `dpage/pgadmin4:8` | Веб-панель управления PostgreSQL | `5050` (`PGADMIN_PORT`) |
| `registry` | `registry:2` | Локальный Docker Registry | `5000` (`REGISTRY_PORT`) |
| `watchtower` | `containrrr/watchtower` | Автообновление запущенных контейнеров | нет |

---

## 1. Настройка SSH-авторизации по ключу для `root` (ключ newfile1512)

Выполнять на сервере (из консоли провайдера / текущей SSH-сессии по паролю).

### 1.1. Добавить публичный ключ

```bash
mkdir -p /root/.ssh
chmod 700 /root/.ssh

cat >> /root/.ssh/authorized_keys <<'EOF'
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIIUP96XmsScCQC/U8Hnr45i6kqzyq6gK1h1A7CGIL5dK Kharusaki@yandex.ru
EOF

chmod 600 /root/.ssh/authorized_keys
```

> Альтернатива с локальной машины (Windows PowerShell), если парольный вход ещё включён:
> ```powershell
> type $env:USERPROFILE\.ssh\newfile1512.pub | ssh root@<SERVER_IP> "mkdir -p /root/.ssh && chmod 700 /root/.ssh && cat >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys"
> ```

### 1.2. Проверить вход по ключу (в новом окне, не закрывая текущую сессию)

```powershell
ssh -i $env:USERPROFILE\.ssh\newfile1512 root@<SERVER_IP>
```

### 1.3. Отключить вход по паролю

После успешной проверки:

```bash
# В /etc/ssh/sshd_config (или в файле в /etc/ssh/sshd_config.d/) убедиться, что:
# PasswordAuthentication no
# PubkeyAuthentication yes
# PermitRootLogin prohibit-password   (или yes — если нужен именно root по ключу)

sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#\?PubkeyAuthentication.*/PubkeyAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin prohibit-password/' /etc/ssh/sshd_config

# Проверка конфига и перезапуск SSH
sshd -t && systemctl restart ssh
```

> Важно: не закрывайте текущую сессию до тех пор, пока не убедитесь, что вход по ключу работает в отдельном окне.

---

## 2. Установка Docker и плагина Docker Compose (Ubuntu/Debian)

```bash
apt-get update
apt-get install -y ca-certificates curl gnupg

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

systemctl enable --now docker

# Проверка
docker --version
docker compose version
```

Для Debian замените `https://download.docker.com/linux/ubuntu` на `https://download.docker.com/linux/debian`.

---

## 3. Перенос файлов проекта на сервер

С локальной машины (PowerShell), из папки проекта:

```powershell
# Пример: копируем нужные файлы в /opt/infra на сервере
ssh -i $env:USERPROFILE\.ssh\newfile1512 root@<SERVER_IP> "mkdir -p /opt/infra"

scp -i $env:USERPROFILE\.ssh\newfile1512 `
  docker-compose.yml .env.example `
  root@<SERVER_IP>:/opt/infra/

scp -i $env:USERPROFILE\.ssh\newfile1512 -r deploy scripts `
  root@<SERVER_IP>:/opt/infra/
```

Или одной командой через rsync/scp всего каталога (исключая секреты и лишнее):

```powershell
scp -i $env:USERPROFILE\.ssh\newfile1512 -r `
  docker-compose.yml .env.example deploy scripts `
  root@<SERVER_IP>:/opt/infra/
```

---

## 4. Настройка `.env`

На сервере:

```bash
cd /opt/infra
cp .env.example .env
nano .env   # задать свои пароли/логины
```

Минимально нужно задать (значения — свои, не из примера):

- `POSTGRES_DB` — имя БД
- `POSTGRES_USER` — пользователь БД
- `POSTGRES_PASSWORD` — пароль БД
- `PGADMIN_DEFAULT_EMAIL` — email входа в pgAdmin
- `PGADMIN_DEFAULT_PASSWORD` — пароль входа в pgAdmin

Файл `.env` содержит секреты — **не коммитить и не класть в публичный архив**.

---

## 5. Создание пользователя в локальном Docker Registry

Скрипт использует контейнер `httpd:2-alpine` (htpasswd на хост не нужен). Выполнить **до** первого запуска registry (или перезапустить registry после):

```bash
cd /opt/infra
chmod +x scripts/create-user.sh
./scripts/create-user.sh registry_user 'StrongPasswordHere'
```

Скрипт создаст файл `deploy/registry/auth/htpasswd`.

---

## 6. Запуск

```bash
cd /opt/infra
docker compose up -d
docker compose ps
```

Ожидаемый результат: сервисы `nginx`, `postgres`, `pgadmin`, `registry`, `watchtower` в статусе `running` (postgres — `healthy`).

Проверка логов при необходимости:

```bash
docker compose logs -f --tail=100
```

---

## 7. Проверка в браузере

Подставьте IP вашего сервера вместо `<SERVER_IP>`:

| Что проверить | URL |
|---|---|
| Nginx (health) | `http://<SERVER_IP>/health` |
| Nginx (стартовая страница) | `http://<SERVER_IP>/` |
| pgAdmin | `http://<SERVER_IP>:5050` |
| Docker Registry (каталог, требует Basic Auth) | `http://<SERVER_IP>:5000/v2/` |

### Проверка pgAdmin
1. Открыть `http://<SERVER_IP>:5050`.
2. Войти с `PGADMIN_DEFAULT_EMAIL` / `PGADMIN_DEFAULT_PASSWORD` из `.env`.
3. (Опционально) Добавить сервер БД: host `postgres`, port `5432`, database/user/password — из `.env`.

### Проверка Docker Registry

```bash
# без логина — должно вернуть 401 Unauthorized
curl -i http://<SERVER_IP>:5000/v2/

# с логином — должно вернуть 200 и {}
curl -i -u registry_user:'StrongPasswordHere' http://<SERVER_IP>:5000/v2/
```

Логин в registry с Docker-клиента:

```bash
docker login <SERVER_IP>:5000
# ввести registry_user и пароль, заданный в create-user.sh
```

> Примечание: для пуша образов по HTTP (без TLS) на клиенте нужно добавить
> `"insecure-registries": ["<SERVER_IP>:5000"]` в `/etc/docker/daemon.json`
> и перезапустить Docker. Для учебной проверки через браузер/curl это не требуется.

---

## 8. Остановка

```bash
cd /opt/infra
docker compose down          # остановить контейнеры (данные в volumes сохранятся)
# docker compose down -v     # + удалить volumes (удалит данные БД/pgAdmin/registry)
```

---

## 9. Офлайн-загрузка образов (если сервер не видит Docker Hub)

Если на сервере нет выхода в интернет, образы можно принести с локальной машины, где Docker/VPN работает.

На локальной машине (пример, путь без кириллицы):

```powershell
mkdir C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images

docker save nginx:1.27-alpine | gzip -1 -c > C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images\nginx.tar.gz
docker save postgres:16-alpine | gzip -1 -c > C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images\postgres.tar.gz
docker save dpage/pgadmin4:8 | gzip -1 -c > C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images\pgadmin.tar.gz
docker save registry:2 | gzip -1 -c > C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images\registry.tar.gz
docker save containrrr/watchtower:latest | gzip -1 -c > C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images\watchtower.tar.gz
docker save httpd:2-alpine | gzip -1 -c > C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images\httpd.tar.gz

scp -i $env:USERPROFILE\.ssh\newfile1512 `
  C:\Users\Loyos\AppData\Local\Temp\opencode\infra-images\*.tar.gz `
  root@212.193.186.222:/opt/infra-images/
```

> В PowerShell конвейер `docker save | gzip` может испортить бинарные данные.
> Надёжнее использовать Git Bash:
> `bash -lc "docker save nginx:1.27-alpine | gzip -1 -c > /c/Users/Loyos/AppData/Local/Temp/opencode/infra-images/nginx.tar.gz"`.

На сервере загрузить образы:

```bash
mkdir -p /opt/infra-images
for f in /opt/infra-images/*.tar.gz; do docker load -i "$f"; done
docker images --format '{{.Repository}}:{{.Tag}}'
```

После этого `docker compose up -d` не будет пытаться скачивать образы из Docker Hub.
