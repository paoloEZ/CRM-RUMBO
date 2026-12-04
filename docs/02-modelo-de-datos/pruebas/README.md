# Pruebas del esquema

Pruebas de las reglas que garantiza la base de datos (sección 7 del [modelo de datos](../modelo-de-datos-logico.md#7-validación-realizada)). Cada archivo inserta datos ficticios e intenta, a propósito, operaciones que el esquema debe rechazar.

| Archivo | Pruebas | Rechazos esperados |
|---|---|---|
| `pruebas1.sql` | 1 a 19: conversaciones, asignaciones, leads, inscritos, repositorio, bitácora, vistas | 11 |
| `pruebas2.sql` | 10 a 12 repetidas tras los ajustes de la versión 1.1 (12b, 12c) | 3 |
| `pruebas3.sql` | 21 a 29: inscritos sin CI, gestiones, alias, importaciones, BSUID | 7 |
| `pruebas4.sql` | 30 a 39: equipos por sede, desborde, respuestas desde la app | 3 |
| `pruebas5_cola.sql` | 40: orden de la cola por sede (usa `cola.sql`, la consulta 5.2 del modelo) | 0 |
| `pruebas6_informe.sql` | 41 y 42: informe diario (`rpt_jornada`) contra una jornada simulada con resultados conocidos, y cumplimiento de seguimiento | 0 (cada diferencia lanza un error) |

Los archivos se corren en orden porque cada uno usa datos del anterior:

```bash
docker compose exec db bash /esquema/pruebas/correr.sh
```

El contenedor de la base ve esta carpeta en `/esquema` (solo lectura). El script crea la base `crm_pruebas`, carga el esquema y compara los rechazos de cada archivo con los esperados; termina con error si alguno no coincide. Nunca toca la base `crm`. En T-03 estas pruebas pasan a correr contra la migración.
