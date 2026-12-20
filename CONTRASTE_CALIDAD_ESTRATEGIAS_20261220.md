# Contraste temporal y estrategias — 20-12-2026

## Captura prospectiva recibida y verificada

pilot_e587edc3aafd4fb38ca5d55b07630f1b, manifiesto SHA256
920396ff1ca93a2de48e25da9fc764a56b9312cefbb4ed19e114a88c09f39c4f.
ZIP recibido del operador; ambos segmentos y anotaciones verificados.
14615 registros, 899.719 s, coincide íntegramente con resumen de arranque
reportado: 17 bloques de estabilidad, 7 consistentes, 5 inestables.
Primera estabilidad a 180.235 s; terminal NOT_CONFIRMED.

Diagnóstico firmado: 14265 registros dentro de banda (97.61%), 350 fuera
de banda positivos (2.39%), ninguno negativo. 174/179 intervalos cerrados
con medianas dentro de banda, 3 de signo positivo común y 2 divergentes.
Cero saltos de reloj local >100 ms y cero gaps globales >5 s. Los cinco
bloques inestables corresponden a intervalos de recepción 60–90,
480–510, 510–540, 780–810, 810–840 s. El máximo observado fue
5.875148043 s (USDINR-OTC). En timeSync, por ejemplo, las recepciones
73.829 y 73.844 s se separan 15 ms mientras los candidatos de tiempo del
evento avanzan 1.014 s; a 68.250 y 68.282 s se separan 32 ms y avanzan
1.013 s. Ejemplos de compresión temporal en las recepciones, compatibles
con entrega acumulada y recuperación, sin atribuir causa o latencia
absoluta. No se han corregido ni eliminado observaciones.

El replay de las familias y mechas produjo cero ventanas elegibles para
24 y 181 barras M1. La captura de 15 minutos no permite evaluar estos
detectores; no representa cero aciertos ni cero eficacia.

## Contraste por estado de arranque en el recibo

El comparador de familias conserva resultados originales, y añade
startup_at_receipt a cada señal y startup_diagnostic por universo,
detector, presupuesto y estado. El método receipt_status devuelve el
estado del prefijo tras recibir exactamente la secuencia solicitada,
sin utilizar cierres de bloques posteriores. No filtra ni cambia
candidatos, historial, vencimiento, referencias, detectores ni vetos.
No cambia Quality, que sigue siendo independiente y puede marcar
incluso registros con STABILITY_OBSERVED. Los subgrupos son descriptivos,
no prueba de ventaja, frescura, ni admisión a evaluación.

Resultados con presupuesto total de 100 ms de la captura larga reciente
pilot_cc024bbb62914649bc163477aea1eb34. 1008/1046 ventanas evaluadas de
24 barras y 237/245 de 181 tuvieron STABILITY_OBSERVED al recibir la entrada.

| Ventana | Detector | Observaciones direccionales coincidentes/discrepantes en estabilidad | Planos | % binario |
|---:|---|---:|---:|---:|
| 24 | BASE | 16/11 | 0 | 59.26 |
| 24 | RUPTURA_RETEST | 1/1 | 0 | 50.00 |
| 181 | BASE | 5/1 | 0 | 83.33 |
| 181 | CHOCH_BASE | 21/15 | 0 | 58.33 |
| 181 | CHOCH_ESTRUCTURAL_V1 | 5/4 | 0 | 55.56 |
| 181 | EMA_BASE | 23/28 | 1 | 45.10 |

En la captura larga anterior pilot_f15d0cc15b414e229917e3169e9c69d6
ninguna señal alcanzó STABILITY_OBSERVED al recibo. No existe una segunda
sesión larga con este estado para contrastar estabilidad y eficacia;
no promover BASE_181 por 5/6 ni seleccionar de estos resultados retrospectivos.
Los otros detectores mantienen cobertura original y no se reentrenan.
No confundir coincidencia direccional observada con rentabilidad.

145 pruebas focalizadas offline aprobadas con configuración simulada mínima,
3 nuevas sobre causalidad, integridad de secuencias y coherencia terminal.
No suite completa ni nueva conexión desde el entorno de análisis.
La siguiente adquisición útil requiere contexto largo (181 M1 + objetivo);
conservar la captura completa y analizar por prefijo, sin unir sesiones ni
alterar sellos. No realizar más capturas cortas para medir estrategias.
No autoriza operaciones, aprendizaje ni evaluación independiente.

Regresión sobre las tres sesiones completas: al retirar exclusivamente los
campos nuevos startup_at_receipt y startup_diagnostic, los informes
recalculados son estructuralmente idénticos a los informes previos.
