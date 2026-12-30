"""Fuente única del backlog de la demo (T-xx): genera la tabla, el plan por día y el CSV.

Uso, desde la raíz del repositorio:

    python docs/05-backlog-demo/generar_backlog.py

- Las tareas se editan en la lista T (no en los .md ni en el .csv, que se regeneran).
- Al integrar una tarea a main, se agrega su ID a HECHAS y se vuelve a generar.
- Escribe backlog-demo.csv y backlog-y-guion.md (a partir de plantilla.md, que
  tiene el texto fijo y las marcas {{TABLA}} y {{DIAS}}).
- Comprueba que cada tarea planificada dependa solo de tareas de días anteriores
  o del mismo día.
"""

import collections
import csv
from pathlib import Path

AQUI = Path(__file__).resolve().parent

HECHAS = {
    "T-01", "T-02", "T-03", "T-04", "T-05", "T-06", "T-07", "T-08", "T-09",
    "T-10", "T-11", "T-12", "T-13", "T-15", "T-16", "T-17", "T-18", "T-19",
    "T-20", "T-21", "T-22", "T-23", "T-25", "T-26", "T-33", "T-34",
}  # fmt: skip

# (id, épica, título, alcance para la demo, HU/RN, horas, prioridad, depende de, día)
T = [
("T-01","Fundaciones","Repositorio Git y estructura","Monorepo backend/, frontend/, infra/, docs/; README y convenciones de commits","—",1,"Imprescindible","—","2026-12-03"),
("T-02","Fundaciones","docker-compose de desarrollo","PostgreSQL 16 con pgvector, backend, frontend, n8n y Metabase; archivo .env de ejemplo","RNF-11",3,"Imprescindible","T-01","2026-12-03"),
("T-03","Fundaciones","Migración inicial","Alembic con esquema_v1.sql y datos iniciales; comando para recrear la base","—",2,"Imprescindible","T-02","2026-12-04"),
("T-04","Fundaciones","Base del backend","FastAPI: configuración, sesión de base de datos, /salud, logs estructurados, pytest","RNF-12",3,"Imprescindible","T-03","2026-12-04"),
("T-05","Fundaciones","Inicio de sesión y roles","Login, sesión con expiración, Argon2, permisos por rol; usuarios de prueba por script","HU-34, RNF-05",2,"Imprescindible","T-04","2026-12-05"),
("T-08","Fundaciones","Catálogos provisionales","Las 8 sedes, carreras, oferta y periodo 1/2027 con datos provisionales; parejas por sede por script","HU-37, HU-41",1.5,"Imprescindible","T-03","2026-12-04"),
("T-06","Fundaciones","Base del frontend","React + TypeScript + Vite, rutas, barra superior, variables CSS desde rumbo-tokens.json, pantalla de login","P01",3,"Imprescindible","T-05","2026-12-05"),
("T-07","Fundaciones","Conexión con Meta","App de Meta, número de prueba de la Cloud API, verificación del webhook, túnel rápido de Cloudflare","HU-36",2,"Imprescindible","T-04","2026-12-05"),
("T-09","Datos","Normalización de teléfonos","RN-30 v2: país por defecto, Bolivia, Brasil, Perú y vecinos, estados y regla de columna; partir de normalizacion.py y sus pruebas (documento 06)","RN-30",2,"Imprescindible","T-04","2026-12-06"),
("T-12","WhatsApp","Recepción de mensajes","Recepción, deduplicación y coexistencia; persistencia comprobada con un mensaje real de prueba","RN-12, RN-17, RN-19, RNF-01",2,"Imprescindible","T-07, T-09","2026-12-18"),
("T-25","Administración","Parámetros y usuarios","Cambio de parámetros de asignación y cierre con bitácora, incluido el desborde; alta de usuarios de prueba por script","HU-34, HU-35, RN-81, RN-91",1.5,"Imprescindible","T-05","2026-12-18"),
("T-34","Datos","Alias de catálogos","Búsqueda exacta y por alias, con confirmación en la vista previa de la importación","RN-43",2,"Imprescindible","T-03, T-09","2026-12-18"),
("T-13","WhatsApp","Envío de mensajes","Responder con texto e imagen desde conversaciones asignadas, actualizar entrega por webhook y bloquear envíos fuera de la ventana de 24 h","HU-02, HU-10, RN-16",4,"Imprescindible","T-12","2026-12-19"),
("T-15","Asignación","Motor de asignación","Equipo de sede, rotación con tope, continuidad, desborde configurable y reparto de cola al liberar cupo. Contrato de disponibilidad para T-19 y pruebas simultáneas en PostgreSQL","RN-01 a RN-04, RN-07, RN-09, RN-80, RN-81",7,"Imprescindible","T-08, T-12, T-25","2026-12-19"),
("T-16","Asignación","Temporizadores","Plazo hábil, reasignación sin el operador anterior, reparto al abrir el horario y cierre tras 72 h por defecto. Ejecución cada minuto","RN-05, RN-09, RN-15",2.5,"Imprescindible","T-15","2026-12-20"),
("T-17","Bandeja","Tiempo real","WebSocket con avisos privados tras guardar mensajes, asignar, reasignar y cerrar. Bandeja en vivo con reconexión","HU-04, RNF-03",2,"Imprescindible","T-12, T-15","2026-12-20"),
("T-10","Datos","Importar bases de contactos","Detección de encabezados, datos a nivel de archivo, unión de columnas, nombre de perfil, etiqueta de origen y marca sin WhatsApp; sin historiales (RN-47); vista previa y errores","HU-29, RN-40, RN-44, RN-47",5,"Imprescindible","T-09, T-34","2026-12-20"),
("T-18","Bandeja","Bandeja: lista y chat","Lista con pestañas, chat y compositor, según el wireframe P02","HU-01 a HU-04",5.5,"Imprescindible","T-06, T-13, T-15, T-17","2026-12-21"),
("T-33","Bandeja","Bandeja: acciones","Tomar, Transferir y Cerrar con motivo; botones deshabilitados con su explicación","HU-05 a HU-08",4,"Imprescindible","T-18, T-16","2026-12-21"),
("T-19","Bandeja","Estado del operador","Selector disponible, pausa, desconectado y señal de sesión; sin detección automática de desconexión","HU-05",1,"Imprescindible","T-18","2026-12-21"),
("T-20","Leads","Ficha y etapas del lead","Ficha mínima junto al chat, tutor para menores, marca de intención de inscribirse, etapas automáticas, perdido con motivo","HU-15, HU-16, RN-20, RN-21, RN-35",4,"Imprescindible","T-33","2026-12-22"),
("T-21","Repositorio","Artículos y atajos","Crear, editar y publicar con vigencia, sin versiones (recorte 3 aplicado); insertar con / en el compositor; el lead pasa a informado","HU-20, HU-21, RN-60 a RN-63",2.5,"Imprescindible","T-18, T-20","2026-12-22"),
("T-22","Derivaciones","Derivar a Plataforma","Datos mínimos por tipo, texto listo para copiar, el lead pasa a derivado","HU-27, RN-51",1.5,"Imprescindible","T-20","2026-12-22"),
("T-11","Datos","Importar inscritos y cruzar","Sin CI obligatorio; cruce por CI, teléfono y nombre + fecha de nacimiento, y lista de sin coincidencia (recorte 4 aplicado); colegio y localidad; fechas dudosas","HU-30, RN-41, RN-42, RN-46",4,"Imprescindible","T-10, T-20","2026-12-22"),
("T-27","Demo","Entorno de la demo","Laptop con túnel con nombre y URL fija, configuración de prueba y respaldo verificable de la base","—",2,"Imprescindible","T-07","2026-12-30"),
("T-23","Reportes","Informe de telemarketing","P10 con informe diario, consolidado, indicadores y descarga en Excel; rpt_jornada y rol de solo lectura para Metabase","HU-32, HU-44, RN-82, RN-90",3.5,"Imprescindible","T-11","2026-12-23"),
("T-26","Demo","Datos de ejemplo","Excel ficticios con formatos representativos, personas repetidas entre bases y coincidencias con el archivo de inscritos","—",1.5,"Imprescindible","T-10, T-11","2026-12-23"),
("T-28","Demo","Guion y ensayo","Dos ensayos integrales del candidato, comprobación del plan B y video de respaldo","—",3,"Imprescindible","T-19, T-21, T-22, T-23, T-26, T-27","2027-01-02"),
("T-14","WhatsApp","Agrupar ráfagas","Lote por 20 s de silencio; un solo aviso por ráfaga","RN-10, RN-11",2,"Deseable","T-12","—"),
("T-24","Supervisión","Pantalla propia del tablero en vivo","Según el wireframe P06; en la demo lo reemplaza el tablero de operación de Metabase","HU-12, HU-13",4,"Deseable","T-15, T-17","—"),
("T-30","Administración","Pantalla de parámetros","Editar parámetros y horario desde la interfaz","HU-35",2,"Deseable","T-25","—"),
("T-31","Demo","Despliegue en Oracle Cloud","Servidor encendido 24 h para que las administradoras lo prueben solas","—",2,"Deseable","T-27","—"),
("T-32","Datos","Candidatos por nombre parecido","Candidatos del cruce por nombre parecido y pantalla lado a lado del wireframe P09 con resaltado de coincidencias","HU-31",3,"Deseable","T-11","—"),
("T-35","Gestiones","Registrar una gestión desde la ficha","Tipo, propósito, resultado, nota y fecha de próximo contacto; historial en la ficha desde el primer día de uso","HU-40, RN-45, RN-83",2,"Deseable","T-20","—"),
("T-36","Reportes","Cierre de jornada","Pantalla P14: informe del día ya calculado y tres campos (comentarios, otros recibidos, observaciones)","HU-45, RN-84",1.5,"Deseable","T-23","—"),
("T-29","IA","Extracción de la ficha con IA","Analizar con Gemini (capa gratuita, solo datos de prueba), ficha con valores sugeridos","HU-24",5,"Opcional","T-20","—"),
]

