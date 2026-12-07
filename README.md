# ProyectoU3-backend

Venus Getsemaní Semino Alemán · Unidad III

Auditoría y corrección de un dashboard financiero con Python, FastAPI, Strawberry GraphQL, Decimal, pytest y JavaScript.

## TODO 0: diagnóstico antes de modificar código

Se leyeron completos INSTRUCCIONES_EXAMEN.md y el PDF. El repositorio original estaba limpio en main, commit bb1d899e9d12272eb56c1fe6e125ef47b372c153; se conserva el historial y todos sus archivos.

Resultado inicial real: **8 failed, 4 passed, 3 skipped**, con un aviso de deprecación Starlette/HTTPX. [Salida completa](evidencias/pytest-inicial.txt).

| Síntoma reproducido | Hipótesis inicial y causa confirmada al leer código | Evidencia |
| --- | --- | --- |
| Banco muestra 11249.00 y omite días | El cálculo parte del saldo base sin sumar movimientos anteriores, incluye el inactivo de 9999 y recorre únicamente fechas con movimientos | [GraphQL inicial](evidencias/graphql-inicial.json) |
| Empresa A consulta y modifica la cuenta privada B; cuenta cerrada consultable | La validación central solo comprueba existencia; faltan empresa y estado activo | GraphQL inicial y pruebas visibles |
| Un reintento crea otra fila y reutilizar la llave no falla | Store ignora idempotencyKey dentro del bloqueo | GraphQL inicial: primer envío tx-100, reintento tx-101, conflicto aceptado tx-102 |
| Una respuesta antigua reemplaza el período más reciente | loadSeries renderiza cualquier respuesta sin comprobar vigencia | [Captura original](evidencias/dashboard-carrera-inicial.png), [registro navegador](evidencias/navegador-inicial.json) |

Orden seleccionado: seguridad centralizada, cálculo financiero, idempotencia atómica, control de respuestas asíncronas, tres pruebas adicionales y documentación final. Primero se protege la cuenta para no calcular ni escribir datos de otra empresa. Se descarta corregir solo el aspecto de la gráfica: las respuestas GraphQL también están equivocadas. La evidencia inicial queda conservada para comparar con el resultado final.

Entorno: Arch Linux, Python 3.14.10. Las dependencias se instalaron en .venv; no se realizaron instalaciones globales. La autenticación de GitHub se verificó con la cuenta Venus-Semino y el proyecto está publicado en su repositorio público. origin apunta a ProyectoU3-backend y upstream conserva el repositorio del profesor, con push deshabilitado.

## Instalación y ejecución

Requisitos: Git y Python 3.10 o superior con soporte para venv. La entrega se verificó en Arch Linux con **Python 3.14.10**, FastAPI 0.165.2, Strawberry 0.345.3, Uvicorn 0.56.0 y pytest 9.2.0. [Versiones exactas del entorno de verificación](evidencias/dependencias-utilizadas.txt). Las dependencias originales conservan sus rangos; ese archivo registra la instalación utilizada, no es necesario instalar Playwright para usar la aplicación.

```bash
git clone https://github.com/Venus-Semino/ProyectoU3-backend.git
cd ProyectoU3-backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
uvicorn app.main:app --reload
```

Dashboard: http://127.0.0.1:8000. GraphiQL: http://127.0.0.1:8000/graphql. Comprobación del servidor: http://127.0.0.1:8000/health. Si el puerto está ocupado, usar `uvicorn app.main:app --reload --port 8001` y cambiar el puerto en las URL. No se requieren Docker, base de datos ni variables de ambiente.

Los comandos anteriores se ejecutan desde la raíz del repositorio clonado, donde están `app/`, `dashboard/`, `tests/` y `requirements.txt`.

En el panel Headers de GraphiQL se puede agregar:

```json
{"Authorization": "Bearer admin-empresa-a"}
```

Estos son tokens originales de demostración, no credenciales reales:

| Sesión | Token | Empresa | Permisos |
| --- | --- | --- | --- |
| Ana | `admin-empresa-a` | A | accounts.read, transactions.read, transactions.write |
| Carlos | `consulta-empresa-a` | A | accounts.read, transactions.read |
| Beatriz | `admin-empresa-b` | B | accounts.read, transactions.read, transactions.write |
| Samuel | `sin-lectura-empresa-a` | A | Ningún permiso financiero |

