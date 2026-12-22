# Recuperación de una captura de cuarentena anterior

Si el colector reporta `EXISTING_CAPTURE_REVIEW_REQUIRED` y `RUNNING` sin ZIP, no eliminar ni reiniciar la sesión. Ejecutar desde la raíz del repo:

```bash
git pull --ff-only origin bootiq-v3-auditoria && python recuperar_cuarentena_practice_v1.py
```

La recuperación no conecta al bróker ni ejecuta órdenes. Requiere los tres locks locales libres. Verifica el hash del plan original, el manifiesto y los segmentos sellados. Conserva el estado y los archivos originales. Si existe una cola sin sellar se excluye; una captura incompleta no se convierte en completa. No verifica equivalencia de las versiones del código anteriores ni valida temporalmente los datos recuperados.

Si produce `bootiq_cuarentena_recuperada_v1.zip` dentro de `data_intravela_cuarentena_v1`, compartir ese archivo para diagnóstico. Si el resultado indica un lock ocupado, no detener los procesos ni repetir el colector. Si no hay registros sellados o aparece otra revisión pendiente, compartir el estado del terminal. El ZIP contiene solo plan, recibo, manifiesto y segmentos sellados. No representa evidencia confirmatoria ni autorización de operaciones.
