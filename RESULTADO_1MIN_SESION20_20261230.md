# Resultado: opción binaria de 1 minuto en sesiones de 20 — 2026-12-30

> **Actualización:** el examen posterior de diciembre no confirmó esta ventaja. Ver `RESULTADO_DICIEMBRE_1MIN_20261230.md`.

**Hay una ventaja pequeña y medible a 1 minuto en BTC y ETH con precio real de mercado. En OTC y en forex real no se encontró ninguna.** No llega al 60% de forma sostenida, y falta comprobar que IQ Option ofrezca ese contrato con precio real. No se habilitan órdenes ni se cambia ningún componente operativo.

Protocolo fijado antes de medir: `PROTOCOLO_1MIN_SESION20_20261230.md` (commit `538ae6d0`). La exclusión horaria de forex, el código y la selección se fijaron en `b2671b9f`, antes de abrir FINAL. Pago supuesto 85%; equilibrio 54.05%.

## Resumen por mercado
| Mercado | Resultado a 1 minuto | Decisión |
|---|---|---|
| OTC | Modelo 49.9–50.1% (medido antes). Correlación con el mercado real cercana a 0 | Descartar |
| Forex real, 6 pares | 0 de 17 estrategias pasan | Descartar |
| Cripto real, 20 pares | El modelo se confirma en FINAL: 55.88% (n=37,169; límite inferior 54.79%) | Seguir solo con BTC y ETH, en sombra |

## OTC
Se compararon velas OTC con las del mercado real en los mismos minutos: 15 activos, correlación entre −0.04 y 0.06. En cuatro criptomonedas se probó además cualquier desfase de hasta 13 horas, sin encontrar alineación. XRP-OTC cotizaba alrededor de un 10% por encima del precio real. En los datos disponibles el precio OTC no sigue al mercado, así que la información externa no ayuda a predecirlo.

## Forex real
La primera ejecución dio 62% al modelo, y era falso: el 99% de los aciertos de VALIDACIÓN caía entre las 16 y las 19 h de Nueva York, cuando se abre el spread y el precio bid baja y rebota sin movimiento cobrable. Al excluir esa franja, antes de abrir FINAL, nada pasa: la mejor regla (`vela_3sd_contra`) da 52.71% en TRAIN y 53.97% en VALIDACIÓN. FINAL de forex no se abrió. Los datos de HistData terminan el 13 de noviembre de 2026.

## Cripto real
Las estrategias de seguimiento pierden y las contrarias ganan algo: tras un movimiento brusco de un minuto, el precio tiende a devolver una parte.

| Estrategia | TRAIN | VALIDACIÓN | FINAL (límite inferior) | |
|---|---|---|---|---|
| `modelo` (probabilidad ≥ 0.56) | 55.76% | 58.22% | 55.88% (54.79%), n=37,169 | Confirmada |
| `vela_3sd_contra` | 54.57% | 56.65% | 53.82% (52.55%), n=35,505 | No confirmada |

### Lo que se descubrió después de abrir FINAL
- **TRX infla el resultado.** Aporta el 23% de las señales y acierta 60.8% en velas, pero 52–54% con precio al segundo: casi no se mueve y salta entre dos precios. Sin TRX, FINAL baja a 54.54% (límite inferior 53.46%) y no pasaría la regla.
- **BTC y ETH resisten.** Son los pares con el escalón de precio más pequeño, donde ese efecto es despreciable. Elegirlos es una decisión tomada después de ver FINAL, por lo que sus cifras son descriptivas y necesitan datos nuevos.

BTC y ETH, como mucho una operación por minuto:

| Tramo | n | Acierto | Límite inferior | Sesiones de 20 en ganancia | Resultado medio por sesión |
|---|---|---|---|---|---|
| VALIDACIÓN, pago 85% | 4,733 | 58.86% | 57.32% | 68.0% | +1.63 |
| FINAL, pago 85% | 3,746 | 56.75% | 55.26% | 60.8% | +0.91 |
| FINAL, pago 80% | 3,746 | 56.75% | 55.26% | 51.5% | +0.39 |

El resultado se expresa en unidades de la apuesta: +0.91 significa ganar 0.91 apuestas por cada 20 operaciones.

Con precio al segundo (septiembre y octubre), saliendo a los 60 s de la entrada:

| Retraso de entrada | Acierto | Límite inferior |
|---|---|---|
| 0 s | 58.44% | 56.71% |
| 2 s | 57.00% | 55.42% |
| 5 s | 57.19% | 55.47% |
| 10 s | 55.85% | 54.17% |

Hay unas 45 señales al día: una sesión de 20 tarda cerca de 11 horas de media.

## Qué puede esperarse de una sesión de 20
Aun con esta ventaja, unas 4 de cada 10 sesiones no terminan en ganancia. Ninguna sesión aislada demuestra ni descarta nada. Con un pago por debajo de aproximadamente 76% la ventaja observada en FINAL desaparece. No se debe aumentar la apuesta tras una pérdida.

## Qué se construyó
- `sombra_cripto_1min.py`: señales de BTC y ETH en vivo con precios públicos, sesiones de 20, sin broker ni órdenes. Declara muestra insuficiente hasta 430 operaciones.
- `revisar_activos_1min_practice.py`: solo lectura en PRACTICE. Lista los activos abiertos fuera de OTC con su pago y mide si BTC y ETH siguen a Binance. No se ha ejecutado contra el broker, porque aquí no hay credenciales.
- `modelos_experimentales/cripto_1min_v1.joblib`: modelo ajustado solo con TRAIN (scikit-learn 1.10.0).

## Condiciones para pasar a PRACTICE
1. IQ ofrece BTC o ETH a 1 minuto fuera de OTC, con pago de 80% o más y correlación con Binance superior a 0.9.
2. La sombra supera el equilibrio con al menos 430 operaciones nuevas.

En los datos históricos del proyecto todas las criptomonedas de IQ aparecen como OTC, por lo que la primera condición puede no cumplirse.

## Límites
- El precio de liquidación del broker puede diferir del de Binance.
- La ventaja baja entre VALIDACIÓN y FINAL (58.9% a 56.8%) y puede seguir bajando.
- El pago real para estos contratos se desconoce.

## Pruebas
4 pruebas nuevas del evaluador y 6 de la sombra, todas aprobadas. Suite completa: 2,564 pasan, 4 omitidas, 7 fallos en `test_registro_incremental_experimental_v2` y 1 error de recolección en `test_estrategia_geometria_contextual_v2`, todos previos a este trabajo.
