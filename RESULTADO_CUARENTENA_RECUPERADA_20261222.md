# Resultado de la captura recuperada — 22 diciembre 2026

Solo diagnóstico de un prefijo sellado interrumpido. No autoriza órdenes ni aprendizaje, no certifica inventario global y no aporta evidencia confirmatoria.

- Manifiesto SHA-256: `fc19be42d3686d66e94c9ddf891ee45ba52dbae48aba1a65cb0aaa09bd7fa7b8`.
- 25.243 registros, 3 segmentos; 23.707 mensajes de velas y 1.536 de sincronización. Cinco activos, 27 minutos M1 observados por activo. Intervalo de eventos de mercado: 25,89 minutos.
- Verificados el ZIP, manifiesto, hashes y anotaciones de segmentos. Se excluyó la cola no sellada. El verificador de capturas completas rechaza este manifiesto.
- Se reconstruyeron los 50 archivos cuyos hashes constaban en el plan original, usando el commit `83c0196` y finales CRLF de Windows; los 50 hashes coinciden. Una dependencia temporal adicional (`calidad_temporal_intravela_v2.py`) se obtuvo del mismo commit, pero no estaba congelada en el plan antiguo. Se añade a los hashes del protocolo de complementariedad para futuras capturas.
- Replay aislado solo para diagnóstico: 5 ventanas evaluables con contexto de 24 M1, 5 con contexto causal disponible al recibo; ninguna señal de reversión contraria ni de aceleración, ninguna de desaceleración. No hay bloques de 20 ni tasa de acierto estimable. No se modificaron estrategias ni umbrales; no se mezcló con las dos sesiones utilizadas para descubrir la unión.
- El estado del supervisor es STOP_UNVERIFIED. La causa específica no consta en el ZIP recuperado; debe inspeccionarse el informe de fallo local antes de repetir la captura. La recuperación ahora imprime metadatos permitidos del fallo aun cuando el ZIP ya existe; no reabre la conexión ni modifica el estado original.
- Se incorpora el hash del prefijo al inventario visible como fuente consumida, con límite máximo `1797918660000000000` ns. El sufijo no sellado sigue sin auditarse.

Conclusión: insuficiencia de cobertura temporal y de candidatos; el 76,74% previo sigue siendo un resultado retrospectivo. No es 0% de acierto: no existe denominador de candidatos en esta sesión.
