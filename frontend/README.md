# Frontend

Aplicación web en **React + TypeScript + Vite** para operadores y administradoras. Usa el sistema de diseño Rumbo (`docs/04-experiencia/rumbo-tokens.json`) como variables CSS, con tema claro y oscuro.

> Se arma en T-06. Esta es la estructura prevista.

```
frontend/
├── src/
│   ├── app/            # rutas, proveedores, barra superior
│   ├── pantallas/      # una carpeta por pantalla (P01 Login … P13), según docs/04
│   ├── componentes/    # piezas compartidas: lista, chat, compositor, ficha
│   ├── api/            # cliente HTTP y WebSocket
│   ├── estilos/        # tokens.css generado desde rumbo-tokens.json
│   └── main.tsx
├── public/
├── package.json
└── Dockerfile
```
