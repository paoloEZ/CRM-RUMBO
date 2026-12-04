# Flujos de n8n

n8n se encarga del trabajo asíncrono que no necesita responder en el momento: importaciones pesadas, avisos, tareas programadas (cierres automáticos, recordatorios de seguimiento) y envíos a Metabase.

Los flujos se exportan como JSON a `n8n/flujos/`, uno por archivo, con un nombre que diga qué hace (`cierre-72h.json`). Antes de exportar se quitan las credenciales: n8n las guarda aparte y no deben subirse.