IDX = {t[0]: t for t in T}


def fmt(h):
    return f"{h:g}".replace(".", ",")


def main():
    por_prioridad = collections.defaultdict(float)
    for t in T:
        por_prioridad[t[6]] += t[5]
    dias = collections.OrderedDict()
    for t in sorted([t for t in T if t[8] != "—"], key=lambda x: x[8]):
        dias.setdefault(t[8], []).append(t)
    for t in T:
        if t[8] == "—":
            continue
        for d in [x.strip() for x in t[7].split(",") if x.strip() != "—"]:
            assert IDX[d][8] != "—" and IDX[d][8] <= t[8], f"{t[0]} depende de {d}, planificada después"

    nombres = {
        "2026-12-18": "vie 18 dic", "2026-12-19": "sáb 19 dic", "2026-12-20": "dom 20 dic",
        "2026-12-21": "lun 21 dic", "2026-12-22": "mar 22 dic", "2026-12-23": "mié 23 dic",
        "2026-12-30": "mié 30 dic", "2027-01-02": "sáb 2 ene",
    }  # fmt: skip
    filas = [
        "| ID | Épica | Tarea | Alcance en la demo | Historias y reglas | Horas | Depende de |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in ("Imprescindible", "Deseable", "Opcional"):
        filas.append(f"| | **{p}** | | | | **{fmt(por_prioridad[p])}** | |")
        for t in T:
            if t[6] == p:
                marca = " ✅" if t[0] in HECHAS else ""
                filas.append(f"| {t[0]}{marca} | {t[1]} | {t[2]} | {t[3]} | {t[4]} | {fmt(t[5])} | {t[7]} |")
    filas_dias = ["| Día | Tareas | Horas |", "|---|---|---|"]
    for clave, nombre in nombres.items():
        ts = dias.get(clave, [])
        if ts:
            texto = ", ".join(t[0] + " " + t[2] for t in ts)
            filas_dias.append(f"| {nombre} | {texto} | {fmt(sum(t[5] for t in ts))} |")
        else:
            filas_dias.append(f"| {nombre} | Colchón para pruebas y correcciones | — |")

    with open(AQUI / "backlog-demo.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ID", "Épica", "Tarea", "Alcance en la demo", "Historias y reglas", "Horas", "Prioridad",
                    "Depende de", "Día planificado", "Estado"])  # fmt: skip
        for t in T:
            w.writerow([*t, "Hecha" if t[0] in HECHAS else "Pendiente"])
    plantilla = (AQUI / "plantilla.md").read_text(encoding="utf-8")
    md = plantilla.replace("{{TABLA}}", "\n".join(filas)).replace("{{DIAS}}", "\n".join(filas_dias))
    (AQUI / "backlog-y-guion.md").write_text(md, encoding="utf-8", newline="\n")
    hechas = sum(t[5] for t in T if t[0] in HECHAS and t[6] == "Imprescindible")
    print(f"Imprescindible: {fmt(hechas)} de {fmt(por_prioridad['Imprescindible'])} h hechas; {len(HECHAS)} tareas")


if __name__ == "__main__":
    main()
