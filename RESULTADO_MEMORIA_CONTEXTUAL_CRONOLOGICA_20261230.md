# Memoria contextual cronológica — 2026-12-30

Estado: DEVELOPMENT_MEMORY_REJECTED; evaluación independiente sellada, no se actualiza memoria oficial ni se autoriza operación. No se modificó bot.py.

## Diseño congelado

Código 6ef5433 y pruebas db3b6d4 antes del replay. Solo los cinco activos de las capturas, cuatro ZIP M1 ya consumidos, 77 fuentes verificadas en los ZIP, 10784 ventanas de los cinco activos; sin nuevos datos independientes. Una sola clave de similitud: régimen previo, deriva anterior, deriva reciente, ubicación respecto al rango y desequilibrio de mechas. División global por minutos distintos 60/20/20, con purga de 24 minutos después de cada corte. Se calcula una memoria de frecuencias en TRAIN exclusivamente, mínimo 50 observaciones por combinación y puntuación direccional (aciertos+1)/(total+2), conservando empates en denominador. Se abstiene si la puntuación no llega a 0.60; veto de todos los candidatos elegibles simultáneos. No se ajusta umbral, tamaño de clave ni activos tras el resultado. Los dos tramos posteriores no son OOS independiente: son datos consumidos antes de este estudio.

## Resultados

48 ventanas purgadas; TRAIN 6470, LATER_1 2133, LATER_2 2133. 102 combinaciones observadas, 33 con soporte >=50, **cero con estimación >=60%**. Se informa el diagnóstico de dirección de mayor frecuencia sin filtro de puntuación, no una regla operativa.

| Tramo | Dirección soportada | Tasa | Elegibles |
|---|---:|---:|---:|
| TRAIN (ajuste) | 2742/5218 | 52.55% | 0 |
| LATER_1 | 863/1738 | 49.65% | 0 |
| LATER_2 | 837/1728 | 48.44% | 0 |
| Intravela f15 | 409/816 | 50.12% | 0 |
| Intravela cc024 | 420/845 | 49.70% | 0 |
| Intravela b5b7 | 405/850 | 47.65% | 0 |

TRAIN último objetivo 15-sep-2026 17:50 UTC. Tramos posteriores empiezan 15-sep 18:15 y 17-sep 07:10 UTC, respectivamente. Se comprobó que las ventanas completas intravela empiezan después del fin de TRAIN. Transferencia descriptiva 1234/2511 (49.14%), sin ajuste intravela. M1 usa apertura/cierre, intravela usa etiqueta de cotización observada +100 ms, no liquidación. Las métricas de dirección soportada incluyen simultáneas y no son operaciones; no usar sus bloques diagnósticos como evidencia de estabilidad. No hay candidatos y no hay bloques operativos. No rescatar celdas de menos de 50 muestras ni recortar el umbral.

## Próximo dato requerido

Las tres capturas completas disponibles siguen siendo consumidas; la cuarta está INCOMPLETE (83338 filas) y no se promueve. Se prepara una captura adicional de desarrollo en carpeta fija data_intravela_cuarentena_v3, usando el colector de cuarentena existente de cuatro horas, modo PRACTICE, sin órdenes, sin abrir evaluación. Comprueba el recibo del v2 conocido, el piso de metadatos y los hashes previos del plan. El colector conserva cualquier intento previo y no lo reinicia. La comprobación de metadatos no certifica independencia; el original debe verificarse antes de cualquier uso. Requiere ejecución en el equipo con config privada y broker; no iniciada aquí. No ejecutar bot.py.

## Verificación

222 pruebas focalizadas locales aprobadas (14 nuevas: 8 memoria, 6 captura). El módulo existente que depende del config privado sigue excluido del descubrimiento focalizado; no se ejecutó CI integral local ni captura real. La versión compacta publicada conserva las métricas agregadas y omite únicamente las listas de bloques del JSON original.

SHA-256:
11a60648fcda1ec3349d6244803e428d14df22f78e882680312b659fdc5bc128  resultado_memoria_contextual_cronologica_v1.json
1284f76b9389842947d2e9d25b1dac4a33c8b98a55a69311703b8cc1a12b3991  resultado_memoria_contextual_cronologica_v1_compacto.json
