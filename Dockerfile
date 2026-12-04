# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv

# Зависимости ставим отдельным слоем, чтобы правки кода не пересобирали их.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

# Бот не нуждается в root: запускаем под отдельным пользователем без shell.
RUN useradd --system --no-create-home --shell /usr/sbin/nologin bot
USER bot

# Конфигурация (BOT_TOKEN и т.д.) приходит только из переменных окружения.
CMD ["python", "-m", "app.main"]
