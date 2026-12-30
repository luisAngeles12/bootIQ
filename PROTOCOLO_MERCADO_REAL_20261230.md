# Protocolo: replay de BootIQ en mercado real — 2026-12-30

Escrito antes de calcular ningún resultado. No habilita órdenes en ninguna plataforma.

## Datos
Futuros USDT-M de Binance, velas M1 públicas con SHA-256 verificado, 20 pares fijados de antemano, noviembre de 2025 a noviembre de 2026. Sesgo conocido: se eligieron pares que hoy siguen siendo grandes.

## Partición
- TRAIN: noviembre de 2025 a abril de 2026.
- VALIDACIÓN: mayo a agosto de 2026.
- FINAL: septiembre a noviembre de 2026. Se abre una sola vez y solo para lo que pase VALIDACIÓN.

## Medida
En un mercado real no hay pago fijo: ganar el 60% de las veces puede perder dinero y ganar el 45% puede ser rentable. La medida principal es el **retorno neto medio por operación**, en puntos básicos (pb; 1 pb = 0.01%). El acierto se informa como dato secundario.

- Entrada: apertura de la vela siguiente a la señal. Salida: apertura tras el horizonte. Sin apalancamiento.
- Coste de ida y vuelta: 10 pb (taker, 0.05% por lado). Se informa también 4 pb (maker, 0.02% por lado), optimista porque supone ejecución garantizada. No incluye deslizamiento ni financiación.
- Incertidumbre: error estándar agrupado por día, porque los pares se mueven juntos.

## Pruebas
1. **Bot original** (181 velas, código sin modificar) en marcos de 1, 5, 15 y 60 minutos, con salidas a 1, 3 y 12 velas.
2. **Modelo** de árboles con precio, volumen y flujo comprador, en marcos de 15 y 60 minutos.

## Regla de avance
Pasa a FINAL solo lo que, en TRAIN y en VALIDACIÓN, tenga retorno neto positivo a 10 pb y, en VALIDACIÓN, t ≥ 2 con al menos 430 operaciones. En el modelo, TRAIN se juzga con predicción cruzada por meses. Si nada pasa, FINAL queda sin abrir.
