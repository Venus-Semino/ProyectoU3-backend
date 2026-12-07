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

Entorno: Arch Linux, Python 3.14.10. Las dependencias se instalaron en .venv; no se realizaron instalaciones globales. GitHub CLI no estaba instalado; una copia temporal en /tmp confirmó que no existe sesión autenticada. origin apunta al repositorio solicitado y upstream conserva el del profesor, con push deshabilitado. Publicación pendiente de autenticación de Venus-Semino.