Los datos están en memoria. Reiniciar el servidor restaura los datos originales. Ejecutar doble envío agrega un ingreso de 10.00 una sola vez; por eso cambia el saldo. pytest reinicia el almacén antes de cada prueba.

## Correcciones y decisiones por TODO

### TODO 1: seguridad y aislamiento

Síntoma y causa: la validación solo comprobaba existencia y permitía leer o modificar cuentas de otra empresa e inactivas. `get_account_for_session` ahora exige `accounts.read`, existencia, estado activo y coincidencia con la empresa de la sesión. Consultas conservan `transactions.read` y mutaciones `transactions.write`. La autenticación original sigue rechazando tokens ausentes o inválidos. No se recibe una empresa libre desde el cliente.

Se descartó validar únicamente en el dashboard o duplicar las condiciones por resolver: un cliente GraphQL podría saltarse la interfaz y las copias podrían divergir. La función común evita eso. El mensaje para cuenta ajena, inexistente o inactiva es exactamente `Cuenta no disponible`, sin detalles de la cuenta. Evidencia: pruebas visibles, prueba propia de escritura y [respuestas GraphQL finales](evidencias/graphql-final.json).

### TODO 2: serie financiera

Síntoma y causa: saldo inicial incompleto, movimiento inactivo sumado y días vacíos ausentes. Se filtran inactivos antes de cualquier suma. Los movimientos anteriores actualizan el saldo base con su signo; los del período se agrupan por fecha hasta el límite inclusivo. Se recorren todos los días del intervalo y se crean ceros cuando no hay movimientos. Cada punto suma ingresos menos egresos al acumulado; el cierre es ese mismo acumulado. Se conserva la validación del período invertido.

Se descartó rellenar fechas solo en JavaScript: el backend debe devolver una serie válida a cualquier consumidor. No hay saldos precargados en la lógica. Todo cálculo monetario usa `Decimal`; GraphQL lo serializa como texto con dos decimales. La conversión a Number que ya existía en el navegador se usa únicamente para presentación. También se rechazan importes no finitos antes de comparar o insertar. Evidencia: pruebas financieras visibles, prueba propia de un solo día, JSON final y captura del dashboard.

### TODO 3: idempotencia

Síntoma y causa: la llave se almacenaba pero no se consultaba. El almacén mantiene un índice `(company_id, idempotency_key)` y compara cuenta, fecha, tipo normalizado e importe Decimal. La empresa se deriva de la cuenta previamente autorizada usando la sesión. La comprobación, comparación e inserción permanecen dentro del mismo `with self._lock`; también se devuelve una copia en los reintentos.

Elegí una llave única por empresa: dos empresas no deberían bloquearse por elegir el mismo texto. Dentro de una empresa, cambiar de cuenta con la misma llave es un conflicto. Una llave distinta permite otro movimiento igual. Se descartó comparar el importe textual, porque `100.0` y `100.00` son equivalentes, y buscar fuera del bloqueo, porque permitiría dos inserciones concurrentes. El conflicto usa `ValidationError` de `app.errors` con `otros datos`; no se usa ValueError. Evidencia: prueba propia con 16 reintentos concurrentes y dos representaciones de importe, pruebas visibles y GraphQL final.

La garantía actual pertenece a un único almacén en memoria y proceso. Reiniciar elimina movimientos e índice. Con persistencia o varios workers habría que usar una restricción única por empresa/llave y una transacción de base de datos; un RLock de Python no coordina procesos distintos.

### TODO 4: respuestas fuera de orden

Síntoma y causa: cualquier respuesta podía renderizar, sin comprobar si ya había una consulta más reciente. Se agregó un contador compartido entre carga de cuentas y serie. Cada solicitud captura su número y verifica vigencia antes de renderizar o gestionar un error. Cambiar de sesión también invalida la serie pendiente. Actualizar mientras aún no hay una cuenta seleccionada no invalida la carga de cuentas.

Elegí el contador porque permite comprobar claramente que solo la respuesta vigente actualiza gráfica, tabla, indicadores y estado. Se descartó usar únicamente AbortController: cancelar el transporte no sustituye la comprobación de vigencia cuando una respuesta ya está terminando. La petición anterior termina en el servidor y su resultado se ignora; no se muestra como error. También se ignora AbortError en los manejadores. Se conservan `delayMs` y los eventos originales de los controles.

