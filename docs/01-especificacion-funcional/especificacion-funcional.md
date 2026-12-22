# 01 · Especificación funcional

**CRM de Marketing y Telemarketing** · Versión 0.9 (borrador) · 22 de diciembre de 2026

Este documento define **qué hace el sistema**: quién lo usa, qué puede hacer cada rol, qué reglas se aplican de forma automática y cómo se comprueba que cada función está terminada. No define tecnología ni pantallas. La tecnología está en la visión y la arquitectura, y las pantallas estarán en el documento 04.

Cada historia y cada regla tiene un ID estable (`HU-xx`, `RN-xx`, `RNF-xx`) para referenciarla desde el backlog, el código y las pruebas.

---

## 1. Glosario

| Término | Significado en este sistema |
|---|---|
| **Contacto** | Una persona real, registrada una sola vez. Se identifica por su teléfono normalizado y, cuando llega del cruce con inscritos, por su CI. |
| **Tipo de contacto** | Prospecto, estudiante actual, padre/madre o tutor, u otro. Solo los prospectos generan leads. |
| **Línea** | Un número de WhatsApp, una página de Facebook o una cuenta de Instagram o TikTok que recibe mensajes. Las de cada sede están asociadas a ella; las corporativas no tienen sede. |
| **Sede** | Cada una de las 8 sedes de la universidad: Cochabamba (incluye el Campus Florida), Ivirgarzama, El Alto, Cobija, Santa Cruz, La Paz, Puerto Quijarro y Guayaramerín. |
| **Equipo de sede** | Operadores responsables de una sede: reciben primero sus conversaciones y trabajan sus bases (RN-80). Hoy son parejas que cubren dos sedes cada una. |
| **Desborde** | Paso de una conversación a otro operador cuando el equipo de su sede no puede atenderla. Una administradora lo activa o lo desactiva (RN-81). |
| **Conversación** | Un episodio de atención entre un contacto y una línea, con apertura y cierre. Un contacto tiene muchas conversaciones a lo largo del tiempo. |
| **Lead** | El interés de un contacto en estudiar, dentro de un periodo de admisión. Tiene una carrera y una sede de interés principales y avanza por etapas. |
| **Periodo** | Periodo académico al que se postula, por ejemplo `1/2027`. Cada periodo tiene fechas de captación. |
| **Ficha mínima** | Datos del prospecto que se deben capturar: nombre, sede de interés, carrera de interés, edad y sexo. |
| **Cola** | Conversaciones sin operador asignado, esperando a que alguien de su equipo (o del resto, con desborde) tenga espacio. |
| **Tope** | Máximo de conversaciones que un operador atiende a la vez y que le "deben respuesta" (ver RN-02). |
| **Ráfaga** | Varios mensajes seguidos del mismo contacto en pocos segundos; se tratan como una sola consulta. |
| **Derivación** | Caso enviado a otra unidad (casi siempre Plataforma) con datos mínimos y plazo de confirmación. |
| **Ventana de 24 h** | Regla de WhatsApp: una empresa solo puede enviar mensajes libres hasta 24 horas después del último mensaje del contacto. Fuera de esa ventana solo se pueden enviar plantillas aprobadas por Meta. |
| **Horario de atención** | Lunes a viernes de 07:45 a 22:00 en dos turnos, y sábados y domingos con turnos de fin de semana (horario provisional: 08:00 a 12:30), hora de Bolivia. |
| **Artículo** | Ficha del repositorio de conocimiento: carrera por sede, promoción, sede, guion o procedimiento. |
| **Gestión** | Acción de seguimiento sobre un contacto fuera del chat: una llamada, un mensaje, un envío masivo o una visita, con su resultado (RN-45). |
| **Coexistencia** | Modo de Meta en que un número de WhatsApp funciona a la vez en el CRM y en la app WhatsApp Business, con sus dispositivos vinculados (por ejemplo, WhatsApp Web en la computadora de la Dirección Nacional). |
| **Alias** | Otra forma de escribir un valor de catálogo ("ING. DE SISTEMAS" para Ingeniería de Sistemas), aprendida al importar (RN-43). |

---

## 2. Actores y permisos

### 2.1 Actores

| Actor | Tipo | Descripción |
|---|---|---|
| Operador | Usuario | Atiende conversaciones y trabaja las bases de las sedes de su equipo. Hoy son 8, en 4 parejas de dos sedes cada una (RN-80). |
| Administradora | Usuario | Supervisa, reasigna, gestiona el repositorio, campañas y reportes. También puede atender. Hoy son 2. |
| Administrador técnico | Usuario | Configura líneas, usuarios, parámetros, integraciones y respaldos. |
| Prospecto | Externo | Persona que escribe por WhatsApp u otro canal. Nunca usa el CRM directamente. |
| Plataforma | Externo | Unidad que recibe derivaciones. En el MVP no usa el CRM: recibe avisos por WhatsApp interno. |
| Sistema | Automático | Motor de asignación, temporizadores, cierres automáticos, cruces e importaciones. |
| IA | Automático | Responde preguntas frecuentes, extrae la ficha, resume y sugiere, siempre dentro de reglas (RN-70 a RN-77). |

### 2.2 Matriz de permisos

✅ permitido · ⚠️ permitido con condición · — no permitido

| Acción | Operador | Administradora | Admin. técnico |
|---|---|---|---|
| Ver y responder sus conversaciones | ✅ | ✅ | — |
| Ver conversaciones de otros (solo lectura) | ✅ | ✅ | ✅ |
| Tomar una conversación ajena | ⚠️ de la cola de sus sedes (de cualquiera, con desborde activo) o con tiempo vencido (RN-06) | ✅ siempre | — |
| Transferir una conversación | ⚠️ solo las suyas | ✅ cualquiera | — |
| Cerrar una conversación | ⚠️ solo las suyas | ✅ cualquiera | — |
| Editar la ficha del contacto y el lead | ✅ | ✅ | — |
| Marcar un lead como perdido | ✅ | ✅ | — |
| Fusionar contactos duplicados | — | ✅ | ✅ |
| Crear una derivación | ✅ | ✅ | — |
| Ver el tablero en tiempo real | ⚠️ solo su carga | ✅ | ✅ |
| Explorar reportes | — | ✅ | ✅ |
| Exportar datos personales | — | ✅ (queda registrado) | ✅ (queda registrado) |
| Editar y publicar artículos del repositorio | ⚠️ proponer borradores | ✅ | — |
| Importar Excel de campañas e inscritos | — | ✅ | ✅ |
| Gestionar campañas | — | ✅ | ✅ |
| Cambiar parámetros de asignación y horarios | — | ✅ | ✅ |
| Activar o desactivar el desborde | — | ✅ | ✅ |
| Definir el equipo de cada sede | — | ✅ | ✅ |
| Ver los contactos de sus sedes | ✅ sin exportar | ✅ | ✅ |
| Gestionar usuarios, líneas y catálogos | — | ⚠️ catálogos | ✅ |
| Ver la bitácora de auditoría | — | ✅ | ✅ |

---

## 3. Módulos

| ID | Módulo | Qué cubre | Prioridad |
|---|---|---|---|
| M1 | Bandeja | Lista de conversaciones, chat, envío de mensajes, historial | Demo |
| M2 | Asignación y supervisión | Motor de reparto, cola, tiempos, tablero en tiempo real | Demo |
| M3 | Contactos y leads | Ficha mínima, etapas, búsqueda, fusión, consentimiento | Demo |
| M4 | Repositorio de conocimiento | Artículos, vigencias, atajos, imágenes | Demo |
| M5 | IA | Sugerencias, extracción de ficha, resúmenes, atención fuera de horario | MVP |
| M6 | Derivaciones | Envío a Plataforma, plazos y confirmación | Demo (básico) |
| M7 | Importación y cruce | Excel de campañas, Excel de inscritos, cruce y revisión | Demo |
| M8 | Reportes | Vistas para Metabase, exportaciones | Demo |
| M9 | Administración | Usuarios, líneas, catálogos, parámetros, horarios, campañas | Demo (mínimo) |
| M10 | Auditoría | Bitácora de acciones sensibles | MVP |

---

## 4. Historias de usuario

Formato: *Como [rol], quiero [acción], para [beneficio].* Los criterios de aceptación usan **Dado / Cuando / Entonces**. Una historia está terminada cuando se cumplen todos sus criterios.

