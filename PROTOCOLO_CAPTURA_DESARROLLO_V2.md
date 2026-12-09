# BootIQ V3 — C.7 / C.8: protocolo propuesto de recopilación de desarrollo V2

Estado: DESIGN_ONLY. No autoriza iniciar C.8, operar ni actualizar aprendizaje.
PRACTICE exclusivamente. H permanece sellada. No modificar bot.py, estrategias,
thresholds, TOP20, exposición, guardia temporal, expiración ni vetos SUCIO/CAOTICO.

## Evidencia local comunicada por el operador
- 176 pruebas intravela aprobadas; cuatro workflows remotos exitosos en bf4dd25.
- Piloto comprimido de 900 s: 14656 registros, dos segmentos, 19579840 bytes
  originales y 1491679 almacenados; balance inicial/final 8398.5.
- Supervisor de 300 s: ACCEPTED en primer intento, 4830 registros, balance
  inicial/final 8398.5. Reconexión real no observada.
- Calidad del piloto de 900 s: 580 registros marcados, 440 con RELATIVE_OFFSET,
  un GLOBAL_GAP y seis STREAM_GAP. Las categorías se superponen.
  Sin certificación de latencia absoluta, continuidad de ticks o ventaja predictiva.
- Cuatro sesiones diagnósticas: 28722 registros. Archivo comprimido histórico
  de 4444 registros duplica el primer piloto. Excluir todos de evaluación H.
- Máxima recepción examinada: 1796838513108072000 ns;
  máximo evento candidato: 1796838512249526030 ns.
- CSV históricos y prospectivos examinados hasta 1796762220 s; el desarrollo
  V1 tiene corte exclusivo 1796762280 s. Cinco CSV PRACTICE adicionales
  anteriores al 1 de noviembre de 2026. Inventario limitado a las fuentes
  examinadas por el operador, no verificación remota de los archivos locales.

## Partición propuesta (sin congelar hasta aprobación técnica)
Inicio inclusivo: 2026-12-10T00:00:00Z (1796860800).
Fin exclusivo: 2026-12-30T00:00:00Z (1798588800).
Veinte días UTC de calendario; no equivalen a veinte días de cobertura completa.
Si el inicio se pierde, registrar insuficiencia y no desplazar el horizonte
silenciosamente. Cualquier nueva ventana requiere revisión previa sin mirar
resultados predictivos. No utilizar esta partición como evaluación independiente.

## Requisitos del coordinador
- Bloques limitados a 900 s, cada intento con identidad y carpeta independientes.
- GZIP nivel 6; reserva libre 2048 MiB y presupuesto por sesión 128 MiB.
  Definir y probar presupuesto acumulado antes de activar recopilación prolongada.
- Máximo tres intentos por bloque, solo ante pérdida de conexión verificada;
  detener ante fallos de integridad, disco, modo de cuenta, bloqueo o estado
  no verificable. No unir sesiones ni rellenar huecos.
- Persistir manifiesto de progreso y fallos; reanudar de forma idempotente sin
  sobrescritura, solapamiento o recuperación implícita de sesiones incompletas.
- Verificar hashes, límites UTC, cobertura, balance y contabilidad de registros.
  Conservar datos originales y anotaciones; distinguir recepción de evento
  candidato. No certificar frescura a partir de offsets relativos.
- Registrar huecos entre bloques y tiempos de reconexión. Conservar la política
  diagnóstica existente (5 s gap, 1 s offset relativo, 100 ms salto local,
  cinco registros consistentes); no ajustarla retrospectivamente.
- Requerir pruebas sin broker de reinicio, límites, errores, persistencia y
  exclusión mutua; prueba PRACTICE acotada antes de activar C.8.
- No abrir resultados predictivos para decidir duración o cobertura. Definir
  criterios de suficiencia de cobertura y recursos antes de congelar el plan.

## Evaluación
Desarrollo únicamente. Ningún candidato aprobado. Mantener sin cambios
PROTOCOLO_VALIDACION_INDEPENDIENTE.md; la eventual evaluación H deberá usar
datos nuevos y un candidato congelado. No se garantiza rentabilidad ni WR 60%.
