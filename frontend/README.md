# Frontend

Aplicación web en **React 19 + TypeScript** sobre **Vite 8**, para operadores y administradoras. Usa el sistema de diseño Rumbo (`docs/04-experiencia/rumbo-tokens.json`) como variables CSS, con tema claro y oscuro.

> La base (T-06) está lista: navegación por rol, barra superior, pantalla de inicio de sesión (P01) y marcadores para las demás pantallas del mapa. Cada tarea reemplaza su marcador.

```
frontend/
├── src/
│   ├── app/           # App.tsx (rutas y permisos), rutas.tsx (navegación), sesion.tsx, tema.ts
│   ├── api/           # cliente.ts: llamadas a /api con la cookie de sesión y errores en español
│   ├── componentes/   # BarraSuperior, BotonTema, Marca
│   ├── pantallas/     # Login (P01) y pantallas simples; luego Bandeja, Supervision...
│   ├── estilos/       # tokens.css (generado) y base.css
│   └── main.tsx
├── scripts/generar-tokens.mjs
├── index.html
└── vite.config.ts     # reenvía /api y /ws al backend
```

## Cómo funciona

- **Sesión**: al abrir, la app pregunta al backend quién es el usuario (`GET /auth/yo`). Sin sesión, cualquier ruta lleva a `/login?volver=...` y, al ingresar, vuelve ahí (solo a rutas internas). Si el backend responde 401 en cualquier llamada, la app vuelve a pedir inicio de sesión.
- **Inicio por rol** (documento 04, 2.1): operador → `/bandeja`; administradora → `/supervision`; admin técnico → `/admin`.
- **Permisos**: la barra muestra solo las secciones del rol, y una ruta de otro rol muestra "No tienes acceso". El permiso real lo aplica el backend; el frontend solo evita mostrar lo que no corresponde.
- **Navegación**: un enrutador mínimo propio (`app/rutas.tsx`) con el historial del navegador. Alcanza para las rutas de la demo; si hiciera falta más, se cambia por React Router sin tocar las pantallas.
- **Tema**: claro u oscuro con el botón de luna o sol; sin elección, sigue al sistema operativo.
- **Estilos**: solo variables de `tokens.css` (nada de colores sueltos). Si cambia `rumbo-tokens.json`:

  ```bash
  cd frontend && npm run tokens     # fuera de Docker, con Node 20 o más
  ```

## Comandos

```bash
docker compose exec frontend npm run tipos   # revisión de tipos de TypeScript
docker compose exec frontend npm run build   # tipos + compilación de producción
```

El contenedor corre `npm install` al arrancar, así que un cambio en `package.json` se aplica con `docker compose restart frontend`.
