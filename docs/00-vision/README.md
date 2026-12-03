# 00 · Visión y alcance

El documento maestro vive como documento colaborativo (con diagramas y tabla de decisiones editable):

**https://claude.ai/artifact/LStKvfV5NLYnHdDpBspbfe**

Para tener una copia local, usa el menú de exportación del documento (Markdown, Word o PDF) y guárdala en esta carpeta como `vision-y-alcance.md`.

## Resumen de decisiones que condicionan el diseño

- CRM propio, sin dependencia técnica del sistema actual.
- Alcance: captación, desde el primer mensaje hasta la inscripción.
- WhatsApp (Cloud API oficial) es el único canal de la demo y del MVP; Facebook es la segunda prioridad.
- Reparto rotativo con tope de conversaciones simultáneas (parámetros iniciales aprobados).
- Edad y sexo se piden de forma natural dentro de la conversación (aprobado).
- PostgreSQL + pgvector; backend FastAPI; frontend React + TypeScript; n8n para automatizaciones asíncronas; Metabase para reportes.
- Gemini como IA, detrás de una capa intercambiable; en la capa gratuita solo datos de prueba.
- Derivaciones a Plataforma por WhatsApp interno en el MVP.
- No se migra la operación real antes del cierre de inscripciones (fines de febrero de 2027).
