# Conciliación de bloqueos de captura — 2026-12-29

El diagnóstico local recibido coincide con el SHA256 del inventario y sus
15 incidencias objetivo. Reconciliación realizada sin acceso a los ficheros
originales en el ejecutor remoto.

| Grupo | Capturas |
|---|---:|
| Prefijo conocido reverificado, sin archivos extra | 8 |
| Prefijo conocido reverificado, con segmento extra | 2 |
| Prefijo vacío, sin archivos extra | 1 |
| Prefijo vacío, con segmento extra | 2 |
| Captura huérfana sin manifiesto | 1 |
| Historial CSV con fecha ambigua | 1 |

Los diez prefijos suman 214590 registros según la verificación local.
Cuatro archivos de segmento fuera de manifiesto suman 23986623 bytes;
la captura huérfana contiene otro segmento no verificado. No se reconstruyen
manifiestos, no se promueven sufijos y no se supone que una captura sin extra
sea completa. El historial contiene 642 filas, 580 celdas fecha con zona
ambigua y 186 celdas temporales válidas. No se infiere zona ni se corrige el CSV.

Los otros 50 artefactos pendientes incluyen 41 JSON y 9 de formatos distintos.
El inspector adicional examina referencias de los 41 JSON y observa los
timestamps de segmentos extra, previa comparación con el diagnóstico anterior.
Los otros formatos se mantienen en revisión; los límites observados de
segmentos no sellados no certificarán por sí solos un límite global. No se
exportan filas, precios ni resultados, solo metadatos.

Regresión local: 43/43 pruebas de los cinco módulos de revisión y conciliación.
Las fixtures sintéticas prueban comportamiento del código, no acierto
direccional. No hubo operaciones, cambios de estrategia ni evaluación
independiente. Persisten 192 incidencias de inventario; 0 cerradas y sin
autorización de órdenes ni aprendizaje.

Comando local (requiere los ficheros originales):
`python inspeccionar_restos_inventario_v1.py inventario_revision_20261222.json revision_bloqueos_v1.json --root . --output revision_restos_v1.json`
