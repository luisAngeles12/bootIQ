# Resultado: búsqueda en binarias que pagan 88 % o más

Protocolos: `PROTOCOLO_BINARIAS_88_20261230.md` y `PROTOCOLO_CONFIRMACION_EURGBP_20261230.md`. Sin órdenes.

## Búsqueda

Siete activos, vencimientos de 1 y 5 minutos, 16.492 pruebas. Avanzaron 77: 63 en EURGBP, 13 en GBPJPY y 1 en plata.
Con resultados sorteados no avanzó ninguna, así que el efecto no es azar de buscar mucho. Índices y petróleo: ninguna.
El primer cálculo de entrenamiento y validación se hizo unos minutos antes de publicar el protocolo, porque falló la
publicación; el texto no cambió. El tramo final se abrió después de publicarlo.

## Tramo final (julio al 13 de noviembre de 2026): ninguna de las 9 confirmada

| Candidata | n | Acierto (bid) | Límite corregido | Precio medio, 2 s tarde |
|---|---:|---:|---:|---:|
| EURGBP 5 min, modelo 0,60 | 873 | 56,82 % | 51,16 % | 56,93 % |
| EURGBP 1 min, modelo 0,58 | 1.372 | 56,27 % | 52,80 % | 56,01 % |
| GBPJPY 5 min, contra vela de 4 desviaciones | 445 | 56,18 % | 49,59 % | 55,38 % |
| GBPJPY 1 min, contra vela de 2,5, 16-20 h UTC | 393 | 55,22 % | 49,16 % | 54,66 % |
| EURGBP 5 min, contra 3 velas, 00-04 h UTC | 805 | 54,66 % | 49,65 % | 55,26 % |
| GBPJPY 1 min, modelo 0,56 | 2.339 | 53,70 % | 51,20 % | 53,62 % |
| EURGBP 1 min, contra vela de 1,5, volatilidad baja | 4.354 | 53,05 % | 51,15 % | 52,67 % |
| XAGUSD 5 min, contra 10 velas, 16-20 h UTC | 2.229 | 52,85 % | 48,07 % | no medido |
| EURGBP 1 min, diferencia con el cruce | 1.100 | 50,55 % | 46,32 % | 53,84 % |

## Confirmación con 2023 y 2024 (precio medio, 2 segundos tarde, 5 % repartido entre 4)

| Candidata | n | Acierto | Límite | 2023 | 2024 | Resultado |
|---|---:|---:|---:|---:|---:|---|
| **EURGBP 5 min, modelo 0,60** | 4.434 | **57,40 %** | 55,21 % | 55,70 % | 58,76 % | **confirmada** |
| EURGBP 5 min, contra 3 velas, 00-04 h UTC | 4.166 | 54,87 % | 52,94 % | 54,41 % | 55,29 % | confirmada por 0,03 puntos |
| EURGBP 1 min, modelo 0,58 | 5.061 | 54,14 % | 52,52 % | 53,52 % | 54,64 % | no confirmada |
| GBPJPY 5 min, contra vela de 4 desviaciones | 1.939 | 53,95 % | 51,37 % | 55,63 % | 52,57 % | no confirmada |

La segunda ya había usado datos de 2023 y 2024 en una versión de grupo, así que su confirmación vale menos.

## Sesiones de 20 del modelo de 5 minutos

Datos fuera del entrenamiento y de la validación (2023, 2024 y tramo final), 5.414 señales, pago 89 %: 64,4 % de las
sesiones positivas, +1,65 apuestas de media por sesión, peor sesión −11,4 y peor caída acumulada −44,5 apuestas.
Con una sola operación abierta a la vez: 3.223 señales, 55,37 % de acierto, 55,9 % de sesiones positivas y +0,92 de media.

## Límites

- Octubre y noviembre de 2026 dieron 49,5 % en 281 operaciones con precio medio. Puede ser mala racha o pérdida del efecto.
- No llega al 60 % sostenido. Por trimestres va de 49,5 % a 62,1 %.
- Los precios son de HistData, no de IQ. El pago del 89 % se vio una sola vez y puede bajar a ciertas horas. Falta
  `PROTOCOLO_EURGBP_IQ_20261230.md` antes de cualquier uso.
