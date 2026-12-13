# Reconciliacion intravela PRACTICE - 2026-12-13

Sesion: `pilot_01b87f677eff4265993ddc5ca84ef322`.

Se implemento `reconciliar_resultados_intravela_v2.py` para reconstruir velas de un minuto a partir de las actualizaciones selladas y evaluar posteriormente BASE, MECHA V1 y MECHA V2 sobre cierres observados.

El cierre de cada vela intramina se reconstruye con el ultimo `value` observado; no es liquidacion broker ni settlement binario. No se modelaron fills, payout, comisiones ni ejecucion.

## Resultado

| Detector | WIN | LOSS | FLAT | WR |
|---|---:|---:|---:|---:|
| BASE | 0 | 0 | 0 | N/D |
| MECHA V1 | 0 | 0 | 0 | N/D |
| MECHA V2 | 0 | 0 | 0 | N/D |

La ventana sellada de 900 segundos no produjo ninguna señal para los tres detectores bajo las reglas causales actuales. Por ello no existe evidencia economica intravela y no debe ampliarse cobertura de este piloto como si hubiera validacion positiva.

## Prueba

- Dos pruebas focalizadas de reconstruccion y resumen.
- Pruebas de integridad y sintaxis adicionales aprobadas.
- La captura permanece autorizada solamente para desarrollo, no para trades ni aprendizaje.