### M1 · Bandeja

#### HU-01 · Ver mis conversaciones — `Demo`
Como **operador**, quiero ver en una lista las conversaciones que tengo asignadas, para saber a quién debo responder primero.
- Dado que tengo conversaciones asignadas, cuando abro la bandeja, entonces veo primero las que me deben respuesta (`asignada`, `en_atencion`), ordenadas por tiempo de espera del prospecto, de mayor a menor.
- Cada fila muestra: nombre o teléfono, línea (con su sede), último mensaje, tiempo de espera, etapa del lead y una marca si la ventana de 24 h está por vencer.
- Las conversaciones en `esperando_prospecto` aparecen en una pestaña aparte y no cuentan para mi tope.
- Puedo filtrar por línea, etapa y texto.

#### HU-02 · Responder con texto, imagen o artículo — `Demo`
Como **operador**, quiero responder con texto, adjuntar imágenes o insertar un artículo del repositorio, para dar información completa en pocos mensajes.
- Cuando envío un mensaje, entonces aparece en el chat con su estado de entrega (enviado, entregado, leído, fallido).
- Cuando escribo `/` seguido de un atajo, entonces veo los artículos publicados y vigentes que coinciden, y al elegir uno se inserta su texto y su imagen, que puedo editar antes de enviar.
- Si el envío falla, el mensaje queda marcado como fallido con la razón y una opción para reintentar.
- La primera respuesta registra el tiempo de primera respuesta de la conversación (RN-05).

#### HU-03 · Ver el historial del contacto — `Demo`
Como **operador**, quiero ver las conversaciones anteriores y los datos del contacto junto al chat, para no preguntar dos veces lo mismo.
- Junto al chat veo la ficha del contacto, su lead del periodo actual con su etapa, y la lista de conversaciones anteriores con fecha, línea, operador y motivo de cierre.
- Puedo abrir cualquier conversación anterior en modo lectura.

#### HU-04 · Recibir mensajes en tiempo real — `Demo`
Como **operador**, quiero que los mensajes nuevos aparezcan sin recargar la página, para responder a tiempo.
- Cuando un prospecto escribe en una conversación mía, entonces el mensaje aparece en menos de 3 segundos (RNF-03) y la conversación sube en la lista.
- Cuando el sistema me asigna una conversación nueva, entonces recibo un aviso visual y sonoro (el sonido se puede desactivar).

#### HU-05 · Cambiar mi estado — `Demo`
Como **operador**, quiero indicar si estoy disponible, en pausa o desconectado, para recibir conversaciones solo cuando puedo atenderlas.
- Solo recibo asignaciones automáticas en estado `disponible` (RN-01).
- Al pasar a `pausa`, conservo mis conversaciones pero no recibo nuevas.
- Al pasar a `desconectado`, se aplica RN-08.
- Mi estado y su hora de cambio quedan registrados.

#### HU-06 · Tomar una conversación — `Demo`
Como **operador**, quiero tomar una conversación de la cola o una cuyo tiempo de respuesta venció, para que ningún prospecto quede esperando.
- Dado que una conversación está en la cola o con primera respuesta vencida, cuando presiono "Tomar", entonces pasa a mi nombre aunque haya superado mi tope, y queda registrado quién la tomó y cuándo.
- Dado que una conversación está asignada a otro operador y dentro de su tiempo, entonces el botón "Tomar" no está disponible para mí (sí para administradoras).
- Si dos personas presionan "Tomar" a la vez, solo una lo logra y la otra ve un aviso.

#### HU-07 · Transferir una conversación — `Demo`
Como **operador**, quiero transferir una conversación a otro operador o devolverla a la cola, para cuando no puedo continuarla.
- Puedo transferir solo mis conversaciones; una administradora puede transferir cualquiera.
- Al transferir elijo destino (operador o cola) y escribo un motivo opcional, que el destinatario ve como nota interna.
- Si el operador destino está lleno, veo una advertencia, pero la transferencia se puede confirmar.

#### HU-08 · Cerrar una conversación con clasificación — `Demo`
Como **operador**, quiero cerrar una conversación indicando cómo terminó, para que no quede abierta y los reportes sean confiables.
- Para cerrar elijo un motivo: `resuelta`, `derivada`, `no_aplica` (spam o tema ajeno) o `duplicada`.
- Si el contacto es de tipo prospecto, no puedo cerrar como `resuelta` sin que el lead tenga al menos sede y carrera de interés (RN-14).
- Al cerrar, la conversación sale de mi bandeja y libera espacio en mi tope.

#### HU-09 · Escribir una nota interna — `MVP`
Como **operador**, quiero dejar notas internas en la conversación, para que quien la reciba después tenga contexto.
- Las notas se ven en el chat con otro estilo, nunca se envían al prospecto y muestran autor y hora.

#### HU-10 · Respetar la ventana de 24 h — `Demo`
Como **operador**, quiero saber si todavía puedo escribir libremente a un contacto, para que mis mensajes no fallen.
- Dado que pasaron más de 24 horas desde el último mensaje del contacto, entonces el cuadro de texto se bloquea y muestra que solo se pueden enviar plantillas (función futura).
- Cuando faltan menos de 2 horas para que cierre la ventana, la conversación muestra una marca de aviso.

### M2 · Asignación y supervisión

#### HU-11 · Asignación automática — `Demo`
Como **administradora**, quiero que las conversaciones nuevas se repartan solas de forma equitativa, para que nadie las acapare y nadie quede sin trabajo.
- Cuando entra una conversación nueva en horario de atención, entonces se asigna según RN-01 a RN-04 y RN-80 en menos de 5 segundos si hay un operador elegible en el equipo de su sede, o en el resto si el desborde está activo (RN-81).
- Si no hay operador elegible, la conversación queda en la cola y se asigna en cuanto alguien de su equipo (o del resto, con desborde) libere espacio.
- Cada asignación queda en el historial de asignaciones con su motivo (`rotacion`, `continuidad`, `toma`, `transferencia`, `reasignacion_tiempo`, `administradora`, `desborde`).

#### HU-12 · Tablero en tiempo real — `Demo`
Como **administradora**, quiero ver la cola y la carga del equipo en tiempo real, para intervenir antes de que un prospecto espere demasiado.
- El tablero muestra, agrupado por equipo de sede: conversaciones en cola y la espera más larga; conversaciones con primera respuesta vencida; por operador, su estado, su carga sobre su tope y su tiempo de respuesta del día; derivaciones vencidas; y cuántas conversaciones pasaron por desborde en el día.
- El tablero muestra si el desborde está activo y permite cambiarlo con un solo paso (HU-41).
- Los números se actualizan sin recargar la página, al menos cada 10 segundos.
- Al hacer clic en un número veo la lista de conversaciones que lo componen.

#### HU-13 · Reasignar — `Demo`
Como **administradora**, quiero reasignar cualquier conversación o redistribuir las de un operador, para equilibrar la carga o cubrir ausencias.
- Puedo reasignar una conversación a un operador específico o a la cola.
- Puedo devolver a la cola todas las conversaciones de un operador con un solo paso.
- Cada reasignación queda registrada con motivo `administradora`.

#### HU-14 · Alertas de tiempo — `MVP`
Como **administradora**, quiero recibir alertas cuando una conversación lleva demasiado tiempo sin respuesta, para actuar a tiempo.
- Cuando una conversación es reasignada por tiempo vencido (RN-05), entonces las administradoras conectadas reciben un aviso en el CRM.
- Cuando una conversación en `en_atencion` lleva más de 15 minutos sin respuesta del operador (parámetro), entonces se marca en el tablero.

### M3 · Contactos y leads

#### HU-15 · Completar la ficha mínima — `Demo`
Como **operador**, quiero registrar los datos del prospecto mientras converso, para que el contacto quede completo sin llenar formularios largos.
- Junto al chat veo los campos de la ficha mínima (nombre, sede, carrera, edad, sexo) y los adicionales (nivel académico, departamento y localidad de residencia, tipo de contacto).
- Si la edad indica que es menor de 18, la ficha muestra los campos del tutor (nombre, parentesco y celular opcional) y una marca de "menor de edad" (RN-35).
- Los campos de sede y carrera se eligen de los catálogos; no se escriben a mano.
- Un indicador muestra si la ficha está completa (RN-33).
- Si la IA propuso valores (HU-24), aparecen precargados y marcados como "sugeridos" hasta que los confirmo.

