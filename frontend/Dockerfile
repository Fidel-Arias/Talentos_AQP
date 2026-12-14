# Imagen de desarrollo: servidor de Vite con recarga en caliente.
# En producción el frontend se compila (npm run build) y lo sirve Caddy (VG-24).
FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .

EXPOSE 5173
CMD ["npm", "run", "dev"]
