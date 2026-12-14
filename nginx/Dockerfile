FROM nginx:1.27-alpine

RUN apk add --no-cache openssl

COPY entrypoint-cert.sh /docker-entrypoint.d/15-generate-cert.sh
RUN chmod +x /docker-entrypoint.d/15-generate-cert.sh