#### HU-16 · Gestionar la etapa del lead — `Demo`
Como **operador**, quiero ver y actualizar la etapa del lead, para reflejar en qué punto está el prospecto.
- Las etapas automáticas (RN-21) cambian solas; las manuales (`en_seguimiento`, `perdido`) las cambio yo.
- Para marcar `perdido` debo elegir un motivo del catálogo (costo, distancia, horario, eligió otra universidad, no responde, otro).
- Cada cambio de etapa queda en el historial del lead con fecha, autor y origen (manual, sistema o IA).

#### HU-17 · Buscar contactos — `Demo`
Como **operador**, quiero buscar un contacto por nombre, teléfono o CI, para encontrar su historial rápido.
- La búsqueda acepta el teléfono en cualquier formato (con o sin +591, con espacios) y lo normaliza antes de buscar (RN-30).
- Los resultados muestran nombre, teléfono, etapa del lead actual y fecha del último contacto.

#### HU-18 · Fusionar contactos duplicados — `MVP`
Como **administradora**, quiero fusionar dos contactos que son la misma persona, para que su historial quede unido.
- Elijo el contacto que se conserva; las conversaciones, leads, identidades y etiquetas del otro pasan a él.
- Si ambos tienen un valor distinto en un campo, elijo cuál se conserva.
- La fusión queda en la bitácora y no se puede deshacer desde la interfaz.

#### HU-19 · Registrar la baja de mensajes de marketing — `MVP`
Como **operador**, quiero registrar cuando una persona pide no recibir más promociones, para respetarlo.
- Si el contacto escribe una palabra de baja (`BAJA`, `STOP`, `NO MOLESTAR`, configurable), el sistema registra la baja automáticamente (RN-34).
- Un contacto dado de baja nunca entra en una campaña saliente.

### M4 · Repositorio de conocimiento

#### HU-20 · Usar el repositorio durante la atención — `Demo`
Como **operador**, quiero buscar artículos por carrera, sede o palabra clave, para responder con información oficial y actualizada.
- La búsqueda devuelve solo artículos publicados y vigentes (RN-60).
- Cada artículo muestra su fecha de vigencia y, si la tiene, su imagen.
- Al insertar un artículo en el chat, el sistema registra qué artículo se usó (sirve para RN-21 y para medir qué contenido funciona).

#### HU-21 · Crear y publicar artículos — `Demo`
Como **administradora**, quiero crear, editar y publicar artículos con fecha de vigencia, para que la información de costos y promociones esté siempre al día.
- Un artículo tiene: tipo, título, atajo opcional, contenido, carrera y sede (opcionales según el tipo), imágenes, vigencia desde y hasta, responsable.
- Los artículos de tipo `promocion` exigen fecha de fin de vigencia.
- Al guardar cambios en un artículo publicado se crea una nueva versión; la anterior queda en el historial.
- Un operador puede crear borradores; solo una administradora publica.

#### HU-22 · Cargar el conocimiento existente — `MVP`
Como **administradora**, quiero importar las notas que hoy usamos (Google Keep, documentos), para no empezar desde cero.
- Puedo pegar o subir texto y crear borradores a partir de él; cada borrador se revisa antes de publicarse.

### M5 · IA

#### HU-23 · Recibir sugerencias de respuesta — `MVP`
Como **operador**, quiero que la IA me sugiera una respuesta basada en el repositorio, para responder más rápido sin perder control.
- Cuando el prospecto escribe, la IA propone una respuesta citando los artículos que usó; yo la edito, la envío o la descarto.
- Si la IA no encuentra información en el repositorio, lo dice y no propone datos inventados (RN-71).

#### HU-24 · Extracción de la ficha — `MVP` (opcional en la demo)
Como **operador**, quiero que la IA detecte en la conversación los datos de la ficha mínima, para no tener que tipearlos.
- Cuando el prospecto menciona su edad, carrera, sede o nombre, la IA los propone en la ficha como "sugeridos".
- Nada se guarda como confirmado sin la acción del operador, salvo en atención fuera de horario, donde queda como sugerido hasta que un humano lo revise.

#### HU-25 · Resumen de la conversación — `MVP`
Como **operador** que recibe una conversación transferida, quiero un resumen, para entender el caso en segundos.
- Al abrir una conversación transferida o reasignada veo un resumen de 3 a 5 líneas: qué pidió, qué se le envió y qué falta.

#### HU-26 · Atención fuera de horario — `MVP`
Como **administradora**, quiero que la IA atienda las consultas frecuentes fuera del horario de atención, para no perder prospectos de noche y los domingos.
- Fuera de horario, la IA responde con base en el repositorio, intenta completar la ficha de forma natural (RN-75) e informa cuándo responderá un asesor.
- Al abrir el horario de atención, esas conversaciones entran a la cola con prioridad alta, ordenadas por antigüedad.

### M6 · Derivaciones

#### HU-27 · Derivar a Plataforma — `Demo`
Como **operador**, quiero derivar un caso a Plataforma con los datos que necesita, para que el prospecto pueda inscribirse sin repetir información.
- Elijo el tipo (`inscripcion`, `documentacion`, `factura`, `pago_exterior`); el sistema exige los datos mínimos de ese tipo (RN-51).
- El sistema genera el texto del aviso con formato fijo, que copio y envío por WhatsApp interno (en el MVP), y registro la hora de envío.
- La derivación de tipo `inscripcion` pasa el lead a `derivado` (RN-21).

#### HU-28 · Seguir las derivaciones — `MVP`
Como **administradora**, quiero ver las derivaciones pendientes y vencidas, para insistir con Plataforma cuando haga falta.
- Una derivación sin confirmación dentro del plazo (24 horas hábiles, parámetro) pasa a `vencida` y aparece en el tablero.
- El operador o la administradora marca `confirmada` cuando Plataforma responde.

### M7 · Importación y cruce

#### HU-29 · Importar un Excel de campaña — `Demo`
Como **administradora**, quiero importar las bases de Excel de campañas anteriores, para unificar todo en una sola base sin duplicados.
- Subo un archivo `.xlsx` o `.csv`, elijo la campaña (o creo una) e indico los datos a nivel de archivo: país por defecto, sede, colegio y responsable, si corresponden (RN-44).
- El sistema detecta la fila de encabezados; yo la confirmo y relaciono cada columna con un campo del sistema. Puedo unir dos columnas (nombres + apellidos) y marcar una columna como "nombre de perfil de WhatsApp". Las columnas de historial (mensajes enviados, llamadas, fechas de seguimiento) se dejan sin importar (RN-47). El sistema recuerda la relación para la próxima vez.
- Los textos de carrera, sede y línea que no reconoce me los propone para confirmar una vez (RN-43).
- Los contactos importados quedan con una etiqueta de origen (por ejemplo, "Base: Beca anticipada nov 2026"), para elegirlos después como público de una campaña.
- Antes de confirmar veo una vista previa: filas nuevas, filas que coinciden con contactos existentes, teléfonos `probable` para revisar y filas con error (RN-30).
- Al confirmar se aplica RN-40; al final veo un resumen y puedo descargar las filas con error.
- La base se asocia a la sede de la que viene; sus contactos quedan disponibles para el equipo de esa sede (RN-80).

#### HU-30 · Importar inscritos y cruzarlos — `Demo`
Como **administradora**, quiero importar el Excel de nuevos inscritos de Plataforma, para saber qué consultas terminaron en inscripción.
- Subo el archivo y elijo el periodo y, si el archivo es de una sola sede, la sede (RN-44); el sistema cruza cada inscrito según RN-41.
- Al final veo: inscritos cruzados automáticamente (por qué método), candidatos para revisión manual, inscritos sin coincidencia y filas con fechas dudosas (RN-46).
- Importar el mismo archivo dos veces no duplica inscritos (RN-42).

#### HU-31 · Revisar candidatos dudosos — `MVP`
Como **administradora**, quiero confirmar o descartar las coincidencias dudosas, para que el cruce sea confiable.
- Veo cada inscrito junto a sus contactos candidatos, con los campos que coinciden resaltados; confirmo uno o marco "sin coincidencia".

### M8 · Reportes

