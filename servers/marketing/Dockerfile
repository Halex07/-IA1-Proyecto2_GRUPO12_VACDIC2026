FROM node:20-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ENV MODELS_DIR=/models PORT=8003
CMD ["npx", "tsx", "src/index.ts"]
