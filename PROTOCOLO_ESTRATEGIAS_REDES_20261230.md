# Protocolo: estrategias publicadas en redes, 1 y 5 minutos — 2026-12-30

Escrito antes de medirlas. No habilita órdenes. Datos, grupos, periodos, pagos y regla de avance: los de `PROTOCOLO_BINARIAS_OTC_20261230.md`, para vencimientos de 1 y 5 minutos en otc, forex, materias, índices y, solo a 5 minutos, cripto.

Cada estrategia se mide tal como se publica y en dirección contraria. Se entra en la vela siguiente a la señal. Los cuadrantes son de 5 velas y empiezan en minutos múltiplos de 5 (a 5 minutos, en múltiplos de 25).

| Estrategia | Regla | Fuente |
|---|---|---|
| mhi_1, mhi_2, mhi_3 | Color minoritario de las 3 últimas velas del cuadrante; entrada en la 1.ª, 2.ª o 3.ª vela del siguiente | tradingview.com/script/pynSATXD; la regla de minoría es de conocimiento común |
| milhao | Color mayoritario del cuadrante completo; 1.ª vela del siguiente | ídem |
| tres_vecinos | 4.ª vela igual a la 3.ª | ídem |
| c3 | 1.ª vela igual a la 1.ª del cuadrante anterior | ídem |
| torres_gemelas | 5.ª vela igual a la 1.ª | conocimiento común, sin fuente leída |
| padron_23 | 2.ª vela igual a la 1.ª | conocimiento común, sin fuente leída |
| bb14_rsi11 | Reingreso en Bollinger 14/2, RSI 11 entre 25 y 75, a favor de EMA 50/200 | tradingview.com/script/5AkkXbWf; la condición de ruptura no está publicada y se interpreta |
| rsi7_bb | RSI 7 bajo 20 (sobre 80), toque de banda 20/2, vela de giro y EMA 5 girando | v0-blogimprovements-gamma.vercel.app, "60-second strategy" |
| bollinger_iq | Tras cruzar la banda, primera vela opuesta; entrada en la segunda | blog.iqoption.com |
| puntaje_rsi_bb | RSI 14 sobre 70/78, banda 20/2, ROC 5, giro y extremo de 20 velas; 6 puntos o más | dev.to, bot de Deriv "71%" |
| ema5_10_rsi_est | Cruce EMA 5/10 con RSI 14 sobre 50 y estocástico 5/3/3 a favor y sin saturar | tradingpedia.com, adaptada |
| ema_9_21_retroceso | Tendencia EMA 9/21, toque de la EMA 9 y cierre a favor | conocimiento común |
| envolvente | Vela envolvente tras vela contraria | conocimiento común |
| rechazo_mecha | Mecha de 2 veces el cuerpo o más en extremo de 20 velas | conocimiento común |

Son 16 × 2 × 9 = 288 pruebas. Además se calcula el resultado de mhi_1 con dos martingalas, solo para explicar los aciertos que se anuncian.