#### HU-32 · Explorar métricas — `Demo`
Como **administradora**, quiero explorar consultas, perfiles y conversiones con filtros, para preparar informes sin minar datos a mano.
- Puedo filtrar por periodo, fechas, sede, carrera, línea, canal, campaña, operador, sexo y rango de edad.
- La demo incluye 4 tableros: informe diario de telemarketing (HU-44), operación, embudo de captación y perfil del prospecto.
- Los reportes leen vistas preparadas para ello, con un usuario de base de datos de solo lectura (RN-90).

#### HU-44 · Informe diario de telemarketing — `Demo`
Como **administradora**, quiero ver el informe diario de cada funcionario y de cada sede en el formato de la unidad, calculado por el CRM, para dejar de consolidar planillas a mano.
- El informe tiene las mismas columnas y el mismo orden que el formato REPORTE_TELEMARKETING: una fila por funcionario, sede y día, calculada según RN-82.
- Un consolidado con rango de fechas (un día, una semana o un mes) muestra los totales, el rendimiento por funcionario y el movimiento por sede, igual que la hoja "Consolidado".
- Los indicadores de la hoja "Indicadores" se calculan solos: porcentaje de respuesta, cumplimiento de seguimiento, interesados nuevos, conversión a inscripción y pendientes al cierre, con la antigüedad y el responsable de cada pendiente.
- Puedo descargar el informe en Excel con las columnas del formato.

#### HU-45 · Cerrar mi jornada — `MVP`
Como **operador**, quiero completar al final del día lo que el CRM no cuenta solo, para que mi informe diario quede completo sin llenar una planilla.
- Veo mi informe del día ya calculado y agrego solo: comentarios recibidos en las páginas (hasta que exista HU-43), otros mensajes recibidos fuera del CRM y observaciones o incidencias (RN-84).
- Puedo corregir mi cierre el mismo día; después, solo una administradora, y el cambio queda en la bitácora.

#### HU-33 · Exportar informes — `MVP`
Como **administradora**, quiero exportar resultados a Excel y PDF, para enviarlos a gerencia.
- Toda exportación que incluye datos personales queda en la bitácora (quién, cuándo, qué filtros, cuántas filas).

### M9 · Administración

#### HU-34 · Gestionar usuarios — `Demo`
Como **administrador técnico**, quiero crear usuarios, asignarles un rol y desactivarlos, para controlar quién accede.
- Un usuario desactivado no puede iniciar sesión; su historial se conserva.
- Para cada operador se puede definir un tope propio; si no se define, usa el general.

#### HU-35 · Configurar parámetros y horario — `Demo` (mínimo)
Como **administradora**, quiero ajustar los parámetros de asignación y el horario de atención, para adaptar el sistema a la temporada.
- Los parámetros de la sección 6 se cambian desde la interfaz, sin tocar código, y cada cambio queda en la bitácora.
- El horario se define por día de la semana, incluidos sábado y domingo; los feriados se registran en una lista.

#### HU-36 · Gestionar líneas — `Demo`
Como **administrador técnico**, quiero registrar las líneas conectadas y su sede, para que cada conversación sepa por dónde entró.
- Cada línea tiene canal, nombre visible, número, identificador de Meta, sede asociada (opcional), indicador de prueba y estado activo.

#### HU-37 · Gestionar catálogos — `Demo`
Como **administradora**, quiero mantener los catálogos de sedes, carreras, oferta por sede, periodos y motivos de pérdida, para que los datos sean uniformes.
- No se puede eliminar un elemento en uso; solo desactivarlo.

#### HU-38 · Gestionar campañas — `MVP`
Como **administradora**, quiero registrar campañas con sus fechas, presupuesto y anuncios, para medir cuántos inscritos genera cada una.
- Puedo asociar a una campaña los identificadores de anuncios de Meta; los contactos que llegan desde esos anuncios quedan atribuidos automáticamente (RN-23).

#### HU-40 · Registrar una gestión — `MVP`
Como **operador**, quiero registrar el resultado de una llamada o de un mensaje fuera del chat, para que el seguimiento no quede en una nota libre ni en un Excel.
- Desde la ficha elijo el tipo, el propósito y el resultado de una lista (RN-45, RN-83) y, si quiero, escribo una nota. El propósito viene propuesto según el contexto.
- La ficha muestra el historial de gestiones del contacto, con fecha y autor. El historial empieza el día en que el CRM entra en uso; lo anterior queda en los Excel (RN-47).
- Un resultado `volver_a_contactar` me pide la fecha del próximo contacto y la conversación aparece ese día en mi bandeja.

#### HU-41 · Organizar los equipos por sede — `Demo`
Como **administradora**, quiero definir qué operadores responden por cada sede y decidir si las conversaciones pueden pasar a otros cuando el equipo no da abasto, para que cada sede tenga responsables sin que nadie espere de más.
- Asigno uno o más operadores a cada sede; un operador puede cubrir varias. El cambio rige para las asignaciones siguientes y queda en la bitácora.
- Activo o desactivo el desborde desde el tablero (HU-12) o desde los parámetros (HU-35); el cambio queda en la bitácora.
- Una sede sin equipo recibe atención de todos, como una línea corporativa.

#### HU-42 · Ver la base de mis sedes — `MVP`
Como **operador**, quiero ver los contactos de las sedes de mi equipo, con sus gestiones pendientes, para organizar el trabajo de mi sede sin llevar un Excel aparte.
- La lista muestra los contactos cuya sede de interés es una de las mías, los que escribieron a una línea de mis sedes y los de las bases importadas para mis sedes, con nombre, teléfono, carrera, etapa y próxima gestión.
- Puedo filtrar por sede, etapa, etiqueta de origen y gestión pendiente. La exportación la hace una administradora y queda registrada (HU-33).

#### HU-43 · Responder comentarios de las páginas — `Futuro`
Como **operador**, quiero ver y responder desde el CRM los comentarios de las publicaciones de las páginas de mis sedes, para no tener que entrar a cada red social.
- Los comentarios llegan a una bandeja propia, separada de los mensajes directos.

### M10 · Auditoría

#### HU-39 · Consultar la bitácora — `MVP`
Como **administradora**, quiero ver quién hizo qué y cuándo en acciones sensibles, para resolver dudas y controlar el uso de los datos.
- La bitácora registra al menos: tomas, transferencias, reasignaciones, cierres manuales, cambios de etapa, fusiones, importaciones, exportaciones, cambios de parámetros y de usuarios.
- Se puede filtrar por usuario, acción y fecha. Nadie puede editar ni borrar registros de la bitácora.

---

## 5. Reglas de negocio

### 5.1 Asignación (M2)

