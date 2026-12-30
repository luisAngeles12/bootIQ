# Replay de BootIQ en mercado real (Binance) — 2026-12-30

Estado: REAL_MARKET_REPLAY_BUILT / NO_CONFIGURATION_PASSED. Solo datos públicos: sin cuenta, sin claves y sin órdenes. Protocolo escrito antes de los resultados: `PROTOCOLO_MERCADO_REAL_20261230.md`.

## Conclusión

Ninguna configuración del bot original ni del modelo gana dinero después de costes en TRAIN y VALIDACIÓN. FINAL (septiembre a noviembre de 2026) **no se abrió** y sigue disponible como evaluación limpia para una idea futura.

## Datos

11,376,000 velas M1 de futuros USDT-M, 20 pares, noviembre de 2025 a noviembre de 2026; 260 archivos con SHA-256 correcto, sin huecos ni velas inválidas.

## Bot original (181 velas, código sin modificar)

Señales sin memoria: el Cerebro bloqueó todas, así que se mide el retorno de las candidatas y de la ganadora del ranking. Unidad: puntos básicos por operación (pb; 1 pb = 0.01%). Neto = tras 10 pb de comisión de ida y vuelta.

Ganadora del ranking:

| Marco | Salida (velas) | TRAIN bruto / neto | n | VALID bruto / neto | n |
|---|---:|---:|---:|---:|---:|
| 1 min | 1 | -0.00 / -10.00 | 2838 | -0.26 / -10.26 | 2168 |
| 1 min | 3 | +0.54 / -9.46 | 2838 | +0.16 / -9.84 | 2168 |
| 1 min | 12 | -0.27 / -10.27 | 2838 | +0.46 / -9.54 | 2168 |
| 5 min | 1 | -2.58 / -12.58 | 1670 | -1.03 / -11.03 | 1322 |
| 5 min | 3 | -0.31 / -10.31 | 1670 | -2.20 / -12.20 | 1322 |
| 5 min | 12 | -0.35 / -10.35 | 1670 | +3.13 / -6.87 | 1322 |
| 15 min | 1 | +4.76 / -5.24 | 1559 | -0.65 / -10.65 | 943 |
| 15 min | 3 | +1.15 / -8.85 | 1559 | -0.41 / -10.41 | 943 |
| 15 min | 12 | +4.01 / -5.99 | 1559 | +0.42 / -9.58 | 943 |
| 60 min | 1 | -1.22 / -11.22 | 1251 | -0.57 / -10.57 | 787 |
| 60 min | 3 | +7.26 / -2.74 | 1251 | -0.67 / -10.67 | 787 |
| 60 min | 12 | -1.74 / -11.74 | 1251 | +16.62 / +6.62 | 787 |

La única fila con neto positivo en VALIDACIÓN (60 min, 12 velas) perdió en TRAIN y su t es 0.3.

Configuraciones que pasan la regla de avance: **0 de 144** (4 marcos, 3 salidas, 12 grupos: todas, ganadora y 10 estrategias).

## Modelo con precio, volumen y flujo comprador

26 variables. TRAIN con predicción cruzada por meses. Se muestran las operaciones con retorno previsto mayor que el coste.

| Marco | Salida | TRAIN bruto / neto | VALID bruto / neto | n VALID |
|---|---|---:|---:|---:|
| 15 min | 15 min | +3.54 / −6.46 | +4.03 / −5.97 | 3,010 |
| 15 min | 1 h | +4.60 / −5.40 | +1.90 / −8.10 | 24,114 |
| 15 min | 6 h | +0.77 / −9.23 | +2.77 / −7.23 | 164,077 |
| 60 min | 1 h | +1.97 / −8.03 | −0.50 / −10.50 | 12,809 |
| 60 min | 4 h | +5.86 / −4.14 | −0.33 / −10.33 | 39,174 |
| 60 min | 24 h | +28.80 / +18.80 | +1.51 / −8.49 | 52,408 |

La variante que opera solo el 5% de previsiones más fuertes tampoco pasó en ningún caso.

En 15 min el retorno bruto es positivo en ambos tramos. Es un indicio débil, no demostrado, y menor que la comisión. El +18.80 de 24 h en TRAIN no se repitió: es el tipo de resultado que habría engañado sin VALIDACIÓN.

## Qué cambia frente a OTC

- No hay un pago fijo que exija 54.05% de acierto, pero hay comisión en cada operación, y el movimiento típico en marcos cortos es pequeño frente a ella.
- El porcentaje de acierto deja de ser la meta: importa el retorno neto. Por eso no se persigue aquí el 60%.

## Límites

- Pares elegidos por ser grandes hoy (sesgo de supervivencia). No incluye deslizamiento ni financiación, que empeorarían los resultados.
- Con salidas largas las operaciones se solapan entre días y los valores t son algo optimistas.
- Los retornos brutos de grupos pequeños son muy ruidosos; no deben leerse por separado.
- El bot se probó con sus parámetros de velas de 1 minuto; no se reajustó por marco. En los marcos de 15, 5 y 1 minutos se muestrearon rondas (`lote_binance.py`).

## Pruebas

5 pruebas nuevas aprobadas: entrada en la apertura siguiente, huecos sin retorno, coste, agrupación por día y control positivo.

## Decisión

No promover nada ni operar. Bajar la frecuencia y el coste pesa más que añadir indicadores: una línea futura razonable son marcos de 4 h a 1 día con años de historia, fijando su protocolo antes de mirar y reservando FINAL.