Evidencia real en Chromium con Playwright: período 1–7 lento seguido de 4–7 sin retraso; después de esperar ambas respuestas permanecen cuatro filas y saldo inicial 1400.00. Se comparó el HTML de gráfica, tabla, saldos, período y estado antes y después de la respuesta antigua. También pasó el caso de un período inválido lento cuyo error llega después del éxito reciente y el cambio a Beatriz durante una petición pendiente. [Registro](evidencias/navegador-final.json), [captura](evidencias/respuestas-fuera-de-orden.png) y [video real](evidencias/demostracion.webm).

### TODO 5: pruebas propias

Había tres pruebas omitidas que no comprobaban comportamiento. Se reemplazaron por exactamente tres pruebas ejecutables:

1. Período de un día: incluye el egreso de la fecha, calcula anteriores y excluye el ingreso futuro.
2. Escritura: rechaza cuenta ajena, cerrada e inexistente; una sesión con transactions.write pero sin accounts.read tampoco escribe y el almacén queda intacto.
3. Idempotencia: 16 reintentos concurrentes normalizan `100.0`/`100.00`; otra cuenta de la misma empresa entra en conflicto; otra empresa puede usar la llave y una llave distinta permite otra operación legítima.

Se descartó copiar literalmente casos visibles o sustituir servicios por mocks: no cubrirían condiciones nuevas ni comprobarían el bloqueo real. No se modificó `tests/test_visible.py`, sus valores esperados ni los datos originales. Evidencia: [pytest final](evidencias/pytest-final.txt).

### TODO 6: documentación y propuesta

Faltaba README y una decisión de comunicación asíncrona. Este documento registra instalación, diagnóstico inicial, alternativas, resultados observados, límites y propuesta. Se descartó afirmar que una cola por sí sola notifica al navegador: hace falta un transporte de salida y recuperación de eventos. La propuesta siguiente no está implementada. Evidencia de documentación: ejecución desde una copia limpia y relación de cada resultado con archivos reales.

## Resultados observados

| Verificación | Antes | Después |
| --- | --- | --- |
| pytest | 4 correctas, 8 fallidas, 3 omitidas | **15 correctas, 0 fallidas, 0 omitidas** |
| Banco, apertura 1–7 noviembre | 1000.00 | 1200.00 |
| Banco, cierre 1–7 noviembre | 11249.00 | 1450.00 |
| Reintento de una llave | tx-100 y tx-101 | tx-100 y tx-100 |
| Petición antigua | Reemplaza período reciente | Se ignora sin cambiar contenido ni estado |

Hay un aviso de deprecación Starlette/HTTPX que no es una falla. Se conserva la dependencia original; no se oculta el aviso.

Serie obtenida por GraphQL para Banco, del 1 al 7 de noviembre de 2026:

| Fecha | Ingresos | Egresos | Neto | Saldo |
| --- | ---: | ---: | ---: | ---: |
| 2026-11-01 | 300.00 | 0.00 | 300.00 | 1500.00 |
| 2026-11-02 | 0.00 | 100.00 | -100.00 | 1400.00 |
| 2026-11-03 | 0.00 | 0.00 | 0.00 | 1400.00 |
| 2026-11-04 | 50.00 | 0.00 | 50.00 | 1450.00 |
| 2026-11-05 | 0.00 | 0.00 | 0.00 | 1450.00 |
| 2026-11-06 | 0.00 | 0.00 | 0.00 | 1450.00 |
| 2026-11-07 | 0.00 | 0.00 | 0.00 | 1450.00 |

Total de ingresos 350.00, egresos 100.00 y neto 250.00. La apertura suma el saldo base 1000.00 y el ingreso previo de 200.00. El 3 de noviembre tiene ceros porque su movimiento está inactivo; el 5, 6 y 7 no tienen movimientos, pero conservan el saldo del día anterior. Banco 4–7 abre en 1400.00; Caja cierra en -50.00 y Ahorro devuelve siete puntos con saldo cero. [JSON completo](evidencias/graphql-final.json).

La llave `evidencia-final`, con importe `100.0` y luego `100.00`, devolvió **tx-100** en ambos envíos. Cambiar el importe a 101.00 devolvió `La llave ya se utilizó con otros datos`. En otra instancia limpia, el botón del navegador también devolvió tx-100 dos veces y el saldo subió de 1450.00 a 1460.00 una sola vez. [Captura](evidencias/doble-envio.png).