- **RN-01 · Elegibilidad.** Un usuario es elegible para recibir una asignación automática si: está activo, tiene rol de operador (o es administradora con "recibe asignaciones" activado), su estado es `disponible`, tiene una sesión activa (última señal hace menos de 2 minutos) y su carga es menor que su tope.
- **RN-02 · Carga.** La carga de un operador es el número de sus conversaciones en estado `asignada` o `en_atencion`, es decir, las que le deben respuesta. Las conversaciones en `esperando_prospecto` siguen siendo suyas, pero no cuentan para el tope. Si contaran, las conversaciones que esperan hasta 72 h llenarían el tope y bloquearían el reparto.
- **RN-03 · Selección por rotación.** Entre los elegibles del equipo de la sede (RN-80) se elige al que lleva más tiempo sin recibir una asignación (`ultima_asignacion_en` más antigua; quien nunca recibió va primero). En caso de empate, al de menor carga; después, al de menor ID.
- **RN-04 · Continuidad.** Si el contacto tuvo una conversación cerrada en los últimos 7 días (parámetro) o tiene un lead activo con último operador, y ese operador es elegible, la conversación se le asigna a él con motivo `continuidad`. Si no es elegible, se aplica RN-03.
- **RN-05 · Primera respuesta y reasignación por tiempo.** Una conversación `asignada` debe recibir la primera respuesta humana en 10 minutos (parámetro), contados solo dentro del horario de atención. Si vence, vuelve a la cola con prioridad alta, el operador anterior queda excluido de esa conversación en la siguiente asignación y se registra el motivo `reasignacion_tiempo`. Las respuestas de la IA no detienen este temporizador.
- **RN-06 · Tomar.** Un operador solo puede tomar una conversación ajena si está en la cola o si su primera respuesta venció. Una administradora puede tomar cualquiera. Con el desborde inactivo (RN-81), solo puede tomar de la cola conversaciones de sus sedes o sin sede. Tomar ignora el tope. La operación es atómica: si dos usuarios toman a la vez, gana el primero.
- **RN-07 · Cola.** La cola se ordena por prioridad (alta antes que normal) y después por hora de llegada (la más antigua primero). Cada vez que un operador libera espacio o pasa a `disponible`, se le asigna la primera conversación de la cola de sus sedes o sin sede; si no hay y el desborde está activo, la primera de cualquier sede.
- **RN-08 · Desconexión.** Cuando un operador pasa a `desconectado`, o pierde la sesión por más de 15 minutos (parámetro) dentro del horario de atención, sus conversaciones `asignada` y `en_atencion` vuelven a la cola. Las conversaciones en `esperando_prospecto` quedan a su nombre; si el prospecto responde mientras está desconectado, se reasigna según RN-03.
- **RN-09 · Fuera de horario.** Fuera del horario de atención no hay asignación automática: las conversaciones nuevas quedan en la cola (y la IA atiende, cuando está activa, según RN-74). Al abrir el horario, la cola se reparte según RN-07.
- **RN-80 · Equipos por sede.** La sede de una conversación es la de su línea; si la línea no tiene sede (corporativa), la de interés del lead vinculado; si tampoco hay, no tiene sede. Cada sede tiene un equipo: los operadores asignados a ella (HU-41). Una conversación con sede se asigna por rotación (RN-03) entre los elegibles de ese equipo; una sin sede, o de una sede sin equipo, entre todos los elegibles. La continuidad (RN-04) va primero: quien ya atendió al contacto lo recibe aunque sea de otro equipo. Las bases importadas para una sede (RN-40) son trabajo de su equipo.
- **RN-81 · Desborde.** Con `asignacion.desborde_activo` en verdadero, si ningún operador del equipo de la sede es elegible (todos en pausa, desconectados o en su tope), la conversación se asigna por rotación entre los demás elegibles, con motivo `desborde`; siempre se prefiere al equipo cuando hay alguien disponible. Con el desborde inactivo, la conversación espera en la cola de su sede hasta que alguien de su equipo tenga espacio, y una administradora puede asignarla a mano (HU-13). Lo activa o desactiva una administradora (HU-41); arranca apagado.

### 5.2 Conversaciones y mensajes (M1)

- **RN-10 · Ráfagas.** Los mensajes entrantes de un mismo contacto se agrupan en un lote mientras no pasen 20 segundos (parámetro) sin un mensaje nuevo, con un máximo de 60 segundos desde el primero. Cada lote genera un solo aviso al operador y, cuando corresponde, una sola respuesta de la IA.
- **RN-11 · Adjuntos excesivos.** Si un lote trae más de 10 adjuntos (parámetro), todos se guardan, pero la IA no los procesa uno por uno y el operador ve un aviso de "muchos adjuntos".
- **RN-12 · Apertura.** Un mensaje entrante abre una conversación nueva si el contacto no tiene una conversación abierta en esa línea. Hay como máximo una conversación abierta por contacto y línea.
- **RN-13 · Estado según quién habló último.** En una conversación con operador: si el último mensaje es del prospecto, está `en_atencion` (le debe respuesta el operador); si el último mensaje es del operador o de la IA, está `esperando_prospecto`. El sistema actualiza este estado solo.
- **RN-14 · Cierre manual.** Solo el operador asignado o una administradora pueden cerrar. Si el contacto es prospecto y el motivo es `resuelta`, el lead debe tener sede y carrera de interés.
- **RN-15 · Cierre automático por inactividad.** Una conversación en `esperando_prospecto` sin mensajes del prospecto durante 72 horas (parámetro) se cierra con motivo `sin_respuesta`. Si su lead estaba en una etapa activa, pasa a `en_espera`.
- **RN-16 · Ventana de 24 h.** Solo se pueden enviar mensajes libres si el último mensaje del contacto en esa línea tiene menos de 24 horas. Fuera de la ventana, el sistema rechaza el envío libre (en el futuro se ofrecerán plantillas aprobadas).
- **RN-17 · Idempotencia.** Cada mensaje de Meta tiene un identificador único; si llega dos veces (Meta reintenta envíos), se guarda una sola vez.
- **RN-18 · Mensajes de la IA.** Los mensajes enviados por la IA se guardan con autor `ia` y se distinguen visualmente en el chat.
- **RN-19 · Respuestas desde la app (coexistencia).** Las líneas de WhatsApp de las sedes funcionan en coexistencia: el número sigue en la app WhatsApp Business y en sus dispositivos vinculados, como la computadora de la Dirección Nacional. Meta envía al CRM una copia de cada mensaje que se envía desde ahí. El CRM la guarda con autor `app` (sin usuario, porque no se sabe quién la escribió) y la muestra en el chat como "respondido desde la app". Cuenta como respuesta humana: detiene el temporizador de primera respuesta (RN-05) y aplica RN-13. Si la conversación está en la cola, sigue en la cola con esa marca, para que quien la reciba vea lo que ya se respondió. El historial de chats que Meta sincroniza al conectar un número no se importa (RN-47).

### 5.3 Leads (M3)

- **RN-20 · Creación.** Se crea un lead cuando un contacto se clasifica como prospecto (por el operador o por la IA confirmada) y no tiene un lead para el periodo de captación vigente. Hay como máximo un lead por contacto y periodo. Si la persona se interesa en más de una carrera, la principal va en el lead y las demás se registran como intereses adicionales.
- **RN-21 · Etapas automáticas.**
    - `nuevo` → `calificado` cuando el lead tiene sede y carrera de interés.
    - `calificado` → `informado` cuando se envía al prospecto un artículo de tipo ficha de carrera o promoción, o cuando el operador lo marca.
    - cualquier etapa activa → `derivado` cuando se crea una derivación de tipo `inscripcion`.
    - cualquier etapa → `inscrito` cuando el cruce con inscritos lo confirma (RN-41).
    - etapa activa → `en_espera` por cierre automático sin respuesta (RN-15).
- **RN-22 · Etapas manuales y retrocesos.** `en_seguimiento` y `perdido` son manuales; `perdido` exige motivo. Las etapas no retroceden, con dos excepciones: un lead `en_espera` o `perdido` vuelve a `en_seguimiento` si el prospecto escribe de nuevo dentro del mismo periodo. `inscrito` es final.
- **RN-23 · Atribución.** La campaña de origen del lead es el primer contacto del periodo: el anuncio de Meta que inició la conversación (si el mensaje trae su identificador y está asociado a una campaña) o la campaña del Excel importado. El canal y la línea de origen son los de la primera conversación del periodo. El último operador se actualiza con cada conversación atendida.

### 5.4 Datos de contacto (M3)

- **RN-30 · Normalización de teléfonos.** Todo teléfono se guarda en formato internacional E.164. Cada importación declara un **país por defecto** (Bolivia, salvo que se indique otro), que se usa para los números sin código de país. Se quitan espacios, guiones, paréntesis y ceros de discado, y se aplican estas reglas en orden: primero los números que ya traen código de país (Bolivia 591, Brasil 55, Perú 51, Argentina 54, Chile 56, Paraguay 595), después los que no lo traen, según el país por defecto. Cada teléfono queda con un estado:
    - `valido`: celular reconocido. Es el único estado que une contactos automáticamente.
    - `probable`: tiene forma de teléfono pero no se puede asegurar (por ejemplo, un celular de Brasil sin código en una importación con Bolivia por defecto, o un fijo boliviano). Va a revisión.
    - `invalido`: formato no reconocido (por ejemplo, 8 dígitos que empiezan con 5). No se importa como teléfono.
    - `no_es_telefono`: identificador interno de 13 a 15 dígitos sin código de país reconocible. Si más de la mitad de una columna está en este estado, todos sus valores con forma de teléfono pasan a `probable` (regla de columna).
    - `vacio`.

    Implementación: `backend/app/nucleo/telefonos.py`, con sus pruebas en `backend/tests/test_telefonos.py` (casos con la forma de los Excel reales, números ficticios). Origen: código de referencia del [documento 06](../06-datos-de-origen/analisis-y-reglas-de-importacion.md), sección 6.
