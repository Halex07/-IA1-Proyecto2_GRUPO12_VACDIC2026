FROM golang:1.23 AS b
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /soporte .
FROM alpine:3.20
WORKDIR /app
COPY --from=b /soporte .
COPY documentos documentos
CMD ["./soporte"]