| Comprobación de seguridad real | Resultado |
| --- | --- |
| A consulta Banco | Permitida, cierre 1450.00 |
| B consulta su cuenta privada | Permitida, cierre 7500.00 |
| A consulta o modifica cuenta B | Cuenta no disponible |
| A consulta cuenta cerrada | Cuenta no disponible |
| Carlos intenta crear movimiento | Permiso insuficiente |
| Samuel consulta serie | Permiso insuficiente |
| Token inválido o ausente | No autorizado |

Evidencia: [respuestas GraphQL](evidencias/graphql-final.json), [rechazo en dashboard](evidencias/sin-permisos.png). Los rechazos no incluyen nombres, saldo ni empresa de la cuenta ajena.

## Propuesta arquitectónica: alertas de números rojos

Propongo una cola durable para trabajo interno, un consumidor asíncrono y SSE para entregar alertas al navegador. Es una ampliación futura, no una funcionalidad de esta entrega.

El flujo sería:

1. La API valida sesión, permisos, empresa e idempotencia y registra el movimiento junto con un evento en una tabla outbox dentro de la misma transacción. El evento tiene eventId, companyId, accountId y versión de la cuenta.
2. Un publicador lee outbox y envía mensajes persistentes a una cola durable, usando confirmación del broker. Si falla la publicación, conserva la entrada y reintenta.
3. Un worker consume por cuenta en orden, calcula el nuevo saldo y detecta la transición de saldo no negativo a negativo. Guarda el saldo, el eventId procesado y la notificación de forma atómica. Confirma el mensaje solo después de persistir los efectos.
4. El servicio de notificaciones entrega los registros autorizados al navegador mediante un flujo SSE. El navegador recibe la alerta y puede consultar de nuevo la serie GraphQL.

La cola comunica componentes internos y permite que el cálculo continúe sin una petición HTTP abierta. SSE es el transporte HTTP de servidor a navegador. No conectaría el navegador directamente al broker ni utilizaría una única cola compartida para repartir alertas entre navegadores, porque cada usuario autorizado debe poder recuperar sus propias notificaciones.

