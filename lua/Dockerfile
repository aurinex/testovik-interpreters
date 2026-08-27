# interpreters/lua/Dockerfile
FROM alpine:latest

RUN apk add --no-cache \
    lua \
    lua-socket \
    lua-cjson

WORKDIR /app

COPY runner.lua /app/runner.lua

EXPOSE 9003

CMD ["lua5.5", "/app/runner.lua"]