- **RN-31 · Identidad y unicidad.** En WhatsApp, la identidad de una persona es su *business-scoped user ID* (BSUID), que Meta envía en todos los webhooks de mensajes; el teléfono llega además cuando está disponible. Un contacto puede existir sin teléfono. Dos registros con el mismo BSUID, o con el mismo teléfono en estado `valido`, son el mismo contacto. El CI, cuando existe, es único. El nombre de perfil de WhatsApp se guarda en la identidad del canal y nunca completa el nombre de la ficha.
- **RN-32 · Datos que no se sobrescriben.** Una importación o una sugerencia de la IA nunca reemplaza un dato ya confirmado por un humano; solo completa campos vacíos.
- **RN-33 · Ficha mínima.** La ficha está completa cuando tiene nombre, sede de interés, carrera de interés, edad (declarada o por fecha de nacimiento) y sexo. La edad declarada se guarda con su fecha, para calcular la edad en cualquier momento posterior. El sexo admite `femenino`, `masculino` y `prefiere_no_decir`.
- **RN-34 · Consentimiento y baja.** Escribirnos autoriza a responder la consulta (mensajes de servicio), no a enviar promociones. El consentimiento para promociones se registra con fecha y origen. Las palabras de baja (configurables) registran la baja de inmediato, y un contacto dado de baja queda excluido de toda campaña saliente. Los contactos que llegan de los Excel no traen consentimiento registrado: antes de incluirlos en una campaña saliente por WhatsApp hay que obtenerlo, porque Meta exige que la persona haya aceptado recibir mensajes de la empresa.
- **RN-35 · Menores de edad.** Los menores de 18 años se atienden igual que cualquier prospecto: muchos están por salir bachilleres y son el público principal. Cuando se conoce que la persona es menor, se le pide el nombre de su padre, madre o tutor, que acompaña el proceso de inscripción, y se registra como un contacto de tipo `tutor` vinculado al menor (el celular del tutor es opcional). Dos condiciones dependen de ese dato: una derivación de tipo `inscripcion` de un menor exige el tutor (RN-51), y un menor solo entra en campañas salientes si tiene tutor registrado y consentimiento para avisos.

### 5.5 Importación y cruce (M7)

- **RN-40 · Importación de bases de contactos.** Por cada fila: se normaliza el teléfono (RN-30); si es `valido` y existe un contacto con ese teléfono, se completan sus campos vacíos (RN-32); si no existe, se crea. Se importan solo datos de la persona y de su interés: nombre, teléfono, correo, sede, carrera, modalidad, colegio y localidad. Si una columna indica que el número no tiene WhatsApp o es equivocado, el contacto queda marcado así, para excluirlo de campañas por WhatsApp. Cada contacto importado recibe una etiqueta de origen con el nombre de la base. Las filas con teléfono `probable` quedan para revisión antes de crear o unir contactos; las que no tienen teléfono válido no crean contactos y se reportan. Cada fila guarda su contenido original para poder auditarla.
- **RN-41 · Cruce de inscritos.** Para cada inscrito, en este orden:
    1. CI igual al de un contacto → coincidencia automática.
    2. Teléfono `valido` igual al de un contacto → coincidencia automática.
    3. Nombre normalizado igual y misma fecha de nacimiento que un contacto que la tiene → coincidencia automática.
    4. Nombre parecido y misma carrera y sede en un lead del periodo → candidato para revisión manual; nunca automática.
    5. Ninguna → `sin_coincidencia` (inscrito que no pasó por marketing, o con datos distintos).

    Con una coincidencia confirmada: el contacto completa los campos vacíos con los del inscrito (CI, fecha de nacimiento, sexo, colegio, localidad); su lead del periodo pasa a `inscrito` y queda vinculado al registro del inscrito.
- **RN-42 · Reimportación.** Un inscrito se identifica por CI y periodo; si no tiene CI, por teléfono, nombre normalizado y periodo. Importarlo de nuevo actualiza el registro existente en lugar de duplicarlo.
- **RN-43 · Catálogos con alias.** Las carreras, sedes, líneas, colegios y medios de conocimiento que llegan como texto se normalizan (sin tildes, mayúsculas, signos ni espacios de más) y se buscan en este orden: el catálogo, los alias ya aprendidos y, si no aparecen, el valor más parecido, que la administradora confirma una sola vez. Lo confirmado queda guardado como alias para las siguientes importaciones. Textos como "Otros" o vacíos quedan sin valor.
    En la demo del 26 de diciembre se aplican la búsqueda exacta normalizada y los alias cargados o confirmados. Los valores desconocidos o ambiguos quedan para revisión manual. Las sugerencias por parecido se aplazan.
- **RN-44 · Estructura del archivo.** El importador detecta la fila de encabezados y la primera columna de la tabla (que pueden no ser la primera fila ni la columna A), trata los encabezados repetidos por su posición e ignora las columnas vacías. Los datos que el archivo trae una sola vez (sede en el título, colegio en el nombre de la hoja, responsable) se indican en el formulario de importación y se aplican a todas las filas.
- **RN-45 · Gestiones.** Una gestión es una acción de seguimiento sobre un contacto: tipo (`llamada`, `mensaje`, `envio_masivo`, `visita`), resultado (`enviado`, `no_tiene_whatsapp`, `no_contesta`, `apagado`, `numero_equivocado`, `interesado`, `no_interesado`, `volver_a_contactar`, `inscrito`, `otro`), fecha, autor y nota. Se registran desde la ficha (HU-40); no se importan desde los Excel (RN-47). Un resultado `inscrito` en una gestión es una señal para el operador, no una inscripción: la inscripción se confirma solo con el cruce (RN-41).
- **RN-46 · Fechas dudosas.** Una fecha de inscripción fuera de las fechas de captación del periodo, o una fecha de nacimiento que da menos de 12 o más de 80 años, se importa vacía con la advertencia "fecha dudosa" y su texto original guardado, para que la administradora la corrija.
- **RN-47 · Empezar limpio.** Los Excel existentes son materia prima de contactos para las campañas que vienen, no un historial a migrar. De ellos se importa solo lo que describe a la persona y su interés (RN-40). Los historiales (mensajes y llamadas anteriores, resultados, pertenencia a campañas pasadas, conversaciones del sistema actual) quedan en los archivos como fuente histórica. Desde el primer día de uso, parcial o definitivo, todo proceso y todo dato nuevo nace en el CRM.

### 5.6 Derivaciones (M6)

- **RN-50 · Estados.** Una derivación pasa por `pendiente_envio` → `enviada` → `confirmada`, o termina en `vencida` o `cancelada`.
- **RN-51 · Datos mínimos por tipo.**

    | Tipo | Datos obligatorios |
    |---|---|
    | `inscripcion` | Nombre completo, teléfono, carrera, sede, periodo; si es menor de 18, nombre y parentesco del tutor |
    | `documentacion` | Nombre completo, teléfono, CI, detalle del documento |
    | `factura` | Nombre completo, CI, número de factura, corrección pedida |
    | `pago_exterior` | Nombre completo, teléfono, país de residencia, carrera, sede |

- **RN-52 · Plazo.** El plazo de confirmación es de 24 horas hábiles (parámetro) desde que se envió; al vencer, la derivación pasa a `vencida`.
- **RN-53 · Cierre de la conversación.** Una conversación con una derivación `enviada` se puede cerrar con motivo `derivada`; la derivación sigue su propio ciclo.

### 5.7 Repositorio (M4)

- **RN-60 · Visibilidad.** Operadores e IA solo ven y usan artículos `publicado` cuya vigencia incluye el momento actual.
- **RN-61 · Vencimiento.** Un artículo cuya fecha de fin de vigencia pasó deja de mostrarse automáticamente, sin intervención manual.
- **RN-62 · Versiones.** Editar un artículo publicado crea una versión nueva; los mensajes enviados conservan la referencia a la versión que se usó.
- **RN-63 · Atajos únicos.** Dos artículos publicados no pueden tener el mismo atajo.

### 5.8 IA (M5)