Si el worker está desconectado, los mensajes quedan en la cola durable. Si cae después de procesar pero antes del ACK, puede recibirlos nuevamente. Por eso usaría una restricción única `(consumidor, eventId)` y persistiría el efecto y la marca de procesamiento en la misma transacción; además, una notificación sería única por evento/transición. Los fallos transitorios se reintentan con espera progresiva; los permanentes pasan a una cola de errores tras un límite, con supervisión. Durabilidad, confirmaciones y consumidores idempotentes deben diseñarse juntos: las confirmaciones permiten reentrega y no garantizan un efecto único por sí solas. Esta parte se apoya en la [guía de confiabilidad de RabbitMQ](https://www.rabbitmq.com/docs/reliability) y en su [documentación de confirmaciones](https://www.rabbitmq.com/docs/confirms).

Para el navegador, cada evento SSE lleva `id`. Al reconectar, `Last-Event-ID` permite pedir al servicio los posteriores a ese cursor, según el [estándar HTML de SSE](https://html.spec.whatwg.org/dev/server-sent-events.html). El servidor debe conservar un historial de notificaciones: SSE solo no lo guarda. Al recargar la página se recupera también el cursor persistido y se consultan pendientes; si expiró la retención, se sincroniza el estado actual y se informa que hubo un hueco. El cliente deduplica por eventId y no considera la entrega SSE como confirmación de que la persona leyó el aviso. El endpoint siempre filtra por empresa y permisos de la sesión; con EventSource nativo se podría usar una cookie de sesión segura y HttpOnly, sin colocar tokens en la URL.

Selecciono SSE porque la necesidad es enviar alertas del servidor al navegador; las escrituras continúan por GraphQL. Frente a polling evita consultas periódicas cuando no cambió nada y reduce la espera hasta el siguiente intervalo. Frente a WebSocket requiere menos protocolo propio para este flujo unidireccional y ya ofrece reconexión/cursor; si después se necesitara interacción bidireccional continua, reconsideraría WebSocket. La cola aporta procesamiento y reintentos, y SSE entrega; ninguno reemplaza la persistencia de notificaciones.

## Reproducir las evidencias

Los scripts de `herramientas/` son verificaciones adicionales, no cambian la cantidad de pruebas de pytest. Para GraphQL iniciar un servidor limpio y ejecutar desde otra terminal con `.venv` activa:

```bash
python herramientas/verificar_graphql.py final
```

Ese script agrega un movimiento al verificar idempotencia. Antes de la prueba del navegador detener y volver a iniciar el servidor para recuperar la semilla original. Para Playwright:

```bash
python -m pip install playwright==1.65.3
python -m playwright install chromium
python herramientas/verificar_navegador.py
```

El script usa el Chromium ya disponible en esta máquina si existe; en otra máquina utiliza el instalado por Playwright. El video es una grabación real de la sesión automatizada, sin capturas simuladas. `evidencias/reproducir_original.py` registra cómo se reprodujo la falla original; sus aserciones se refieren al código anterior y no deben pasar sobre el corregido.

Prueba manual equivalente: seleccionar Ana y Banco; período 1–7 de noviembre de 2026, retraso 1.2 segundos, Actualizar; antes de que termine cambiar Desde a 4 de noviembre, Sin retraso y Actualizar; esperar ambas respuestas. Deben permanecer cuatro filas, período 4–7, apertura 1400.00 y cierre 1450.00 con semilla limpia.

## Uso responsable de IA

Se utilizó Codex para leer los requisitos, reproducir fallas, implementar correcciones, escribir pruebas adicionales, ejecutar GraphQL y Playwright, registrar evidencias y redactar este README. Durante la revisión se ajustó el contador para que pulsar Actualizar sin una cuenta seleccionada no invalide una carga de cuentas pendiente. También se agregó el rechazo de Decimal no finito al revisar la validación monetaria. No se atribuyen estas verificaciones automatizadas a la estudiante.

Las invariantes se comprobaron con pytest, respuestas reales del servidor y comparaciones del DOM antes y después de respuestas antiguas. La estudiante debe revisar el diff, ejecutar personalmente el proyecto, repetir la prueba asíncrona, comprender el alcance del bloqueo y de los permisos, y poder explicar por qué Decimal y la idempotencia preservan las reglas. El acceso público al repositorio ya se verificó sin autenticación; la estudiante debe enviar el enlace y el identificador del último commit de main al docente por el medio indicado. Ese envío no se ha realizado desde Codex.

## Verificación de entrega y estado de publicación

Se extrajo el commit a una carpeta temporal limpia, se creó otro entorno virtual y se instalaron únicamente las dependencias de `requirements.txt`. Resultado: **15 passed, 1 warning**. [Salida de copia limpia](evidencias/pytest-copia-limpia.txt). Las rutas `/`, `/graphql`, `/health` y los recursos estáticos respondieron HTTP 200: [registro HTTP](evidencias/http-final.txt).

Se revisó el diff, se comprobó la sintaxis JavaScript con `node --check`, se verificó que los 22 archivos originales existen y que `tests/test_visible.py` coincide con el commit original. `.gitignore` excluye el entorno virtual, cachés, variables de ambiente, llaves privadas y temporales del editor. La búsqueda de patrones de credenciales reales en los archivos de texto versionados no encontró coincidencias; los tokens de demostración son los originales del examen.

La primera repetición adicional del navegador encontró el saldo aumentado por el doble envío anterior; se reinició el servidor y se ejecutó nuevamente contra datos limpios. Esta distinción es necesaria para reproducir la evidencia y no implica cambiar la semilla.

**Publicación completada:** [Venus-Semino/ProyectoU3-backend](https://github.com/Venus-Semino/ProyectoU3-backend) es público y su rama principal es `main`. Se publicaron todos los commits y evidencias, y se verificó el acceso sin autenticación con respuesta HTTP 200.

El commit de entrega validado `1a1c01fa0295fa3dbbbd4bd7d7846deb0ad12df5` coincidió entre el repositorio local y el remoto al publicarlo. La actualización documental final de este README se entrega en un commit posterior sobre main; conserva el código, las pruebas y las evidencias de ese commit validado. El identificador vigente puede consultarse en el [historial de main](https://github.com/Venus-Semino/ProyectoU3-backend/commits/main).

origin apunta al repositorio de Venus-Semino y upstream conserva el del profesor con push deshabilitado. La publicación se realizó sin force push y sin enviar cambios al repositorio del profesor.
