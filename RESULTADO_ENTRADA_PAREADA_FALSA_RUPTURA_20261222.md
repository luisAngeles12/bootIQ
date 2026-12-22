# Entrada pareada y distribución geométrica — 2026-12-22

Investigación de desarrollo exclusivamente; no autoriza operación, aprendizaje o cambio de umbral.

Se volvieron a verificar los segmentos completos y las señales únicas del informe de recepción anterior, reconstruyendo el mismo contexto de 24 M1 y la misma etiqueta a 100 ms. No se modifica el conjunto de candidatos. Para cada candidato se usa el mismo cierre reconstruido y tres referencias: apertura OHLC, primera observación de entrada, primera cotización posterior a normalización +100 ms. Sin sustituir resultados no verificados. No son ejecuciones ni liquidaciones de broker.

## Fuentes

- previous: manifiesto `f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c`, informe pareado SHA256 `e8546bde5a793369fc8042cee907b49aefaa78e458d4fd117e5d8df7deeaa560`.
- recent: manifiesto `3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4`, informe pareado SHA256 `398c2bed7bf35695302aa2bac3f8c3920e060ece2516266ab31dc19d74547a67`.
- latest: manifiesto `80b7100a9ed9a76e20c1e2c9094f0c801079580a3a0f7a505782a92c64d70a2a`, informe pareado SHA256 `4509e6cb343468787cd1491676b958866dfd2cdd284d6b431771e50536eb62e9`.

## Comparación por sesión: MIXTO con contexto previo idéntico

| Sesión | N | Apertura | Primera observación | +100 ms | Mejoran a +100 ms | Empeoran a +100 ms |
|---|---:|---:|---:|---:|---:|---:|
| previous | 26 | 15 | 16 | 16 | 1 | 0 |
| recent | 12 | 9 | 9 | 9 | 0 | 0 |
| latest | 15 | 10 | 10 | 11 | 1 | 0 |
| Total | 53 | 34 | 35 | 36 | 2 | 0 |

Apertura 64.15%, primera observación 66.04%, +100 ms 67.92%. Diferencia neta apertura a +100 ms: 3.77 puntos porcentuales. Retorno hipotético a payout 0.75: apertura 6.50, primera observación 8.25, +100 ms 10.00 unidades. La referencia de entrada por sí sola no demuestra explicación causal de la diferencia con la muestra histórica.

Matriz de transiciones apertura a +100 ms (MIXTO, contexto previo):

| Apertura / Referencia | MATCH | MISMATCH | FLAT | UNVERIFIED |
|---|---:|---:|---:|---:|
| DIRECTIONAL_MATCH | 34 | 0 | 0 | 0 |
| DIRECTIONAL_MISMATCH | 0 | 17 | 0 | 0 |
| FLAT | 2 | 0 | 0 | 0 |
| UNVERIFIED | 0 | 0 | 0 | 0 |

## Geometría sin selección de umbrales

Se usaron los cuatro descriptores preexistentes, medidos en unidades del rango mediano de las 22 velas previas al barrido/confirmación. Se reconstruyeron las cuatro fuentes históricas explícitas, excluyendo solapamientos y minutos con colisión antes de separar los regímenes. No se usó ninguna etiqueta para seleccionar ni calcular las distribuciones.

| Universo | Régimen | N | Barrido | Espacio al nivel contrario | Distancia al nivel barrido | Recuperación |
|---|---|---:|---:|---:|---:|---:|
| LIVE_STRICT | MIXTO | 53 | 0.321 | 5.684 | 0.585 | 0.564 |
| LIVE_STRICT | RANGO | 67 | 0.366 | 3.625 | 0.542 | 0.615 |
| ALL | MIXTO | 2220 | 0.344 | 5.529 | 0.451 | 0.488 |
| ALL | RANGO | 2211 | 0.312 | 3.608 | 0.606 | 0.571 |
| EXISTING_FIVE | MIXTO | 278 | 0.318 | 5.484 | 0.471 | 0.457 |
| EXISTING_FIVE | RANGO | 327 | 0.263 | 3.556 | 0.647 | 0.545 |

Valores medianos descriptivos; el JSON local conserva los cuartiles. Diferencias entre épocas y fuentes no equivalen a un filtro validado. La comparación histórica M1 MIXTO en los cinco activos fue 127/278 (45.68%) y las capturas tienen una muestra pequeña y consumida. No queda una validación independiente suficiente; no promover.

24/24 pruebas locales (cinco nuevas pareadas, tres nuevas de distribución, dieciséis regresiones anteriores).

Próximo paso: evaluar hipótesis congeladas en datos prospectivos sin reutilizar estos resultados como confirmación. Antes de cualquier operación, resolver la frontera global no certificada y la cobertura de 20 candidatos por bloque conforme al protocolo original.
