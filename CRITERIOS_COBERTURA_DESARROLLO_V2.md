# C.7.21 — Criterios propuestos de cobertura V2
Estado: DESIGN_ONLY. No habilita captura, aprendizaje, órdenes ni H.
Fijar antes de cualquier análisis predictivo. Los números siguientes son
umbrales de suficiencia de ingeniería propuestos, no evidencia de ventaja
estadística ni parámetros de estrategia.

## Medición
- Denominador: todos los bloques UTC de 900 s del plan congelado, incluyendo
  omitidos, fallidos y no iniciados. Un bloque solo puede aportar una sesión
  aceptada y reconciliada. No concatenar intentos ni rellenar huecos.
- Dividir cada bloque en 15 minutos UTC semiabiertos. Medir presencia por
  minuto para cada activo y cada tamaño 1,5,10,15,30,60, además de timeSync.
  Presencia significa al menos un registro observado, no ticks completos.
- Recalcular desde segmentos verificados; no confiar solo en contadores del
  informe. Aplicar Quality por sesión, sin cambiar sus parámetros. Contabilizar
  por separado presencia bruta y presencia sin banderas diagnósticas.
- Un minuto bruto completo requiere presencia de los 30 pares activo/tamaño
  y timeSync. Un minuto de calidad completa requiere además al menos un
  registro sin bandera para cada par y timeSync. No implica sincronía.
- Reportar huecos internos por stream y huecos inicial/final del bloque.
  No inferir continuidad entre sesiones ni latencia absoluta.

## Puertas propuestas de suficiencia
- Bloque suficiente: al menos 12/15 minutos brutos completos y 10/15 minutos
  de calidad completa. Registrar todas las causas de insuficiencia.
- Horizonte suficiente: al menos 80% de bloques suficientes (1536 de 1920
  si se conservan veinte días), y al menos 16 días UTC con 72/96 bloques
  suficientes cada uno. Contabilizar también los resultados por activo,
  tamaño, día y hora UTC para detectar concentración.
- Integridad obligatoria: hashes, identidad, límites, balance, cola y
  presupuesto verificados. Un fallo de integridad detiene admisión; falta
  de cobertura no convierte una sesión en evidencia inválida, pero no
  permite declarar suficiente el horizonte.
- Recursos: 8 GiB acumulados, 2 GiB libres, 128 MiB por sesión; contabilizar
  archivos de intentos fallidos y metadatos. Preflight no es reserva física.
- Excluir íntegramente los pilotos diagnósticos de C.7 y H.

## Validación pendiente
Implementar medición offline y pruebas de bordes, ausencia de streams,
minutos incompletos, duplicados, límites y días omitidos. Revisar viabilidad
del 80% con sobrecarga del coordinador, sin consultar resultados WIN/LOSS.
No congelar cifras ni fechas hasta revisar esta implementación y realizar
una prueba integral acotada. No cambiar reglas una vez congeladas.
Los criterios no certifican representatividad, ticks completos, frescura
absoluta, rentabilidad ni WR 60%. H conserva su protocolo independiente.
