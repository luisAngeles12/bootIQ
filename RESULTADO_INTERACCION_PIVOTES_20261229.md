# Interacción con pivotes internos — 2026-12-29

Estado: DEVELOPMENT_HYPOTHESIS_REJECTED. Solo datos consumidos; evaluación independiente sellada, inventario global no certificado, sin autorización de operaciones/aprendizaje. Sin cambio de bot.py ni regla congelada previa.

## Diseño fijado antes de replay

Código registrado en ce796fb y pruebas en 00a9534. Pivotes internos estrictos de tres barras, confirmados enteramente dentro de 22 velas cerradas anteriores. Se elige el soporte confirmado más próximo por debajo y resistencia confirmada más próxima por encima del último cierre anterior. La penúltima vela debe tocar exactamente un lado; la vela final no debe tocar el lado opuesto. Rechazo: cierre final estrictamente dentro de la banda, extensión y cuerpo en dirección de recuperación. Continuación: ambos cierres estrictamente fuera por el mismo lado, extensión y cuerpo a favor. Igualdad final en el nivel abstiene. Régimen anterior RANGO/MIXTO/TENDENCIA_ALCISTA/TENDENCIA_BAJISTA. Veto de colisiones entre clases antes de recepción, contexto de recepción estricto y proxy +100 ms. Parámetros no ajustados después del resultado.

## Intravela

| Sesión | Candidatos | Aciertos | Tasa | Cobertura | PnL hipotético .75 | Bloques >=12 / completos |
|---|---:|---:|---:|---:|---:|---:|
| f15d | 82 | 40 | 48.78% | 7.84% | -12.00 | 1/4 |
| cc024 | 90 | 38 | 42.22% | 8.60% | -23.50 | 1/4 |
| b5b7 | 84 | 43 | 51.19% | 7.81% | -8.75 | 1/4 |
| Total | 256 | 121 | 47.27% | 8.08% | -44.25 | 3/12 |

3167 ventanas de tres capturas previamente consumidas. 761 candidatos brutos antes de colisión/recepción. La cobertura supera el 5% en las tres sesiones (referencia congelada: 53/3167, 1.67%, 36 aciertos). Pero no hay ventaja direccional suficiente. Rechazo: 50/99 (50.51%), continuación: 71/157 (45.22%), sin rescatar clases después del contraste.

## Histórico M1

77 fuentes consumidas, 13404 filas solapadas excluidas. 251232 ventanas, 62365 candidatos brutos; por la colisión global entre muchos activos, 1341 candidatos únicos (0.53% cobertura): 657/1341 (48.99%), -191.25 unidades hipotéticas, 15/67 bloques completos con >=12. En los cinco activos originales, 10784 ventanas, 2526 candidatos (23.42% cobertura), 1217/2526 (48.18%), -396.25 unidades, 24/126 bloques. Rechazo 646/1332 (48.50%); continuación 571/1194 (47.82%). Los scopes aplican el veto de colisiones de forma separada; no se suman resultados ni se usa el scope favorable para promoción. M1 usa apertura/cierre y no equivale a entrada/liquidación intravela.

## Decisión

Rechazar la hipótesis completa. La mayor frecuencia por sí sola no justifica cambiar la estrategia. La referencia congelada también sigue sin satisfacer cobertura ni estabilidad. No ajustar niveles, activos o subgrupos retrospectivamente. Siguiente línea: verificar el aporte incremental de información causal de trayectoria intravela frente a geometría de velas cerradas, con controles prefijados, sin seleccionar por porcentaje aparente ni abrir evaluación independiente. No ejecutar órdenes.

196 pruebas focalizadas locales aprobadas (8 nuevas). No se ejecuta CI integral en la copia parcial, ni se atribuye rentabilidad real a aciertos de proxy.
1c67c059283ba0054571269cfa0e229b19d7724fe734c4cce5823e4cccc19795  resultado_interaccion_pivotes_intravela.json
c8286b1e8adf7cf62bd0571b273f9c335f62a7209987759d3a1e2009669125af  resultado_interaccion_pivotes_m1.json
e61d9aa75a010e58aae7a7359656d5b61210fe02ad24eb4810d005fed84f57d3  resultado_interaccion_pivotes_m1_compacto.json
