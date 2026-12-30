# Validar la derivación a Plataforma en Docker

T-22 incorpora **Derivar a Plataforma** en la conversación activa de P02. Aplica HU-27, RN-21 y RN-51. Al guardar una derivación de inscripción, el lead del periodo vigente pasa a **Derivado** si estaba en una etapa activa. Las otras derivaciones conservan su etapa.

Usa el [arranque aislado de T-18](aceptacion-t18-docker.md#1-levantar-la-instancia-de-prueba) con puertos libres, un nombre de proyecto nuevo y `ENTORNO=pruebas`. En los comandos siguientes, `$rumboT18Compose` identifica ese proyecto de Docker.

## Pruebas automatizadas

Ejecuta estos comandos antes de cargar conversaciones ficticias.

```powershell
docker @rumboT18Compose exec -T backend pytest tests/test_derivaciones.py -ra -W error
docker @rumboT18Compose exec -T backend pytest -ra -W error
docker @rumboT18Compose exec -T backend ruff check app/main.py app/modulos/bandeja/acciones.py app/modulos/bandeja/derivaciones.py tests/test_derivaciones.py
docker @rumboT18Compose exec -T backend ruff format --check app/main.py app/modulos/bandeja/acciones.py app/modulos/bandeja/derivaciones.py tests/test_derivaciones.py
docker @rumboT18Compose exec -T backend alembic current
docker @rumboT18Compose exec -T frontend npm run tipos
docker @rumboT18Compose exec -T frontend npm run build
```

## Flujo en P02

1. Carga el [escenario ficticio de T-18](aceptacion-t18-docker.md#3-comprobar-la-interfaz) y abre **Prospecto ficticio T-18** con `funcionario1@rumbo.test`.
2. En **Derivar a Plataforma**, intenta preparar una inscripción. Con la ficha inicial debe pedir sede y carrera. Completa ambas en la ficha. Si declaras una edad menor de 18 años, guarda también el nombre y parentesco del tutor.
3. Prepara la inscripción. El aviso debe incluir nombre, teléfono, carrera, sede y periodo. Para un menor debe incluir los dos datos del tutor. Comprueba **Copiar aviso** pegando el texto en un editor local. La ficha muestra **Derivado**.
4. Vuelve al chat y abre el aviso pendiente. **Descartar aviso** permite corregir los datos y preparar uno nuevo. **Marcar como enviada** registra la hora y calcula el plazo usando `derivacion.plazo_horas_habiles` y el calendario de atención.
5. Intenta cerrar como **Derivada** antes de registrar el envío. Debe pedir que lo confirmes. Registra el envío de prueba y repite el cierre. El chat sale de la bandeja activa y la derivación conserva el estado **Enviada**.

Para la prueba, el editor local sustituye al WhatsApp interno. HU-28 cubre el tablero, la confirmación de Plataforma y el seguimiento de vencimientos.

## Resultado

En el proyecto aislado `rumbo-t22-417a4b9`, pasaron las 288 pruebas de backend, incluidas las siete pruebas de derivación. Ruff, la comprobación de tipos y la compilación del frontend también pasaron. Alembic informó `t23_precision_jornada (head)`.

En navegador se comprobó la validación de ficha, el aviso de inscripción con tutor, la copia, la recuperación de un aviso pendiente, el plazo y el cierre después de registrar un envío ficticio.
