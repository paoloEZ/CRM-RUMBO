# Documentación del CRM de Marketing y Telemarketing

Documentos de diseño del CRM de la unidad de Marketing y Telemarketing. Se numeran en el orden en que se producen y en que conviene leerlos.

| # | Documento | Estado | Qué responde |
|---|---|---|---|
| 00 | [Visión y alcance](00-vision/README.md) | Aprobado por las administradoras | Por qué existe el proyecto, qué incluye, cronograma y riesgos |
| 01 | [Especificación funcional](01-especificacion-funcional/especificacion-funcional.md) | Borrador v0.8 | Qué hace el sistema: roles, historias de usuario, reglas de negocio |
| 02 | [Modelo de datos lógico](02-modelo-de-datos/modelo-de-datos-logico.md) | Borrador v0.7 | Qué datos guarda: entidades, campos, relaciones, índices |
| 02 | [Esquema PostgreSQL v1](02-modelo-de-datos/esquema_v1.sql) | Borrador v1.6 | El modelo lógico como SQL ejecutable (base de la primera migración) |
| 02 | [Anexo: diccionario de datos](02-modelo-de-datos/anexo-diccionario-de-datos.md) | Generado | Las 43 tablas y sus columnas, generado desde la base |
| 03 | [Diseño de la IA](03-diseno-ia/diseno-ia.md) | Borrador v0.4 | Ficha conversacional, flujo, prompts, búsqueda en el repositorio, validaciones, evaluación |
| 04 | [Experiencia, pantallas e identidad](04-experiencia/experiencia-y-pantallas.md) | Borrador v0.3 | Principios, mapa de pantallas, bandeja; enlaces al sistema de diseño Rumbo y a los wireframes |
| 05 | [Backlog de la demo y guion](05-backlog-demo/backlog-y-guion.md) | Propuesta v0.6 | Dos frentes de desarrollo, congelamiento propuesto el 23 y demostración el 26 de diciembre de 2026 ([CSV](05-backlog-demo/backlog-demo.csv) · [Relevo de ingeniería](05-backlog-demo/handover.md)) |
| 06 | [Datos de origen: análisis de los Excel y reglas de importación](06-datos-de-origen/analisis-y-reglas-de-importacion.md) | Borrador v0.2 | Hallazgos de los 5 Excel reales, mapeo de cada archivo, plantilla maestra y código de referencia para teléfonos |
| Guía | [Conectar WhatsApp con el número de prueba de Meta](guias/conectar-whatsapp.md) | v1 | Paso a paso de T-07: app en Meta, `.env`, primer mensaje, túnel y webhook |
| Guía | [Evidencia automatizada de T-12](guias/aceptacion-t12-docker.md) | Ejecutada | Suite aislada de Docker, pruebas de esquema y compilación web |
| Guía | [Validación real de T-12](guias/validacion-t12-meta.md) | Aprobada | Prueba privada de persistencia con un remitente autorizado |
| Guía | [Envío de WhatsApp](guias/envio-whatsapp.md) | T-13 | API de respuesta, estados de entrega y comprobación real |

## Convenciones

- **Identificadores estables.** Historias de usuario `HU-xx`, reglas de negocio `RN-xx`, requisitos no funcionales `RNF-xx`. Los IDs no se reutilizan: si algo se elimina, su ID queda retirado.
- **Prioridad.** `Demo` = entra en la demo de diciembre; `MVP` = entra antes del piloto en vivo; `Futuro` = fase posterior.
- **Versionado.** Cada documento lleva versión y fecha. Los cambios importantes se anotan al final de cada documento.
- **Idioma.** Documentos en español. En el código, tablas y columnas en español sin tildes (`conversacion`, `linea`), para que coincidan con este diseño.
- **Zona horaria.** Bolivia, `America/La_Paz` (UTC−4, sin horario de verano). En la base de datos todas las fechas se guardan como `timestamptz`.
