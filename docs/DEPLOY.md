# Запуск бота

## 1. Настройка

```bash
cp .env.example .env
```

Обязательно заполните в `.env`:

- `BOT_TOKEN` — токен от @BotFather;
- `NOMINATIM_USER_AGENT` — название бота и ваш контакт (этого требуют правила Nominatim).

По желанию: `ALLOWED_USER_IDS` (список ID через запятую), `RATE_LIMIT_PER_MINUTE`, `GROUP_RATE_LIMIT_PER_MINUTE`, `LOG_LEVEL`.

## 2. Docker (рекомендуется)

```bash
docker compose up -d --build   # собрать и запустить
docker compose logs -f         # смотреть логи
docker compose down            # остановить
```

Контейнер перезапускается автоматически (`restart: unless-stopped`), в том числе после перезагрузки сервера, если включён сервис Docker.

Обновление после `git pull`:

```bash
docker compose up -d --build
```

## 3. systemd (без Docker)

Нужен Python 3.10 или новее.

```bash
sudo useradd --system --home /opt/geo-bot --shell /usr/sbin/nologin geobot
sudo git clone https://github.com/dilshikk/geo-bot /opt/geo-bot
cd /opt/geo-bot
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo cp .env.example .env && sudo nano .env
sudo chown -R geobot:geobot /opt/geo-bot && sudo chmod 600 .env
sudo cp deploy/geo-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now geo-bot
journalctl -u geo-bot -f
```

## Важно

- Бот работает через long polling: открывать порты и настраивать домен не нужно.
- Запускайте только **один** экземпляр с одним токеном, иначе Telegram вернёт ошибку конфликта.
- Файл `.env` не попадает ни в git, ни в Docker-образ.

## Работа в группах

Бота можно добавить в группу. Там он не отвечает на обычную переписку, а реагирует только на:

- ссылку на Яндекс Карты, Google Maps, 2ГИС, Apple Maps, Waze или OpenStreetMap и на сообщение из координат — присылает точку ответом, а если не получилось, молчит;
- упоминание `@имя_бота адрес` или ответ на сообщение бота — ищет и текстовый адрес, ошибки показывает.

По умолчанию в Telegram включён «режим приватности»: бот видит в группе только команды, упоминания и ответы на свои сообщения. Чтобы бот замечал ссылки и координаты без упоминания:

1. В @BotFather: `/setprivacy` → выберите бота → **Disable**.
2. Удалите бота из группы и добавьте снова (иначе настройка не применится к этой группе).

Другой вариант — сделать бота администратором группы.

В одной группе бот присылает не больше `GROUP_RATE_LIMIT_PER_MINUTE` точек в минуту (по умолчанию 10). При превышении он молчит, а не пишет в чат.

## Автопроверки (CI)

Шаблон лежит в `deploy/github-ci.yml`. Он запускает `ruff`, `mypy`, `pytest` (Python 3.10, 3.11 и 3.12) и проверяет сборку Docker-образа при каждом pull request и пуше в `main`.

Чтобы включить (один раз):

```bash
mkdir -p .github/workflows
git mv deploy/github-ci.yml .github/workflows/ci.yml
git commit -m "Включить CI" && git push
```

Или через сайт GitHub: **Add file → Create new file**, имя `.github/workflows/ci.yml`, вставить содержимое шаблона.

Результат проверок виден во вкладке **Actions** и прямо в pull request.
