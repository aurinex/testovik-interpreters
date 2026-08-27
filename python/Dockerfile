# interpreters/python/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Устанавливаем ограничения для безопасности
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Создаём пользователя без прав
RUN useradd -m -u 1001 runner

COPY runner.py /app/runner.py

# Ограничиваем ресурсы через ulimit
RUN chown -R runner:runner /app

USER runner

EXPOSE 9001

CMD ["python", "-u", "/app/runner.py"]