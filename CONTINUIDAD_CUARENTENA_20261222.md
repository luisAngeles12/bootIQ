# Continuidad de la segunda captura de cuarentena

El informe local del primer intento confirmó CAPTURE_PROCESS_GAP, retorno 120, 25.248 mensajes aceptados, 5 ignorados y 25.243 escritos; consumidor detenido. No hubo pérdida contable de mensajes aceptados. El prefijo sellado presenta máximo intervalo de recepción 3,038 s, máximo monotónico 3,031 s, sin intervalos superiores a 5 s. Esto no demuestra que el hilo principal ni el equipo se mantuvieran activos después del último registro; no permite identificar la causa exacta de la pausa.

Se conserva el límite de 5 s sin relajarlo. El guard registra el primer salto, reloj monotónico y de pared, etapa y máximos. El supervisor y el piloto escriben su salida en un archivo local en vez de la consola interactiva, para eliminar una posible fuente de bloqueo; no se garantiza que desaparezca la pausa. No se modifica el sistema de energía ni se permite reconexión automática. Se amplían los hashes del plan de captura a dependencias de monitor y activos.

Segunda captura exploratoria, nunca confirmatoria:

```bash
git pull --ff-only origin bootiq-v3-auditoria && python capturar_cuarentena_practice_v1.py --run --next
```

Requiere que exista el ZIP recuperado anterior. Usa la carpeta `data_intravela_cuarentena_v2`, no sobrescribe ni relanza un intento previo. Cuatro horas, exclusivamente PRACTICE, sin órdenes. Mantener el equipo encendido y conectado, sin suspenderlo ni cerrar la tapa. El progreso local está en `data_intravela_cuarentena_v2/supervisor.log`; no compartir ese log porque puede contener información local de conexión. Cuando termina, compartir únicamente `data_intravela_cuarentena_v2/bootiq_cuarentena_practice_v1.zip`.

Si falla, no repetir el colector. Recuperar sin conexión con `python recuperar_cuarentena_practice_v1.py --next`, que ahora también muestra los metadatos permitidos de continuidad y tiempos; compartir el ZIP recuperado o el estado de terminal. No se cambia ninguna estrategia ni se autoriza operar. Las pruebas automatizadas no prueban la continuidad real del equipo Windows.
