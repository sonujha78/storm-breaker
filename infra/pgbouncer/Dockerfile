FROM alpine:3.22
RUN apk add --no-cache pgbouncer
COPY pgbouncer.ini /etc/pgbouncer/pgbouncer.ini
COPY entrypoint.sh /entrypoint.sh
USER 1000
EXPOSE 6432
CMD ["sh", "/entrypoint.sh"]
