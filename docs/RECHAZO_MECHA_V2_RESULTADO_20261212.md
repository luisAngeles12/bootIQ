# Rechazo de soporte y resistencia V2 - 2026-12-12

Estado: NO_CANDIDATE. Hipotesis experimental separada de V1 y sin autorizacion operativa.

Se implemento `estrategia_rechazo_mecha_v2.py` como una version mas selectiva que conserva la secuencia confirmada por V1 y exige evidencias OHLC adicionales:

- calidad de zona previa mediante contactos cercanos al soporte o resistencia;
- penetracion incompatible con un barrido superficial;
- mecha de rechazo dominante frente al cuerpo opuesto;
- recuperacion que cruza el punto medio del rango previo;
- confirmacion que conserva la zona rechazada.

Estas reglas son inferencias descriptivas del OHLC. No se afirma que absorcion sea directamente observable ni se utiliza intravela para generar las senales.

Se creo `comparar_rechazo_mecha_v2.py` para comparar BASE, MECHA_V1 y MECHA_V2 sobre los dos conjuntos consumidos. `estrategia_rechazo_mecha_v1.py` permanece intacta como referencia. El proxy usa open/close de la vela siguiente contigua, FLAT neutral, payouts 83%/75%, sin fill ni independencia certificada.

| Conjunto | BASE WIN/LOSS/FLAT | V1 WIN/LOSS/FLAT | V2 WIN/LOSS/FLAT | PnL V2 83/75 |
|---|---|---|---|---|
| Investigacion | 524/546/18 | 301/297/6 | 1/2/0 | -1.17/-1.25 |
| Desarrollo V1 | 201/217/7 | 121/116/4 | 3/1/0 | 1.49/1.25 |
| Combinado | 725/763/25 | 422/413/10 | 4/3/0 | 0.32/0.00 |

V2 obtiene WR binario combinado de 57.14% y PnL positivo solo al 83% por 0.32 unidades. La muestra combinada contiene solamente siete senales; los resultados son contradictorios entre conjuntos (V2 pierde 1/2 en investigacion y gana 3/1 en desarrollo). No supera el umbral estadistico ni economico para promocion, no hay 200 resultados no simultaneos y no existe independencia ni ejecucion broker.

Pruebas locales: trece pruebas V1/V2 aprobadas. El comparador completo ejecuta BASE, V1 y V2 sobre 71,070 velas locales distribuidas en diez activos/archivos. La cobertura V2 fue extremadamente baja: tres senales en investigacion y cuatro en desarrollo.

La hipotesis V2 queda conservada exclusivamente en modo sombra. No cambia vetos SUCIO/CAOTICO, TOP20, MAX_OPERACIONES_ABIERTAS, expiraciones, protecciones temporales, memoria productiva ni codigo operativo.

## Evidencia intravela disponible

Se dispone de capturas desarrollo selladas y cinco activos en registros V2. Una captura completa de disponibilidad contiene 4792 registros, 295 timeSync y 4497 eventos de velas, sin duplicados ni timestamps fuera de orden segun su anotacion. No representa captura conectada C8 prolongada ni prueba predictiva.

Las capturas no contienen volumen distinto de cero en las velas de un segundo disponibles. Por ello no existe evidencia local suficiente para inferir presion compradora/vendedora u absorcion. Bid/ask permiten estudiar spread y precio observado, pero no eliminan los problemas de latencia, ejecucion ni payout.

## Captura PRACTICE C8 prolongada realizada

Sesion: `pilot_01b87f677eff4265993ddc5ca84ef322`.

- Duracion observada: 900.1101232 segundos.
- Estados sellados: PRACTICE, sin trades y sin learning.
- Balance inicial/final: 8398.5 / 8398.5.
- Registros escritos: 14602.
- Eventos de velas: 13714.
- TimeSync: 888.
- Sin duplicados ni timestamps fuera de orden segun la anotacion.
- Segmentos: 2 comprimidos; 19488657 bytes almacenados contra 1515016 bytes comprimidos.
- Cobertura por activo: AUDUSD 2039, EURUSD 2969, GBPUSD 2386, USDINR 3030, USDJPY 3290.
- Span recibido: 899.593 segundos.
- Intervalo mediano global: 0.016 segundos; p95: 0.204; p99: 0.360; maximo: 4.875.
- Pausas simultaneas superiores a 5 segundos: 0.
- La auditoria de relojes no establece latencia absoluta ni sincronizacion verificada.
- El volumen de velas de un segundo continuo siendo cero en todos los activos.

Esta captura demuestra disponibilidad y continuidad observada durante 15 minutos. No demuestra rentabilidad, fills, latencia de ejecucion, payout realizado ni ventaja predictiva. No autoriza operaciones ni aprendizaje.

## Reconciliacion con cierres posteriores

Se agrego `reconciliar_resultados_intravela_v2.py` para reconstruir velas de un minuto dentro de la captura sellada y medir cierres posteriores de forma offline.

Para la sesion `pilot_01b87f677eff4265993ddc5ca84ef322`, BASE, MECHA V1 y MECHA V2 produjeron cero senales. No hay resultados binarios ni PnL observables en esta ventana. Esto demuestra ausencia de cobertura bajo las reglas actuales, no ausencia de ventaja ni desventaja.
