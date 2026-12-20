FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci --registry=https://registry.npmmirror.com || npm install --registry=https://registry.npmmirror.com
COPY index.html vite.config.ts tsconfig.json playwright.config.ts ./
COPY src ./src
COPY tests ./tests
EXPOSE 5173
CMD ["npm", "run", "dev"]
