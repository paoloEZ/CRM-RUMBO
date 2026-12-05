# Imagen de desarrollo: servidor de Vite con recarga en caliente.
# La imagen de producción (build estático) se arma en T-27.
FROM node:24-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

EXPOSE 5173
# npm install al arrancar: si cambia package.json, el volumen de node_modules se pone al día solo
CMD ["sh", "-c", "npm install --no-audit --no-fund && npm run dev"]
