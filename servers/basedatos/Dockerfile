FROM golang:1.23 AS b
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /basedatos .
FROM alpine:3.20
COPY --from=b /basedatos /basedatos
CMD ["/basedatos"]
