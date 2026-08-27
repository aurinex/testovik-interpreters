# interpreters/nodejs/Dockerfile
FROM node:18-alpine

WORKDIR /app

# Создаём пользователя без прав
RUN addgroup -g 1001 -S runner && \
    adduser -u 1001 -S runner -G runner

COPY runner.js /app/runner.js

USER runner

EXPOSE 9002

CMD ["node", "/app/runner.js"]