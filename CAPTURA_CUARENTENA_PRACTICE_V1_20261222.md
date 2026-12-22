# Captura exploratoria de datos PRACTICE — V1

No sustituye el protocolo confirmatorio de 25 sesiones. Las incidencias del inventario previo permanecen abiertas; no se certifica una frontera global ni se habilitan órdenes o aprendizaje.

## Ejecución local única

En la rama `bootiq-v3-auditoria`, con el entorno habitual y `MODO_CUENTA="PRACTICE"`:

```bash
git pull --ff-only origin bootiq-v3-auditoria && python capturar_cuarentena_practice_v1.py --run
```

Mantener el PC activo y no ejecutar simultáneamente `bot.py`, otro piloto o supervisor. Se reutiliza el supervisor de captura con 14.400 segundos, un intento, compresión y límite de disco. El progreso del supervisor aparece en terminal. No se debe reiniciar automáticamente si falla o se interrumpe.

El plan, los hashes de código e inventario conocido y el estado se guardan antes de conectar. Se registra un único intento en `data_intravela_cuarentena_v1`. Una carpeta previa vacía puede inicializarse; si contiene cualquier artefacto, no se repite la captura. Si ya existe un ZIP con envoltura e integridad CRC verificables, se muestra su ruta para compartirlo; de lo contrario se muestra el estado sin borrar ni relanzar. Si el supervisor acepta la captura y se verifica su integridad, se produce `data_intravela_cuarentena_v1/bootiq_cuarentena_practice_v1.zip`. El ZIP solo contiene el manifiesto y segmentos sellados del piloto, el plan y un recibo sin balances ni rutas locales. Compartir únicamente ese ZIP. Si falla, compartir el estado mostrado en terminal; no repetir la captura sin diagnóstico.

Incluso si supera los controles temporales, la clasificación es `QUARANTINED_DATA_ONLY`: no es una validación independiente, no demuestra la tasa objetivo y no autoriza órdenes. Si hay discrepancias temporales, la captura sigue siendo diagnóstico en cuarentena. El validador confirmatorio existente no cambia.

Pruebas de desarrollo: simulación de un intento, bloqueo REAL y sin --run, rechazo de repetición, fallo sin exportación, hash de plan, límite temporal conocido y contenido ZIP allowlist. El lanzamiento al bróker no se ejecutó en el entorno de desarrollo.
