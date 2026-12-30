# Trayectoria causal previa y confluencia estructural — 2026-12-30

DEVELOPMENT_HYPOTHESES_REJECTED. Datos ya consumidos; evaluación independiente sellada, inventario global no certificado; no operaciones ni aprendizaje.

## Ronda 1: contraste emparejado

Código congelado 90f877c, pruebas 18d8963 antes del replay. En las tres capturas conocidas se verificaron los digests de los manifiestos, segmentos, pares de caché y orden de procesamiento. Se reconstruyeron los 60 segundos de la última vela anterior usando únicamente actualizaciones con secuencia y normalización estrictamente anteriores a la recepción de entrada. Se exigió igualdad OHLC con el contexto previo verificado. Sin rellenar huecos. La comparación primaria es signo de cierre menos cierre del segundo 29 (últimos 30s) frente al signo del cuerpo completo, en las mismas ventanas no nulas. Etiqueta proxy +100 ms ya congelada; no liquidación real. La confluencia secundaria exige coincidencia direccional y veto de todas las simultáneas disponibles. No se optimizaron cortes.

| Sesión | Ventanas | Trayectoria verificada | Pareadas | Cuerpo | Últimos 30s | Acuerdo único |
|---|---:|---:|---:|---:|---:|---:|
| f15 | 1046 | 1021 | 990 | 505 | 504 | 2/6 |
| cc024 | 1046 | 1039 | 1008 | 509 | 501 | 3/7 |
| b5b7 | 1075 | 1031 | 1004 | 487 | 504 | 3/7 |
| Total | 3167 | 3091 | 3002 | 1501 (50.00%) | 1509 (50.27%) | 8/20 (40.00%) |

89 ventanas de dirección nula excluidas del contraste emparejado, 36 resultados FLAT conservados en el denominador. 333 aciertos exclusivos de trayectoria frente a 325 exclusivos de cuerpo. Diferencia +0.27 pp, no estable por sesión; no inferencia IID por solapamientos y datos consumidos. Coincidencia direccional bruta 2337, tras veto 20 (0.63% cobertura), cero bloques completos por sesión. No promover.

## Ronda 2: confluencia con estructura

Código congelado 6b11add, pruebas b8642c7 antes del replay. Primario: aceptación/rechazo estructural; robustez: pivotes internos. No se modifica la selección original ni se rehabilitan candidatos simultáneos: el filtro se aplica después del veto original y recepción estricta. Contraste de cuerpo completo y cola, sin selección de subgrupos retrospectiva. Se reproduce exactamente la referencia previa de ambos detectores.

| Modelo | Variante | Aciertos/candidatos | Tasa | Cobertura | Bloques >=12/completos | PnL hipotético .75 |
|---|---|---:|---:|---:|---:|---:|
| Estructura | Base | 121/226 | 53.54% | 7.14% | 2/10 | -14.25 |
| Estructura | Cuerpo | 99/184 | 53.80% | 5.81% | 2/7 | -10.75 |
| Estructura | Últimos 30s | 85/161 | 52.80% | 5.08% | 1/6 | -12.25 |
| Estructura | Ambos | 82/150 | 54.67% | 4.74% | 1/6 | -6.50 |
| Pivotes | Base/cuerpo | 121/256 | 47.27% | 8.08% | 3/12 | -44.25 |
| Pivotes | Últimos 30s/ambos | 98/206 | 47.57% | 6.50% | 2/9 | -34.50 |

Sin confirmación de cola: estructura 36/65, pivotes 23/50. No invertir ni rescatar este grupo. Los bloques se cuentan separadamente por captura, sin juntar remanentes. Cobertura = candidatos/3167 ventanas, no minutos de mercado. Ambas rondas rechazan la hipótesis en las condiciones examinadas; no descartan otras características intravela. No hay evidencia que justifique cambiar la estrategia oficial.

## Pruebas y decisión

208 pruebas focalizadas locales aprobadas incluidas 12 nuevas. Descubrimiento completo de la copia parcial: un módulo existente no importa por falta de config privado; no se inventó config ni se afirma CI integral. Siguiente etapa requiere datos de desarrollo adicionales con procedencia verificada, y separar prospectivamente datos de investigación de una evaluación final. Repetir filtros sobre las mismas tres capturas no aumenta la independencia. Mantener evaluación reservada y sin órdenes.

SHA-256 de las salidas:
50ac5dd458c09ec117fc40ea31beed78d81ee2e2b156ddaebe58a2e7162fa314  resultado_trayectoria_preentrada_v1.json
bbfa652ab8bb7583e2c18042cc588b156ce5d840e486cb8b942fb080fb189f01  resultado_confluencia_trayectoria_v1.json
da9c9d1f1adfb7515d4884f13fe59a6ad1dddcd63fd05524d5df7ac6c5038f04  resultado_confluencia_trayectoria_v1_compacto.json
