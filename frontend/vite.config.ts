import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// En Docker, API_DESTINO apunta al contenedor del backend;
// fuera de Docker, al backend corriendo en esta máquina.
const destino = process.env.API_DESTINO ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    // En Windows, los cambios en carpetas montadas no siempre llegan como eventos
    watch: { usePolling: true, interval: 300 },
    proxy: {
      "/api": { target: destino, changeOrigin: true, rewrite: (ruta) => ruta.replace(/^\/api/, "") },
      "/ws": { target: destino, ws: true },
    },
  },
});