- **RN-70 · Alcance.** La IA solo trata temas de admisión de la universidad. Ante otros temas, lo dice y ofrece pasar con un asesor.
- **RN-71 · Sin inventar.** La IA responde solo con información de artículos publicados y vigentes. Si no la encuentra, no improvisa precios, fechas ni requisitos: ofrece pasar con un asesor.
- **RN-72 · Paso a humano.** La IA deja de responder y prioriza la conversación para un humano cuando: el prospecto quiere inscribirse o pide una llamada; hay una queja, un pago, una factura o un caso de estudiante extranjero; lleva dos respuestas seguidas sin resolver la duda; o la persona pide hablar con alguien. Si quiere inscribirse, además marca la intención en el lead (RN-83).
- **RN-73 · Modo en horario.** En horario de atención, la IA trabaja como copiloto: sugiere al operador y no envía mensajes sola, salvo que una administradora active la respuesta automática de preguntas frecuentes (parámetro, apagado por defecto).
- **RN-74 · Modo fuera de horario.** Fuera de horario, la IA responde sola (si el parámetro está activo), informa la hora a la que responderá un asesor y deja la conversación en la cola con prioridad alta.
- **RN-75 · Ficha conversacional.** La IA pide los datos de la ficha de forma natural, sin interrogatorios: nunca antes de haber respondido la duda de la persona y como máximo una pregunta de ficha por respuesta. La única excepción es el *registro rápido*, que se hace una vez por conversación y puede pedir hasta tres datos juntos. Si la persona evita un dato, no se le vuelve a pedir en esa conversación; tras dos evasivas, no se piden más datos. Detalle en el [documento 03](../03-diseno-ia/diseno-ia.md), sección 5.
- **RN-76 · Registro.** Cada ejecución de la IA guarda: tipo, conversación, modelo, artículos usados, resultado y si un humano la aceptó, editó o descartó.
- **RN-77 · Datos en capa gratuita.** Mientras se use la capa gratuita de Gemini, la IA solo procesa datos de prueba o anonimizados (decisión del documento de visión).

### 5.9 Reportes y auditoría (M8, M10)

- **RN-82 · Informe diario calculado.** El informe diario (HU-44) tiene una fila por funcionario, sede y día (hora de Bolivia). La sede es la de la conversación (RN-80) o la del lead en las gestiones; sin sede, "Otra". Las cifras salen de lo registrado, no de lo declarado:

  | Columna del formato | Cómo la calcula el CRM |
  |---|---|
  | Hora inicio / Hora fin | Primera vez que el funcionario se puso disponible y última vez que se desconectó ese día |
  | Messenger, WhatsApp y TikTok recibidos | Mensajes entrantes por canal, para quien tenía la conversación en ese momento (si estaba en la cola, para quien la recibió). Las reacciones no cuentan |
  | Comentarios recibidos | Los anota el funcionario al cerrar su jornada (RN-84), hasta que exista HU-43 |
  | Otros recibidos | Mensajes de Instagram más los que anote el funcionario al cerrar la jornada |
  | Respuestas a entrantes | Mensajes de texto libre enviados por el funcionario en el chat |
  | Seguimientos enviados | Plantillas enviadas por el funcionario y gestiones con propósito "seguimiento" (RN-83) |
  | Contactos a base de datos, Mensajes de campaña, Recuperación de interesados, Otros enviados | Gestiones con ese propósito (RN-83) |
  | Conversaciones respondidas | Personas distintas a las que el funcionario respondió en el chat |
  | Conversaciones pendientes | Personas cuyo último mensaje del día quedó sin respuesta humana (la de la IA no cuenta; la enviada desde la app sí) |
  | Interesados nuevos | Personas que aparecen como lead por primera vez, para quien las atendía |
  | Interesados en seguimiento | Personas distintas con un seguimiento del funcionario ese día |
  | Interesados con intención de inscripción | Leads marcados con intención de inscribirse ese día (RN-83) |
  | Derivados a asesor | Derivaciones creadas por el funcionario, sin contar las canceladas |
  | Inscripciones verificadas | Leads que el cruce con los inscritos (RN-41) pasó a inscrito ese día, para el último operador que los atendió |
  | Observaciones / incidencias | Las que anota el funcionario al cerrar la jornada (RN-84) |

  Las respuestas de la IA y las enviadas desde la app (RN-19) se informan en filas propias ("IA (fuera de horario)" y "App WhatsApp"); los mensajes de conversaciones que nadie recibió, en "Sin asignar". El cumplimiento de seguimiento cuenta como cumplido un seguimiento programado si hubo una gestión o un mensaje al contacto hasta el día programado.
- **RN-83 · Propósito de lo enviado.** Cada gestión lleva un propósito: `seguimiento`, `base_datos` (contacto a una base importada), `campania`, `recuperacion` (lead perdido o en espera) u `otro`. La interfaz lo propone según el contexto: `base_datos` si el contacto vino de una importación y nunca escribió, `recuperacion` si el lead está perdido o en espera, `campania` si la gestión pertenece a una campaña, y `seguimiento` en los demás casos; el operador puede cambiarlo. La intención de inscribirse se marca en el lead cuando la IA la detecta (RN-72) o cuando el operador la marca en la ficha, y cuenta una sola vez por persona.
- **RN-84 · Cierre de jornada.** Al terminar el día, el funcionario anota por sede lo que el CRM no ve: comentarios recibidos en las páginas, otros mensajes recibidos fuera del CRM y observaciones. Si no hubo actividad en un canal, el valor es 0. Puede corregirlo el mismo día; después, solo una administradora (queda en la bitácora).
- **RN-90 · Acceso a reportes.** Metabase se conecta con un usuario de solo lectura que solo ve las vistas de reporte (`rpt_*`). Los reportes agregados no exponen nombres ni teléfonos; las vistas con datos personales solo están disponibles para las administradoras.
- **RN-91 · Bitácora inmutable.** Los registros de auditoría no se editan ni se borran.

---

## 6. Parámetros configurables

Valores iniciales aprobados por las administradoras. Se cambian desde la interfaz (HU-35).

| Clave | Valor inicial | Regla |
|---|---|---|
| `asignacion.tope_por_operador` | 8 | RN-01, RN-02 |
| `asignacion.primera_respuesta_min` | 10 | RN-05 |
| `asignacion.continuidad_dias` | 7 | RN-04 |
| `asignacion.desconexion_min` | 15 | RN-08 |
| `asignacion.alerta_sin_respuesta_min` | 15 | HU-14 |
| `asignacion.desborde_activo` | falso | RN-81 |
| `rafaga.silencio_seg` | 20 | RN-10 |
| `rafaga.maximo_seg` | 60 | RN-10 |
| `rafaga.max_adjuntos` | 10 | RN-11 |
| `cierre.inactividad_horas` | 72 | RN-15 |
| `derivacion.plazo_horas_habiles` | 24 | RN-52 |
| `ia.auto_respuesta_en_horario` | falso | RN-73 |
| `ia.auto_respuesta_fuera_horario` | verdadero (cuando la IA esté activa) | RN-74 |
| `consentimiento.palabras_baja` | BAJA, STOP, NO MOLESTAR | RN-34 |
| `ia.activa` | falso | Interruptor general de la IA |
| `ia.modelo_analisis`, `ia.modelo_respuesta`, `ia.modelo_embedding` | Ver documento 03, sección 8.4 | RN-76 |
| `ia.dimension_embedding` | 768 | Documento 03 |
| `ia.top_k` | 5 | RN-71 |
| `ia.umbral_similitud` | 0.65 | RN-71 |
| `ia.max_caracteres_respuesta` | 700 | RN-75 |

---

## 7. Estados y transiciones

### 7.1 Conversación

| Estado | Significado | Cuenta para el tope |
|---|---|---|
| `en_cola` | Sin operador; esperando asignación | — |
| `asignada` | Tiene operador; todavía sin primera respuesta humana | Sí |
| `en_atencion` | El prospecto habló último; el operador le debe respuesta | Sí |
| `esperando_prospecto` | El operador o la IA hablaron último | No |
| `cerrada` | Terminada, con motivo | — |

| Desde | Hacia | Disparador | Regla |
|---|---|---|---|
| (nueva) | `en_cola` | Mensaje entrante sin conversación abierta | RN-12 |
| `en_cola` | `asignada` | Asignación automática (del equipo o por desborde), toma o asignación de una administradora | RN-03, RN-04, RN-06, RN-80, RN-81 |
| `asignada` | `en_cola` | Primera respuesta vencida o desconexión del operador | RN-05, RN-08 |
| `asignada` | `esperando_prospecto` | Primera respuesta humana, desde el CRM o desde la app | RN-13, RN-19 |
| `en_atencion` | `esperando_prospecto` | Responde el operador, la IA o alguien desde la app | RN-13, RN-19 |
| `esperando_prospecto` | `en_atencion` | Escribe el prospecto | RN-13 |
| `en_atencion` | `en_cola` | Desconexión del operador o transferencia a la cola | RN-08, HU-07 |
| `asignada`, `en_atencion`, `esperando_prospecto` | `cerrada` | Cierre manual | RN-14 |
| `esperando_prospecto` | `cerrada` | 72 h sin mensajes del prospecto | RN-15 |
| `en_cola` | `cerrada` | Cierre por una administradora (por ejemplo, spam) | RN-14 |

