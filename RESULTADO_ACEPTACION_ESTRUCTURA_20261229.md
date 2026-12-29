# Auditoría de aceptación estructural y dirección — 2026-12-29

Estado: RESEARCH_HYPOTHESIS_REJECTED / DEVELOPMENT_ONLY. Evaluación independiente sellada; no autoriza operaciones ni aprendizaje. Frontera global sin certificar (192 pendientes formales). No cambia bot.py, estrategia operativa, selector o umbrales oficiales.

## Datos y protocolo

Se verificaron tres capturas completas anteriormente consumidas (f15d, cc024, b5b7), 700556 registros brutos y 3167 ventanas normalizadas, de las cuales 3091 con recepción estricta verificable. La tercera captura cc024 fue recuperada de bootiq_captura_20261220.zip (233533 registros, 24 segmentos verificados; SHA-256 del manifiesto 3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4). Se incorporó antes de examinar su resultado para esta hipótesis. No se accedió a datos independientes. Caché privada separada de características causales y desenlaces con enlace SHA-256; no publicar cotizaciones ni caché.

Regla registrada antes de evaluar: 22 velas anteriores cerradas delimitan rango, dos velas cerradas de ruptura y confirmación; régimen previo RANGO/MIXTO; ruptura desde dentro sin barrido opuesto; segundo cierre fuera por el mismo nivel = continuación, estrictamente dentro = reversión. Igualdad abstiene y colisiones entre clases se vetan antes de validar recepción. Proxy cotización observada a +100 ms, no ejecución real. No se estrechó la regla en función de la sesión favorable.

## Resultados intravela

| Sesión | Aciertos/candidatos | Acierto | PnL hipotético (payout 0.75) | Bloques completos de 20 con >=12 aciertos |
|---|---:|---:|---:|---:|
| f15d | 41/84 | 48.81% | -12.25 | 0/4 |
| cc024 | 34/68 | 50.00% | -8.50 | 0/3 |
| b5b7 | 46/74 | 62.16% | +6.50 | 2/3 |
| Total | 121/226 | 53.54% | -14.25 | 2/10 |

Cobertura 226/3167 = 7.14%. Continuación: 87/165 (52.73%); reversión: 34/61 (55.74%). La referencia congelada de falsa ruptura MIXTO en las mismas capturas: 36/53 (67.92%), cobertura 1.67%, +10 unidades hipotéticas, 1/1 bloques completos por sesión. Es descriptiva, no independiente y no acredita frecuencia ni estabilidad.

## Contraste histórico M1

77 fuentes ya consumidas, 13404 filas solapadas eliminadas, 251232 ventanas. Universo: 1340/2749 (48.74%), -404 unidades hipotéticas. En los cinco activos de las capturas: 601/1230 (48.86%), -178.25; 13/61 bloques completos con >=12 aciertos. Continuación 421/883 (47.68%); reversión 180/347 (51.87%). Referencia congelada en los cinco activos: 127/278 (45.68%). M1 es un proxy distinto al intravela, no una reproducción de ejecución.

## Control de caché y dirección

El replay de caché reprodujo exactamente los resúmenes de la referencia y la hipótesis anterior de tercios en las dos sesiones originales. Incluyendo cc024: tercios 111/224 (49.55%), cobertura 7.07%, -29.75, 2/10 bloques. Se mantiene rechazada.

Control descriptivo para los 53 candidatos congelados: se conserva el número de CALL/PUT dentro de cada combinación sesión-activo y se reasignan direcciones con una distribución condicional exacta. 36 aciertos observados frente a 31.8212 esperados bajo esa reasignación (60.04%, diferencia 4.1788 aciertos). Solo 5 de 15 grupos (27 candidatos) tienen puntuación variable bajo el control. La fracción de cola condicional 0.07909 NO es un p-valor validado: no se ha establecido intercambiabilidad temporal, y la muestra ya fue consumida. No demuestra ventaja causal ni elimina la posibilidad de un sesgo direccional.

## Decisión y verificación

Rechazar aceptación estructural sin rescatar subgrupos a posteriori. Mantener referencia congelada sin autorización operativa. Próximo paso de desarrollo: examinar sistemáticamente contexto y controles direccionales causales sin abrir evaluación independiente; no buscar otra regla por optimización retrospectiva de estos aciertos.

112 pruebas focalizadas locales pasan. La ejecución de descubrimiento completo de esta copia parcial tiene un error de importación en una prueba previa del inventario: falta config.py local (configuración privada); no se simula ni se da por aprobada esa prueba. No equivale a CI completo.

Huellas SHA-256 de salidas originales:
- resultado_aceptacion_estructura_tres.json: dd0bd92cda6ffa53252cb56b32b21249fde2027793536b51abcb0681a6b878c2
- resultado_aceptacion_estructura_m1.json: b5cb44ab3228e0d34b9375476dc9bcb528bd41242b23d948a66eea8c57706c91
- resultado_cache_consistencia.json: e1fc7180df42ead0dcc7796869ad931959866500c168c7b91b6e736aadefda62
- resultado_control_direccion.json: 2c1ade9eec06b35603985b24440534de5d747c67ddc9b53df47d211db7d15dde
