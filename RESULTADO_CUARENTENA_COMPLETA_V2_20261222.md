# Contraste de la captura completa V2 — 22 diciembre 2026

**Diagnóstico exploratorio de datos nuevos; no autoriza órdenes ni aprendizaje.** No se modificaron reglas ni umbrales. No hay inventario global certificado ni preregistro confirmatorio.

- Manifiesto: `80b7100a9ed9a76e20c1e2c9094f0c801079580a3a0f7a505782a92c64d70a2a`.
- Plan: `cdf5da69e0553608803a355c0e69b954b91f85d092067c2950bf18897bfa58ca`.
- ZIP y CRC, 24 segmentos, 233.607 registros; 219.422 mensajes de velas y 14.185 de sincronización. Cinco activos, 241 intervalos M1 observados por activo. Span 239,995 min.
- Reconstrucción de los 54 hashes de código exactos del plan (incluidos CRLF), commit de colección `699fa44`. Pasó verificación completa y control de límites/ventana original.
- 1.075 ventanas evaluables con 24 M1 previas, 1.031 con contexto listo al recibo, 44 con contexto incompleto al recibo.

| Regla congelada | Candidatos | Aciertos | Efectividad | PnL teórico por unidad, payout .75 / .83 |
|---|---:|---:|---:|---:|
| Reversión contraria | 11 | 3 | 27,27 % | -5,75 / -5,51 |
| Aceleración | 17 | 8 | 47,06 % | -3,00 / -2,36 |
| Unión sin colisiones | 26 | 10 | 38,46 % | -8,50 / -7,70 |

Un minuto con candidatos de activos distintos se vetó en la unión, excluyendo dos candidatos. Cobertura de unión 2,42% de 1.075 ventanas, por debajo de 5%. Primer bloque 8/20 (40%); parcial 2/6 (33,33%). Intervalo descriptivo Wilson 95% para 10/26: 22,43%–57,47%; no ajustado por dependencia. Las etiquetas direccionales no son ejecuciones o pagos reales.

Comparación separada: las dos sesiones de descubrimiento alcanzaron 33/43 (76,74%); esta captura nueva 10/26 (38,46%). La combinación aritmética sería 43/69 (62,32%), pero mezcla descubrimiento con diagnóstico nuevo, oculta falta de repetibilidad y no es evidencia confirmatoria. La unión no cumple objetivo en esta sesión. No se seleccionan activos después de ver aciertos: GBPUSD 4/4, USDJPY 4/7, AUDUSD 2/6, EURUSD 0/2, USDINR 0/7 son descriptivos y muestras reducidas.

Decisión técnica: mantener las estrategias como investigación, sin promoción a ejecución PRACTICE. Se registra el manifiesto como consumido y el límite temporal máximo `1797972060000000000` ns para impedir reutilización como evidencia futura. No procede repetir la misma sesión ni reajustar parámetros para forzar el 60%. El JSON agregado reproduce los resultados y no contiene datos de mercado crudos.