Motivos de cierre: `resuelta`, `derivada`, `sin_respuesta`, `no_aplica`, `duplicada`.

### 7.2 Lead

Etapas activas: `nuevo`, `calificado`, `informado`, `en_seguimiento`, `derivado`. Etapas de salida: `inscrito` (final), `perdido`, `en_espera`. Las transiciones están en RN-21 y RN-22.

---

## 8. Requisitos no funcionales

| ID | Requisito | Criterio |
|---|---|---|
| RNF-01 | Recepción de webhooks | El backend responde a Meta en menos de 2 segundos; el procesamiento pesado (IA, notificaciones) es asíncrono. |
| RNF-02 | Volumen | Soportar al menos 500 conversaciones nuevas por día y 60 mensajes entrantes por minuto en pico (supuesto a validar con datos reales). |
| RNF-03 | Tiempo real | Un mensaje entrante aparece en la pantalla del operador en menos de 3 segundos. |
| RNF-04 | Disponibilidad | Demo: mejor esfuerzo. Piloto: 99% dentro del horario de atención. |
| RNF-05 | Seguridad | HTTPS obligatorio; contraseñas con hash moderno (Argon2); sesiones con expiración; verificación de la firma de los webhooks de Meta; secretos fuera del código. |
| RNF-06 | Privacidad | Acceso por roles; exportaciones registradas; datos de prueba en la capa gratuita de IA; retención de mensajes por 24 meses (propuesta, a aprobar). |
| RNF-07 | Respaldos | Respaldo automático diario de la base de datos, con 7 días de retención como mínimo, y una restauración probada antes del piloto. |
| RNF-08 | Auditoría | Toda acción de la lista de HU-39 queda registrada con usuario, fecha y detalle. |
| RNF-09 | Usabilidad | Usable en una laptop de 1366×768; un operador maneja su tope de conversaciones sin cambiar de pantalla; interfaz en español. |
| RNF-10 | Zona horaria | Cálculos de horario y plazos en `America/La_Paz`; almacenamiento en `timestamptz`. |
| RNF-11 | Portabilidad | Todo el sistema se levanta con `docker compose up` en cualquier servidor Linux. |
| RNF-12 | Observabilidad | Registros estructurados, chequeos de salud por servicio y alertas básicas cuando falla la recepción de webhooks. |

---

## 9. Alcance de la demo (26 de diciembre de 2026)

Ver el [plan vigente de la demo](../05-backlog-demo/backlog-y-guion.md) para el camino crítico, el guion mínimo y los recortes de presentación.

**Entran:** HU-01 a HU-08, HU-10 a HU-13, HU-15 a HU-17, HU-20, HU-21, HU-27, HU-29, HU-30, HU-32, HU-34 a HU-37, HU-41, HU-44.

**Recorrido que debe funcionar de punta a punta:**

1. Se importa un Excel de campaña: los duplicados se unifican.
2. Un mensaje llega al número de prueba de una sede y se asigna a la pareja de esa sede. Una administradora activa el desborde y, con la pareja ocupada, el siguiente mensaje pasa a otro operador.
3. El operador responde con un artículo del repositorio; el lead avanza a `informado`.
4. Se completa la ficha y se deriva a Plataforma; el lead pasa a `derivado`.
5. Se importa el Excel de inscritos: el lead pasa a `inscrito`.
6. El informe diario de la jornada aparece calculado en el formato de la unidad, por funcionario y por sede; el tablero muestra el embudo y el perfil del prospecto.
7. Una conversación sin respuesta del operador se reasigna sola a los 10 minutos.


---

## 10. Supuestos y preguntas abiertas

| # | Tema | Supuesto actual | Pendiente |
|---|---|---|---|
| 1 | Formato del Excel de campañas | Al menos nombre y teléfono; el resto es variable | Muestra real (solicitada) |
| 2 | Formato del Excel de inscritos | Incluye CI, nombre, teléfono, carrera y sede; quizá fecha de nacimiento y sexo | Muestra real (solicitada) |
| 3 | Periodos de captación | Dos por año (`1/AAAA` y `2/AAAA`) con fechas definidas por marketing | Confirmar fechas de 1/2027 |
| 4 | Volumen en pico | 60 mensajes por minuto como máximo | Medir en el piloto |
| 5 | Retención de datos | 24 meses de mensajes | Aprobación de las administradoras o de legal |
| 6 | Sedes y oferta | Una ficha por cada combinación de carrera y sede ofertada | Lista oficial de carreras por sede |
| 7 | Palabras de baja | BAJA, STOP, NO MOLESTAR | Validar con marketing |
| 8 | Horario de fin de semana | Sábados y domingos de 08:00 a 12:30 | Confirmar los turnos de fin de semana |
| 9 | Coexistencia de WhatsApp | Cada número de sede queda en la app WhatsApp Business del teléfono, en el CRM y en WhatsApp Web en la computadora de la Dirección Nacional. Condiciones: usar WhatsApp Web en el navegador, porque la app de escritorio para Windows no sincroniza en coexistencia; abrir la app del teléfono al menos cada 13 días; hasta 4 dispositivos vinculados | Verificar al conectar cada número si la coexistencia limita la verificación del negocio y los límites de envío |
| 10 | Informe diario | Una fila por funcionario, sede y día, porque cada pareja cubre dos sedes. Instagram se suma a "Otros recibidos", porque el formato no tiene columna propia | Confirmar con la unidad; se sugiere agregar una columna de Instagram al formato |

---

## Historial de cambios

| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-02 | Primer borrador, a partir del documento de visión y alcance y de las aprobaciones del 2 de diciembre. |
| 0.2 | 2026-12-02 | RN-75 incorpora el registro rápido y el límite de evasivas; nueva RN-35 (menores de edad); parámetros de la IA. Cambios surgidos del diseño de la IA (documento 03). |
| 0.3 | 2026-12-02 | RN-35 reescrita: los menores se atienden normalmente y se registra a su padre, madre o tutor; la inscripción y las campañas de un menor dependen de ese dato. HU-15 y RN-51 actualizadas. |
| 0.4 | 2026-12-03 | Cambios surgidos del análisis de los Excel reales (documento 06): RN-30, RN-31, RN-40, RN-41 y RN-42 ampliadas; nuevas RN-43 a RN-46; nueva HU-40; HU-29 y HU-30 actualizadas. |
| 0.5 | 2026-12-03 | Decisión de empezar limpio: nueva RN-47; RN-40 importa solo datos de la persona y su interés, con etiqueta de origen y marca de "sin WhatsApp"; las gestiones no se importan (RN-45, HU-29, HU-40); RN-34 advierte que los contactos de los Excel no traen consentimiento. |
| 0.6 | 2026-12-03 | Nueva organización del equipo de telemarketing: 8 sedes y 8 operadores en parejas por sede. Nuevas RN-80 (equipos por sede) y RN-81 (desborde, que activa o desactiva una administradora); RN-03, RN-06 y RN-07 ajustadas. Nueva RN-19 (respuestas desde la app en coexistencia). Nuevas HU-41 (Demo), HU-42 (MVP) y HU-43 (Futuro). Horario de 07:45 a 22:00 y turnos de fin de semana. |
| 0.7 | 2026-12-04 | Informe diario de telemarketing en el formato de la unidad: HU-44 (Demo), HU-45 (MVP), RN-82 (cómo se calcula cada columna), RN-83 (propósito de lo enviado e intención de inscripción) y RN-84 (cierre de jornada). HU-32 y HU-40 ajustadas. El desborde arranca apagado. |
| 0.8 | 2026-12-18 | La demo prevista para el 16 pasa al 26 de diciembre. El backlog conserva el alcance mínimo y los recortes propuestos. HU-24 queda fuera del calendario de la demo. |
| 0.9 | 2026-12-22 | RN-43 documenta el alcance aprobado para la demo de T-34 y aplaza las sugerencias por parecido. |
