# Censo de características causales previas a la entrada — 2026-12-29

Estado: NO_MARGINAL_DIRECTIONAL_ADVANTAGE_ESTABLISHED. Desarrollo previamente consumido, evaluación independiente sellada, sin autorización operativa ni aprendizaje. Inventario global no certificado.

## Diseño

Registrado en 8dd4dc8 antes del replay. Se extraen seis ejes de las 24 velas cerradas (20 previas, cuatro recientes); no se usan velas objetivo para generar características. Deriva previa, deriva reciente, cuerpo final cerrado, posición contraria a la mitad del rango previo, desequilibrio de mechas y reversión después de tres movimientos consecutivos. Valores -1, 0, +1; cero significa no asignación, no descarte retrospectivo. Cada eje se cuenta por separado, incluyendo empates y no verificados en el denominador de asignaciones. Se conservan además las tablas de régimen previo, ubicación y rango relativo, sin combinaciones ni búsqueda de filtros. No es una política de entrada ni un backtest de operaciones: pueden coincidir activos y ventanas solapadas. No se seleccionarán direcciones opuestas a posteriori.

## Resultados

3 sesiones conocidas, 3091 ventanas de recepción estricta, 76 excluidas por contexto de recepción no idéntico. Histórico de 77 fuentes verificadas, 251232 ventanas consecutivas, 13404 filas solapadas excluidas de ambos archivos. Los cinco activos originales tienen 10784 ventanas históricas. Intravela es proxy de cotización observada con presupuesto 100 ms; M1 es proxy apertura/cierre. No mezclar resultados.

| Eje | Intravela (aciertos/asignadas) | Histórico completo | Cinco activos históricos |
|---|---:|---:|---:|
| Deriva anterior | 1512/3081 (49.07%) | 124642/250844 (49.69%) | 5314/10743 (49.46%) |
| Deriva reciente | 1499/3071 (48.81%) | 123998/250370 (49.53%) | 5217/10686 (48.82%) |
| Cuerpo último | 1539/3061 (50.28%) | 123575/249473 (49.53%) | 5031/10590 (47.51%) |
| Ubicación contraria al medio del rango | 1117/2239 (49.89%) | 90382/182025 (49.65%) | 3949/7957 (49.63%) |
| Desequilibrio de mechas | 1459/2998 (48.67%) | 122902/246855 (49.79%) | 5132/10394 (49.37%) |
| Reversión tras tres movimientos | 207/403 (51.36%) | 14974/30325 (49.38%) | 560/1196 (46.82%) |

La última fila fue 60/130, 78/145, 69/128 respectivamente en las tres sesiones; no es estable. Los signos y bandas se fijaron de antemano solo para descripción; no se planteó una estrategia de negociación. En las ventanas intravela, movimiento ascendente 1534, descendente 1519 y empate 38. En los cinco activos M1, ascendente 5295, descendente 5295 y empate 194.

Censo de régimen calculado sobre las primeras 20 velas, antes de las cuatro últimas: RANGO 1904, MIXTO 1103, tendencias 84 (2.72% de 3091). En M1, RANGO 151790, MIXTO 90608, tendencias 8205, caótico 613 y sucio 16. Así, no es razonable interpretar estas capturas como evidencia suficiente sobre todos los regímenes, especialmente tendencias. La desproporción es del clasificador descriptivo actual, no una afirmación sobre el mercado general.

## Decisión

Ningún eje marginal demuestra una ventaja estable cercana al 60%. No se rescatan subgrupos ni se invierte una dirección tras el resultado. No implica que toda interacción sea inútil; tampoco autoriza buscar combinaciones retrospectivamente hasta obtener un porcentaje favorable. Mantener estrategia y protocolo congelados. Para avanzar hacia una validación realmente independiente, resolver la certificación pendiente del inventario y estabilizar la separación temporal de datos; cualquier nueva hipótesis tendrá que fijarse antes de contrastar datos nuevos.

130 pruebas focalizadas locales aprobadas (10 nuevas). CI integral no ejecutado localmente por copia parcial y configuración privada ausente. Se consultan ejecuciones de GitHub Actions por commit, no se atribuye aprobación global sin comprobar su conclusión.

Salidas originales (SHA-256):
- intravela: 6a57a0a15dc5eaa5af9ff80a797bbefb251af59d1cc4379e7f75ad9f71bce859
- M1: c6ff36ee669695b0172e9541b62c165c823192c4a6dd851c4d9c52e4af78fa38

Las versiones compactas JSON publicadas contienen los mismos objetos sin indentación.
e9f72ffd851f9aab72316fad44d253ab8be874ea37ab41a34081db889bce651b  resultado_caracteristicas_preentrada_intravela_compacto.json
4c4e70db5212a44af2650c2e4f80d3c2f5be839b967ce3c8a9cded43f31bd6d6  resultado_caracteristicas_preentrada_m1_compacto.json
