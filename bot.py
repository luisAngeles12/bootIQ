import time
import math
import os
import estado
from motor_candidatos import ordenar_candidatas_v3
from config import (
    MOSTRAR_ESTADISTICAS_CADA_RONDAS,
    STOP_LOSS,
    STOP_WIN,
    MAX_OPERACIONES_ABIERTAS,
    VENTANA_ENTRADA_INICIO,
    VENTANA_ENTRADA_FIN,
    MARGEN_ENVIO_IQ_SEGUNDOS,
    CANDLE_TIME
)
from utils import (
    segundo_actual,
    registrar_bloqueo,
    imprimir_resumen_ronda,
    reiniciar_metricas_ronda,
    contar_operaciones_activas,
    activo_con_operacion_activa,
)
from conexion import conectar, reconectar_iq
from historial import asegurar_historial_csv, cargar_operaciones_pendientes
from mercado import (
    MAX_ACTIVOS_ANALIZAR,
    VELAS_CACHE_CERRADAS,
    obtener_activos,
    precargar_velas_activos,
    refrescar_activos_incremental,
    _buffer_velas_integro,
)
from estrategia import analizar_activo
from entrada import (
    guardar_senal_pendiente,
    procesar_senales_pendientes,
    motivo_pendiente_por_accion_precio
)
from operaciones import revisar_operaciones_abiertas, abrir_operacion
from estadisticas import (
    imprimir_estadisticas,
    activos_bloqueables,
)


def _filtrar_activos_con_buffer(activos):
    """Devuelve solo mercados con 181 velas cerradas continuas."""
    validos = []
    faltantes = []
    for item in activos:
        if _buffer_velas_integro(estado.velas_cache.get(item["activo"], [])):
            validos.append(item)
        else:
            faltantes.append(item["activo"])
    return validos, faltantes


def main():

    # Fallar antes del login al detectar configuracion insegura.
    # La memoria ausente no impide observacion sombra, pero nunca
    # transforma una memoria TRAIN en autoridad operativa.
    from preflight_practice_v3 import evaluar_preflight
    preflight = evaluar_preflight()
    print(
        "BOOTIQ PREFLIGHT | PRACTICE SEGURO:",
        preflight["seguridad_practice"],
        "| SOMBRA:",
        preflight["auditoria_sombra_posible"],
        "| MOTIVOS:",
        ",".join(preflight["motivos"]) or "NINGUNO",
        flush=True,
    )
    if not preflight["seguridad_practice"]:
        raise RuntimeError(
            "ARRANQUE BLOQUEADO: preflight PRACTICE inseguro: "
            + ",".join(preflight["motivos"])
        )
    from config import (
        MODO_CUENTA,
        CONTROL_BLOQUES_20_PRACTICE,
        MONTO_BASE,
    )
    from control_bloques_20_practice import LIMITE as LIMITE_BLOQUE20
    from riesgo_sesion import stop_loss_experimento_practice
    experimento_bootstrap = (
        os.getenv("BOOTIQ_EXPERIMENTO_BOOTSTRAP_PRACTICE") == "1"
    )
    stop_loss_sesion = stop_loss_experimento_practice(
        STOP_LOSS,
        modo_cuenta=MODO_CUENTA,
        control_bloques_20=CONTROL_BLOQUES_20_PRACTICE,
        experimento_bootstrap=experimento_bootstrap,
        solo_observacion=os.getenv("BOOTIQ_SOLO_OBSERVACION") == "1",
        limite_perdida=os.getenv(
            "BOOTIQ_EXPERIMENTO_MAX_PERDIDA_PRACTICE"
        ),
        exposicion_maxima=MONTO_BASE * LIMITE_BLOQUE20,
    )
    if experimento_bootstrap:
        print(
            "BOOTIQ EXPERIMENTO PRACTICE | aperturas maximas:",
            LIMITE_BLOQUE20,
            "| monto por orden:",
            MONTO_BASE,
            "| perdida maxima:",
            abs(stop_loss_sesion),
            flush=True,
        )
    # Informar claramente: el inicio de observacion no significa
    # que exista evidencia estadistica para abrir nuevas ordenes.
    print(
        "BOOTIQ ESTADO PRACTICE | observacion:",
        "LISTA" if preflight["preparado_para_observacion_practice"] else "BLOQUEADA",
        "| aperturas:",
        "NO_CERTIFICADAS",
        "| faltantes:",
        ",".join(preflight["bloqueos_practica_operativa"]),
        flush=True,
    )

    conectar()
    asegurar_historial_csv()
    cargar_operaciones_pendientes()

    # Una ejecucion = un bloque PRACTICE de 20 aperturas confirmadas.
    # Nunca elimina historial previo ni afecta la cuenta REAL.
    from config import HISTORIAL_CSV
    from control_bloques_20_practice import (
        iniciar as iniciar_bloque20,
        cupo_alcanzado as cupo_bloque20,
        finalizar_si_corresponde as cerrar_bloque20,
        progreso as progreso_bloque20,
    )
    if not iniciar_bloque20(MODO_CUENTA, CONTROL_BLOQUES_20_PRACTICE):
        raise RuntimeError(
            "ARRANQUE BLOQUEADO: PRACTICE y CONTROL_BLOQUES_20_PRACTICE=True requeridos"
        )
    print("BLOQUE20 PRACTICE | sesión nueva: 0/20 confirmadas", flush=True)

    # Diagnostico informativo: nunca reemplaza memoria TRAIN por memoria oficial
    # ni modifica la decision del Cerebro.
    from diagnostico_memoria_practice import (
        diagnosticar_memoria,
        lineas_diagnostico_memoria,
    )
    from motor_aprendizaje_historico import RUTA_APRENDIZAJE
    diagnostico_memoria = diagnosticar_memoria(
        RUTA_APRENDIZAJE,
        "experimentos_fase5/memoria_ejecutadas_train_candidata.csv",
    )
    for linea in lineas_diagnostico_memoria(diagnostico_memoria):
        print(linea, flush=True)

    # Utilizar los historiales locales para evaluar TRAIN/TEST antes
    # de iniciar rondas. No concede autoridad, no toca memoria oficial.
    try:
        from evaluar_evidencia_inicio_practice import (
            evaluar_fuentes,
            lineas as lineas_evidencia,
        )
        for linea in lineas_evidencia(evaluar_fuentes()):
            print(linea, flush=True)
    except Exception as exc:
        print(
            "EVIDENCIA PRACTICE | analisis no disponible:",
            type(exc).__name__,
            "| SIN CAMBIO DE AUTORIZACION",
            flush=True,
        )

    # Reconstruccion SHADOW desde cierres oficiales, solo una vez
    # al iniciar y antes de las ventanas operativas.
    # Fallos de telemetria nunca autorizan ni bloquean trades.
    try:
        from config import MODO_CUENTA, HISTORIAL_CSV
        if MODO_CUENTA == "PRACTICE":
            from monitor_deriva_estrategias import reconstruir_monitor_desde_historial
            n_sombra = reconstruir_monitor_desde_historial(HISTORIAL_CSV)
            print("DERIVA_ESTRATEGIA_SHADOW_RECONSTRUIDA:", n_sombra)
    except Exception as exc:
        print("DERIVA_ESTRATEGIA_SHADOW_RECONSTRUCCION_ERROR:", type(exc).__name__)

    ronda_estadisticas = 0
    operaciones_desde_resumen_mercado = 0
    # Tiempo de inactividad medido desde inicio de proceso, no desde broker.
    ultima_apertura_confirmada_practice = time.monotonic()

    # D7.6A — precarga del universo fuera de la ventana
    # operativa. Evita consumir los segundos 0-30 haciendo
    # el scanner completo.
    ultima_precarga_activos = 0.0

    # D7.6C — una sola ronda LIVE válida por vela.
    # Si una ronda falla muy temprano por infraestructura,
    # permitimos como máximo un reintento completo de esa vela.
    ultima_ronda_live_d76c = None
    ronda_reintento_usado_d76c = None
    ultima_impresion_estado = 0
    ultima_impresion_resumen = 0
    ultimo_aviso_cache_sin_publicar = None

    # D7.6F — control de resumen por vela.
    ronda_metricas_d76f = None
    ronda_reportada_d76f = None
    estado_ronda_d76f = "SIN_RONDA"
    intento_id_d76f = 0
    diagnostico_descarte_d76f = None
    rondas_pendientes_d76f = []

    # Sombra: id unico por ejecucion; intento unico incluso en reintentos.
    # Bitacora adicional, completamente separada de trading y memoria.
    estado.sombra_run_id = str(time.time_ns())
    estado.sombra_intento = 0
    estado.sombra_vela_ronda = 0

    def _evento_ronda_sombra(nombre):
        try:
            from trazabilidad_rondas_sombra import registrar_evento
            registrar_evento(
                nombre,
                estado.sombra_run_id,
                estado.sombra_intento,
                estado.sombra_vela_ronda,
            )
        except Exception as error:
            print("SOMBRA ESTADO NO DISPONIBLE:", repr(error), flush=True)

    # Controlar la frecuencia real de consultas al broker.
    # El balance se consulta como máximo una vez cada 10 segundos.
    #
    # conectar() ya obtiene el balance inicial. Si ese valor
    # existe, no debemos volver a pedir get_balance()
    # inmediatamente al entrar en el loop principal.
    balance_inicial_conocido = getattr(
        estado,
        "balance_inicial",
        None,
    )

    ultima_consulta_balance = (
        time.time()
        if balance_inicial_conocido is not None
        else 0.0
    )

    balance_actual = (
        float(balance_inicial_conocido)
        if balance_inicial_conocido is not None
        else None
    )

    # R9-03 SOMBRA: instante de la última observación válida.
    # Nunca se utiliza para autorizar ni bloquear operaciones.
    ultima_observacion_balance_monotonic = (
        time.monotonic()
        if balance_actual is not None and math.isfinite(balance_actual)
        else None
    )
    ultimo_bucket_telemetria_balance = None

    # Nuevo: reporte general de mercados cada 5 minutos.
    if not hasattr(estado, "ultimo_reporte_mercados"):
        estado.ultimo_reporte_mercados = 0

    if not hasattr(estado, "snapshot_mercados"):
        estado.snapshot_mercados = {}

    while True:

        # ==========================================
        # CONEXIÓN IQ — PRIMERA PRIORIDAD
        # ==========================================
        # Nunca usar la API si el websocket está caído.
        try:
            conectado = (
                estado.Iq is not None
                and estado.Iq.check_connect()
            )
        except Exception:
            conectado = False

        if not conectado:
            if not reconectar_iq():
                print(
                    "IQ Option sigue desconectado. "
                    "BootIQ pausa análisis y operaciones.",
                    flush=True
                )
                time.sleep(5)
                continue

            # La reconexión invalida velas_cache en conexion.py.
            # No conservar el cooldown de una precarga anterior:
            # permitimos reconstruir buffers en la próxima ventana
            # de mantenimiento 12-18 sin esperar hasta 45 s.
            ultima_precarga_activos = 0.0

            # La sesión acaba de reconstruirse.
            # Dar tiempo a websocket, timesync y suscripciones
            # para estabilizarse antes de volver a usar la API.
            print(
                "Conexión recuperada. "
                "Esperando estabilización de la sesión...",
                flush=True
            )
            time.sleep(3)

            # Volver al inicio del loop para validar
            # nuevamente check_connect() antes de usar IQ.
            continue

        # ==========================================
        # API CONFIRMADA COMO DISPONIBLE
        # ==========================================

        segundo_loop_d76d = segundo_actual()

        # ==========================================
        # D7.6D — RESULTADOS FUERA DE VENTANA CRITICA
        # ==========================================
        #
        # La consulta del resultado puede bloquear
        # esperando respuestas de IQ.
        #
        # Se ejecuta en ventana de mantenimiento,
        # fuera de los segundos 0-30 reservados para:
        #
        # estrategia -> Cerebro -> ranking -> orden.
        #
        if (
            40
            <= segundo_loop_d76d
            <= 44
        ):
            revisar_operaciones_abiertas()

        # Una vez confirmadas 20 aperturas, NO procesar pendientes,
        # NO escanear mercados y NO enviar la orden 21.
        # Mantener la conexión y la conciliación en segundos 40-44.
        # Al cerrarse todas las posiciones, guardar el informe y salir.
        if cupo_bloque20():
            if not estado.operaciones_abiertas:
                informe_bloque20 = cerrar_bloque20(
                    HISTORIAL_CSV, estado.operaciones_abiertas
                )
                if informe_bloque20 is not None:
                    print("BLOQUE20 PRACTICE | fin de sesión. "
                          "Revisa el informe antes de continuar.", flush=True)
                    break
            if segundo_loop_d76d in (40, 41, 42, 43, 44):
                print("BLOQUE20 PRACTICE | conciliando cierres:",
                      progreso_bloque20(),
                      "| pendientes:", len(estado.operaciones_abiertas), flush=True)
            time.sleep(0.25)
            continue

        # F9-R9-01B: impedir que una señal pendiente se envíe
        # antes de revisar los stops con el último balance conocido.
        # No se realizan llamadas al broker en la ventana de entrada.
        from riesgo_sesion import (
            motivo_bloqueo_sesion,
            antiguedad_observacion_balance,
            secuencia_balance_tras_cierre,
        )
        # Una sola observación sombra por minuto, antes de pendientes.
        # No introduce solicitudes IQ ni un nuevo filtro de entradas.
        bucket_telemetria_balance = int(time.monotonic() // CANDLE_TIME)
        if bucket_telemetria_balance != ultimo_bucket_telemetria_balance:
            ultimo_bucket_telemetria_balance = bucket_telemetria_balance
            edad_balance = antiguedad_observacion_balance(
                ultima_observacion_balance_monotonic,
                time.monotonic(),
            )
            print(
                "R9-03 SOMBRA ANTIGUEDAD BALANCE | segundos:",
                edad_balance if edad_balance is not None else "SIN_LECTURA",
                "| origen: ultima_lectura_correcta",
                flush=True,
            )
            print(
                "R9-04 SOMBRA SECUENCIA CIERRE BALANCE:",
                secuencia_balance_tras_cierre(
                    getattr(estado, "ultima_conciliacion_cierre_monotonic", None),
                    ultima_observacion_balance_monotonic,
                ),
                flush=True,
            )
        bloqueo_previo_sesion = motivo_bloqueo_sesion(
            estado.balance_inicial,
            balance_actual,
            stop_loss_sesion,
            STOP_WIN,
        )
        if bloqueo_previo_sesion is not None:
            print(
                "R9-01 PROTECCION SESION ANTES DE PENDIENTES:",
                bloqueo_previo_sesion,
                flush=True,
            )
            break

        # Las señales pendientes/protocolo sí deben
        # conservar su evaluación temporal normal.
        inicio_protocolos_d76d = (
            time.perf_counter()
        )

        segundo_protocolos_antes = (
            segundo_actual()
        )

        if os.getenv("BOOTIQ_SOLO_OBSERVACION") != "1":
            procesar_senales_pendientes(
                abrir_operacion
            )

        demora_protocolos_d76d = (
            time.perf_counter()
            - inicio_protocolos_d76d
        )

        segundo_protocolos_despues = (
            segundo_actual()
        )

        if demora_protocolos_d76d >= 0.25:
            print(
                "D7.6D TIMING PROTOCOLOS |",
                "antes:",
                segundo_protocolos_antes,
                "| despues:",
                segundo_protocolos_despues,
                "| demora:",
                round(
                    demora_protocolos_d76d,
                    3
                ),
            )

        ahora = time.time()

        # ==========================================
        # BALANCE — CONSULTA CONTROLADA
        # ==========================================
        # No consultar get_balance() en cada vuelta del loop.
        # Una consulta cada 10 segundos es suficiente para
        # STOP_WIN / STOP_LOSS y reduce carga del websocket.
        # ==========================================
        # D7.6D — BALANCE FUERA DE VENTANA CRITICA
        # ==========================================
        #
        # get_balance() puede bloquear hasta 10 s.
        # Solo se permite entre segundos 35-45,
        # lejos de la próxima entrada 0-30.
        segundo_mantenimiento_d76d = segundo_actual()

        if (
            35 <= segundo_mantenimiento_d76d <= 45
            and ahora
            - ultima_consulta_balance
            >= 10
            # Bootstrap sin TOP y sin órdenes abiertas:
            # ya existe balance inicial; evitar una consulta
            # redundante que pueda invalidar el websocket y
            # reiniciar la preparación de velas.
            and (
                getattr(estado, "activos_cache", [])
                or getattr(estado, "operaciones_abiertas", [])
            )
        ):
            try:
                inicio_balance_d76d = (
                    time.perf_counter()
                )

                segundo_balance_antes = (
                    segundo_actual()
                )

                nuevo_balance = (
                    estado.Iq.get_balance()
                )

                demora_balance_d76d = (
                    time.perf_counter()
                    - inicio_balance_d76d
                )

                segundo_balance_despues = (
                    segundo_actual()
                )

                print(
                    "D7.6D TIMING BALANCE |",
                    "antes:",
                    segundo_balance_antes,
                    "| despues:",
                    segundo_balance_despues,
                    "| demora:",
                    round(
                        demora_balance_d76d,
                        3
                    ),
                )

                if nuevo_balance is not None:
                    nuevo_balance = float(
                        nuevo_balance
                    )

                    if estado.balance_inicial is None:
                        estado.balance_inicial = (
                            nuevo_balance
                        )

                        print(
                            "Balance inicial recuperado:",
                            estado.balance_inicial,
                            flush=True,
                        )

                    balance_actual = nuevo_balance
                    if math.isfinite(nuevo_balance) and nuevo_balance >= 0:
                        ultima_observacion_balance_monotonic = time.monotonic()
                else:
                    print(
                        "R9-03 SOMBRA CONSULTA BALANCE SIN RESPUESTA | "
                        "se conserva ultima observacion",
                        flush=True,
                    )

                ultima_consulta_balance = ahora

            except Exception as e:
                print(
                    "No se pudo actualizar balance:",
                    e,
                    flush=True
                )

                # Un timeout puntual de balance no implica
                # necesariamente que el websocket esté muerto.
                try:
                    conectado_balance = (
                        estado.Iq is not None
                        and estado.Iq.check_connect()
                    )
                except Exception:
                    conectado_balance = False

                ultima_consulta_balance = ahora

                if not conectado_balance:
                    if reconectar_iq():
                        # Mismo contrato que la reconexión principal:
                        # conexion.py vacía velas_cache, por lo que el
                        # próximo mantenimiento debe poder precargar
                        # de inmediato, sin heredar el cooldown previo.
                        ultima_precarga_activos = 0.0

                        print(
                            "Conexión recuperada. "
                            "Esperando estabilización de la sesión...",
                            flush=True
                        )
                        time.sleep(3)
                    else:
                        time.sleep(5)

                    continue

        # R9-03: un valor numérico inválido recibido en mantenimiento
        # no debe alcanzar las entradas directas de esta misma vuelta.
        # El guardia previo a pendientes cubrirá la siguiente vuelta,
        # pero esta protección cierra el intervalo actual sin pedir IQ.
        if (
            balance_actual is not None
            and (
                not math.isfinite(balance_actual)
                or balance_actual < 0
            )
        ):
            print(
                "R9-03 BALANCE INVALIDO TRAS MANTENIMIENTO: "
                "deteniendo nuevas entradas",
                flush=True,
            )
            break

        if (
            balance_actual is not None
            and estado.balance_inicial is not None
        ):
            ganancia_neta = (
                balance_actual
                - estado.balance_inicial
            )
        else:
            ganancia_neta = 0.0

        # ==========================================
        # REPORTE GENERAL DE MERCADOS CADA 5 MIN
        # ==========================================
        segundo_reporte_mercados = segundo_actual()
        if (
            45 <= segundo_reporte_mercados <= 49
            and
            ahora
            - estado.ultimo_reporte_mercados
            >= 300
        ):
            if estado.snapshot_mercados:

                inicio_reporte_mercados_d76d = (
                    time.perf_counter()
                )

                segundo_reporte_antes = (
                    segundo_actual()
                )

                print("\n" + "=" * 80)
                print("REPORTE GENERAL DE MERCADOS")
                print("=" * 80)

                for activo, info in sorted(
                    estado.snapshot_mercados.items()
                ):
                    print(
                        activo,
                        "|",
                        info.get(
                            "tipo",
                            "INDEFINIDO"
                        ),
                        "|",
                        info.get(
                            "calidad",
                            "SIN_DATOS"
                        ),
                        "| score:",
                        info.get(
                            "score",
                            0
                        ),
                        "|",
                        info.get(
                            "tendencia",
                            "INDEFINIDA"
                        ),
                        "| fuerza:",
                        round(
                            info.get(
                                "fuerza",
                                0
                            ),
                            2
                        )
                    )

                print("=" * 80 + "\n")

                demora_reporte_mercados_d76d = (
                    time.perf_counter()
                    - inicio_reporte_mercados_d76d
                )

                segundo_reporte_despues = (
                    segundo_actual()
                )

                print(
                    "D7.6D TIMING REPORTE MERCADOS |",
                    "antes:",
                    segundo_reporte_antes,
                    "| despues:",
                    segundo_reporte_despues,
                    "| demora:",
                    round(
                        demora_reporte_mercados_d76d,
                        3
                    ),
                )

            estado.ultimo_reporte_mercados = ahora

        # Imprime balance solo cada 20 segundos
        # para no llenar la terminal.
        segundo_estado = segundo_actual()
        if (
            not (
                VENTANA_ENTRADA_INICIO
                <= segundo_estado
                <= VENTANA_ENTRADA_FIN
            )
            and
            ahora
            - ultima_impresion_estado
            >= 20
        ):
            print(
                "\nBalance:",
                round(
                    (
                        balance_actual
                        if balance_actual is not None
                        else 0.0
                    ),
                    2
                ),
                "| Neto:",
                round(
                    ganancia_neta,
                    2
                ),
                "| Abiertas:",
                len(
                    estado.operaciones_abiertas
                )
            )

            ultima_impresion_estado = ahora

        ronda_estadisticas += 1

        # ==========================================
        # D7.6D — ESTADISTICAS FUERA DE VENTANA
        # ==========================================
        #
        # imprimir_estadisticas() genera una salida
        # extensa y puede consumir varios segundos,
        # especialmente usando tee.
        #
        # Nunca permitimos que esa tarea de reporte
        # robe tiempo a la ventana operativa 0-30.
        #
        segundo_estadisticas_d76d = (
            segundo_actual()
        )

        if (
            ronda_estadisticas
            >= MOSTRAR_ESTADISTICAS_CADA_RONDAS
            and 50
            <= segundo_estadisticas_d76d
            <= 55
        ):
            inicio_estadisticas_d76d = (
                time.perf_counter()
            )

            segundo_estadisticas_antes = (
                segundo_actual()
            )

            imprimir_estadisticas()

            demora_estadisticas_d76d = (
                time.perf_counter()
                - inicio_estadisticas_d76d
            )

            segundo_estadisticas_despues = (
                segundo_actual()
            )

            print(
                "D7.6D TIMING ESTADISTICAS |",
                "antes:",
                segundo_estadisticas_antes,
                "| despues:",
                segundo_estadisticas_despues,
                "| demora:",
                round(
                    demora_estadisticas_d76d,
                    3
                ),
            )

            ronda_estadisticas = 0
        if (
            balance_actual is not None
            and estado.balance_inicial is not None
            and ganancia_neta <= stop_loss_sesion
        ):
            print(
                "Stop loss alcanzado. "
                "Bot detenido."
            )
            break

        if (
            balance_actual is not None
            and estado.balance_inicial is not None
            and ganancia_neta >= STOP_WIN
        ):
            print(
                "Stop win alcanzado. "
                "Bot detenido."
            )
            break

        segundo = segundo_actual()

        # ==========================================
        # VENTANA DE BÚSQUEDA DE ENTRADA
        # ==========================================
        if not (
            VENTANA_ENTRADA_INICIO
            <= segundo
            <= VENTANA_ENTRADA_FIN
        ):

            # D7.6F — diagnostico del intento previo.
            if (
                25 <= segundo <= 40
                and diagnostico_descarte_d76f is not None
            ):
                print(
                    'D7.6F DESCARTE PREVIO | metricas parciales:',
                    diagnostico_descarte_d76f,
                )
                diagnostico_descarte_d76f = None

            # D7.6F — publicar rondas completadas pendientes.
            if 25 <= segundo <= 40:
                for id_pendiente, vela_pendiente, estado_pendiente, metricas_pendientes in rondas_pendientes_d76f:
                    if (
                        ronda_reportada_d76f is not None
                        and id_pendiente <= ronda_reportada_d76f
                    ):
                        continue
                    print(
                        "D7.6F TELEMETRIA | vela:", vela_pendiente,
                        "| intento:", id_pendiente,
                        "| estado:", estado_pendiente,
                    )
                    imprimir_resumen_ronda(metricas_pendientes)
                    ronda_reportada_d76f = id_pendiente
                    ultima_impresion_resumen = time.time()
                rondas_pendientes_d76f.clear()

                if (
                    ronda_metricas_d76f is not None
                    and ronda_reportada_d76f != intento_id_d76f
                    and estado_ronda_d76f in (
                        "COMPLETADA",
                        "DESCARTADA",
                        "OMITIDA_PREANALISIS",
                    )
                ):
                    print(
                        "D7.6F TELEMETRIA | vela:", ronda_metricas_d76f,
                        "| intento:", intento_id_d76f,
                        "| estado:", estado_ronda_d76f,
                    )
                    if estado_ronda_d76f == "COMPLETADA":
                        imprimir_resumen_ronda(estado.metricas_ronda)
                    else:
                        print(
                            "D7.6F DESCARTE | metricas parciales "
                            "excluidas del resumen operativo"
                        )
                    ronda_reportada_d76f = intento_id_d76f
                    ultima_impresion_resumen = time.time()


            # ==========================================
            # D7.6A — PRECALENTAR CACHE DE ACTIVOS
            # ==========================================
            #
            # El scanner completo se ejecuta FUERA de
            # la ventana operativa. Así 0-30 queda para:
            # estrategia -> Cerebro -> ranking -> orden.
            #
            if (
                32 <= segundo <= 38
                and time.time()
                - ultima_precarga_activos
                >= 45
            ):
                edad_cache = (
                    time.time()
                    - float(
                        getattr(
                            estado,
                            "ultima_actualizacion_activos",
                            0,
                        )
                        or 0
                    )
                )

                if (
                    not getattr(
                        estado,
                        "activos_cache",
                        [],
                    )
                    or edad_cache >= 60
                ):

                    inicio_precarga_total_d76d = (
                        time.perf_counter()
                    )

                    segundo_precarga_total_antes = (
                        segundo_actual()
                    )

                    ultima_actualizacion_cache = float(
                        getattr(
                            estado,
                            "ultima_actualizacion_activos",
                            0,
                        )
                        or 0
                    )
                    estado_cache = (
                        "SIN_CACHE_PUBLICADA"
                        if (
                            not getattr(
                                estado,
                                "activos_cache",
                                [],
                            )
                            or ultima_actualizacion_cache <= 0
                        )
                        else round(edad_cache, 2)
                    )

                    print(
                        "D7.6A PRECALENTANDO CACHE "
                        "FUERA DE VENTANA | edad:",
                        estado_cache,
                    )

                    # ==========================================
                    # D7.6D — BOOTSTRAP / REFRESH INCREMENTAL
                    # ==========================================

                    inicio_obtener_activos_d76d = (
                        time.perf_counter()
                    )

                    segundo_obtener_activos_antes = (
                        segundo_actual()
                    )

                    # Tanto el BOOTSTRAP inicial como
                    # los refresh posteriores usan el
                    # scanner incremental.
                    #
                    # El progreso del universo se conserva
                    # entre llamadas y ningún TOP parcial
                    # se publica como cache operable.
                    activos_precarga = (
                        refrescar_activos_incremental()
                    )

                    demora_obtener_activos_d76d = (
                        time.perf_counter()
                        - inicio_obtener_activos_d76d
                    )

                    segundo_obtener_activos_despues = (
                        segundo_actual()
                    )

                    print(
                        "D7.6D TIMING OBTENER ACTIVOS |",
                        "antes:",
                        segundo_obtener_activos_antes,
                        "| despues:",
                        segundo_obtener_activos_despues,
                        "| demora:",
                        round(
                            demora_obtener_activos_d76d,
                            3,
                        ),
                    )

                    if activos_precarga:
                        precargar_velas_activos(
                            activos_precarga
                        )

                    demora_precarga_total_d76d = (
                        time.perf_counter()
                        - inicio_precarga_total_d76d
                    )

                    segundo_precarga_total_despues = (
                        segundo_actual()
                    )

                    print(
                        "D7.6D TIMING PRECARGA TOTAL |",
                        "antes:",
                        segundo_precarga_total_antes,
                        "| despues:",
                        segundo_precarga_total_despues,
                        "| demora:",
                        round(
                            demora_precarga_total_d76d,
                            3,
                        ),
                    )

                    ultima_precarga_activos = (
                        time.time()
                    )

                    time.sleep(0.25)
                    continue

            if time.time() - ultima_impresion_resumen >= 60:
                ultima_impresion_resumen = time.time()
                time.sleep(0.25)
                continue

            # La recuperación de resultados se ejecuta únicamente
            # en la ventana 40-44 definida arriba.
            #
            # La capacidad LIVE ya se calcula por expiracion_iq,
            # así que no necesitamos consultar resultados aquí para
            # liberar slots. Evitamos que una consulta iniciada cerca
            # de 58-59 s invada la próxima ventana operativa 0-30.
            time.sleep(0.25)
            continue

        # ==========================================
        # OBTENER ACTIVOS
        # ==========================================
        #
        # D7.6A:
        # dentro de 0-30 nunca iniciamos un scanner
        # completo. La ronda solo trabaja con una cache
        # previamente preparada.
        # ==========================================

        edad_cache = (
            time.time()
            - float(
                getattr(
                    estado,
                    "ultima_actualizacion_activos",
                    0,
                )
                or 0
            )
        )

        if not getattr(
            estado,
            "activos_cache",
            [],
        ):
            # Avisar una vez durante el arranque, sin repetir
            # el mismo bloqueo en cada vela.
            # La preparacion sigue activa fuera de ventana.
            if ultimo_aviso_cache_sin_publicar != "PREPARANDO":
                print(
                    "BootIQ preparando mercados y velas; "
                    "analisis pausado hasta contar con cache valida.",
                    flush=True,
                )
                ultimo_aviso_cache_sin_publicar = "PREPARANDO"

            time.sleep(0.25)
            continue

        if ultimo_aviso_cache_sin_publicar == "PREPARANDO":
            print("BootIQ: cache de mercados publicada; iniciando validacion LIVE PRACTICE.", flush=True)
            ultimo_aviso_cache_sin_publicar = "LISTO"

        # ==========================================
        # D7.6C — UNA RONDA POR VELA
        # ==========================================
        try:
            ts_ronda = float(
                estado.Iq.get_server_timestamp()
            )

            if ts_ronda > 10_000_000_000:
                ts_ronda /= 1000.0

        except Exception:
            ts_ronda = time.time()

        clave_ronda_d76c = int(
            ts_ronda // CANDLE_TIME
        )

        if (
            ultima_ronda_live_d76c
            == clave_ronda_d76c
        ):
            time.sleep(0.25)
            continue

        ultima_ronda_live_d76c = (
            clave_ronda_d76c
        )

        print(
            "D7.6C RONDA UNICA | vela:",
            clave_ronda_d76c,
            "| segundo:",
            segundo,
        )

        if (
            estado_ronda_d76f == "DESCARTADA"
            and ronda_metricas_d76f == clave_ronda_d76c
        ):
            diagnostico_descarte_d76f = {
                "mercados_analizados": estado.metricas_ronda.get("mercados_analizados", 0),
                "activos_con_candidatas": estado.metricas_ronda.get("activos_con_candidatas", 0),
                "candidatas_generadas": estado.metricas_ronda.get("candidatas_generadas", 0),
                "candidatas_evaluadas_cerebro": estado.metricas_ronda.get("candidatas_evaluadas_cerebro", 0),
                "candidatas_que_continuan": estado.metricas_ronda.get("candidatas_que_continuan", 0),
                "cerebro_no_operar": estado.metricas_ronda.get("cerebro_no_operar", 0),
                "senales_detectadas": estado.metricas_ronda.get("senales_detectadas", 0),
                "senales_aprobadas": estado.metricas_ronda.get("senales_aprobadas", 0),
                "entradas_abiertas": estado.metricas_ronda.get("entradas_abiertas", 0),
            }


        # D7.6F — preservar una ronda completada pendiente.
        if (
            estado_ronda_d76f == "COMPLETADA"
            and ronda_reportada_d76f != intento_id_d76f
        ):
            rondas_pendientes_d76f.append((
                intento_id_d76f,
                ronda_metricas_d76f,
                "COMPLETADA",
                estado.metricas_ronda,
            ))

        intento_id_d76f += 1
        estado_ronda_d76f = "EN_PROCESO"
        ronda_metricas_d76f = clave_ronda_d76c
        reiniciar_metricas_ronda()
        estado.sombra_intento = intento_id_d76f
        estado.sombra_vela_ronda = clave_ronda_d76c
        _evento_ronda_sombra("INICIO")

        # ==========================================
        # D7.6D — SOLO CACHE EN VENTANA CRITICA
        # ==========================================
        #
        # Dentro de 0-30 está prohibido iniciar
        # el scanner completo, independientemente
        # de la edad real de la cache.
        #
        activos = obtener_activos(
            solo_cache=True
        )

        # TOP20 es un máximo: 1..20 mercados con datos completos.
        if not (0 < len(activos) <= MAX_ACTIVOS_ANALIZAR):
            print(
                "LIVE SIN MERCADOS ELEGIBLES O LIMITE EXCEDIDO | recibidos:",
                len(activos),
                "| maximo:",
                MAX_ACTIVOS_ANALIZAR,
            )
            estado_ronda_d76f = "OMITIDA_PREANALISIS"
            _evento_ronda_sombra("OMITIDA_PREANALISIS")
            time.sleep(0.25)
            continue

        # ==========================================
        # D7.6D — AISLAR ACTIVOS SIN BUFFER
        # ==========================================
        # Un buffer faltante o inválido omite solo ese
        # activo; los demás pueden analizarse con sus
        # datos completos, sin aceptar datos parciales.
        activos, faltantes_buffer_d76d = _filtrar_activos_con_buffer(activos)

        if faltantes_buffer_d76d:
            print(
                "D9.98 ACTIVOS SIN BUFFER EXCLUIDOS DE RONDA |",
                "listos:", len(activos),
                "| excluidos:", faltantes_buffer_d76d,
                flush=True,
            )

        if not activos:
            print("D9.98 RONDA OMITIDA | SIN BUFFERS VALIDOS", flush=True)
            estado_ronda_d76f = "OMITIDA_PREANALISIS"
            _evento_ronda_sombra("OMITIDA_PREANALISIS")
            time.sleep(0.25)
            continue

        estado.metricas_ronda[
            "mercados_analizados"
        ] = len(activos)

        # Limpiar snapshot para que el reporte
        # solo muestre los mercados reales
        # analizados en esta ronda.
        estado.snapshot_mercados = {}

        senales = []
        bloqueos_importantes = []

        resumen_mercado = {
            "TENDENCIA_ALCISTA": 0,
            "TENDENCIA_BAJISTA": 0,
            "RANGO": 0,
            "COMPRESION": 0,
            "EXPANSION": 0,
            "INDEFINIDO": 0,
            "LIMPIO": 0,
            "NORMAL": 0,
            "SUCIO": 0,
            "CAOTICO": 0
        }

        # ==========================================
        # ANALIZAR ACTIVOS
        # ==========================================
        inicio_analisis_d76c = time.perf_counter()

        # D7.6D: solo los fallos globales de conexión
        # invalidan la ronda; los fallos de velas locales
        # quedan aislados en el activo afectado.
        estado.fallo_velas_ronda_d76d = False
        ronda_incompleta_d76d = False

        # ==================================================
        # D7.6D — BLOQUEABLES CALCULADOS UNA VEZ POR RONDA
        # ==================================================
        #
        # Antes motor_estrategias_profesional() recalculaba
        # esta misma lista para cada activo.
        #
        # La lista no puede cambiar durante esta ronda:
        # el proceso es secuencial y la reconciliación de
        # resultados ocurre fuera de este análisis crítico.
        #
        # No cambia criterios ni decisiones.
        activos_malos_ronda = activos_bloqueables()

        # D7.6D — telemetría temporal solamente.
        timings_activos_d76d = []

        print(
            "BUSCANDO OPERACIÓN | mercados elegibles:",
            len(activos),
        )

        for item in activos:

            # Reservamos aproximadamente 2 segundos para:
            # ranking -> validación temporal -> envío IQ.
            if segundo_actual() >= (
                VENTANA_ENTRADA_FIN
                - MARGEN_ENVIO_IQ_SEGUNDOS
            ):
                ronda_incompleta_d76d = True

                print(
                    "D7.6D RONDA INTERRUMPIDA POR TIEMPO | "
                    "antes de activo:",
                    item,
                )

                break
            try:

                activo = item["activo"]
                tipo = item["tipo"]

                if activo_con_operacion_activa(
                    activo
                ):
                    continue

                # Evitar reutilizar telemetría de velas
                # perteneciente a una ronda anterior.
                getattr(
                    estado,
                    "telemetria_get_candles_d76d",
                    {},
                ).pop(
                    activo,
                    None,
                )

                inicio_activo_d76d = (
                    time.perf_counter()
                )

                candidatas_antes = estado.metricas_ronda.get(
                    "candidatas_generadas",
                    0,
                )
                evaluadas_antes = estado.metricas_ronda.get(
                    "candidatas_evaluadas_cerebro",
                    0,
                )
                continuan_antes = estado.metricas_ronda.get(
                    "candidatas_que_continuan",
                    0,
                )

                try:
                    senal = analizar_activo(
                        activo,
                        activos_bloqueables_ronda=(
                            activos_malos_ronda
                        ),
                    )

                finally:
                    demora_activo_d76d = (
                        time.perf_counter()
                        - inicio_activo_d76d
                    )

                    demora_velas_d76d = (
                        getattr(
                            estado,
                            "telemetria_get_candles_d76d",
                            {},
                        ).get(
                            activo,
                            0.0,
                        )
                    )

                    subfases_d76d = (
                        getattr(
                            estado,
                            "telemetria_subfases_d76d",
                            {},
                        ).get(
                            activo,
                            {},
                        )
                    )

                    grafico_total_d76d = float(
                        subfases_d76d.get(
                            "grafico_total",
                            0.0,
                        )
                        or 0.0
                    )

                    grafico_local_d76d = max(
                        0.0,
                        grafico_total_d76d
                        - demora_velas_d76d,
                    )

                    mercado_d76d = float(
                        subfases_d76d.get(
                            "mercado",
                            0.0,
                        )
                        or 0.0
                    )

                    base_d76d = float(
                        subfases_d76d.get(
                            "base",
                            0.0,
                        )
                        or 0.0
                    )

                    estrategias_d76d = float(
                        subfases_d76d.get(
                            "estrategias",
                            0.0,
                        )
                        or 0.0
                    )

                    cerebro_d76d = float(
                        subfases_d76d.get(
                            "cerebro",
                            0.0,
                        )
                        or 0.0
                    )

                    ranking_d76d = float(
                        subfases_d76d.get(
                            "ranking",
                            0.0,
                        )
                        or 0.0
                    )

                    candidatas_cerebro_d76d = int(
                        subfases_d76d.get(
                            "candidatas_cerebro",
                            0,
                        )
                        or 0
                    )

                    contabilizado_d76d = (
                        demora_velas_d76d
                        + grafico_local_d76d
                        + mercado_d76d
                        + base_d76d
                        + estrategias_d76d
                        + cerebro_d76d
                        + ranking_d76d
                    )

                    otros_d76d = max(
                        0.0,
                        demora_activo_d76d
                        - contabilizado_d76d,
                    )

                    timings_activos_d76d.append({
                        "activo": activo,
                        "total": demora_activo_d76d,
                        "velas": demora_velas_d76d,
                        "grafico": grafico_local_d76d,
                        "mercado": mercado_d76d,
                        "base": base_d76d,
                        "estrategias": estrategias_d76d,
                        "cerebro": cerebro_d76d,
                        "ranking": ranking_d76d,
                        "otros": otros_d76d,
                        "n_cerebro": candidatas_cerebro_d76d,
                    })

                # D7.6D — abortar solo si se perdió la
                # conexión global; un fallo local de velas
                # ya dejó el buffer del activo invalidado.
                if getattr(
                    estado,
                    "fallo_velas_ronda_d76d",
                    False,
                ):
                    ronda_incompleta_d76d = True

                    print(
                        "D7.6D RONDA INCOMPLETA — "
                        "FALLO VELAS | activo:",
                        activo,
                    )

                    break

                candidatas_activo = (
                    estado.metricas_ronda.get(
                        "candidatas_generadas",
                        0,
                    )
                    - candidatas_antes
                )
                evaluadas_activo = (
                    estado.metricas_ronda.get(
                        "candidatas_evaluadas_cerebro",
                        0,
                    )
                    - evaluadas_antes
                )
                continuan_activo = (
                    estado.metricas_ronda.get(
                        "candidatas_que_continuan",
                        0,
                    )
                    - continuan_antes
                )

                if candidatas_activo <= 0:
                    print(
                        "ANALIZADO — SIN CANDIDATA | activo:",
                        activo,
                    )

                elif senal is None and continuan_activo <= 0:
                    print(
                        "ANALIZADO — CANDIDATAS NO CONTINÚAN | activo:",
                        activo,
                        "| generadas:",
                        candidatas_activo,
                        "| evaluadas:",
                        evaluadas_activo,
                    )

                if senal is not None:

                    estado.metricas_ronda[
                        "senales_detectadas"
                    ] += 1

                    senal["tipo"] = tipo

                    senales.append(
                        senal
                    )


                    tipo_m = senal.get(
                        "tipo_mercado"
                    )

                    calidad_m = senal.get(
                        "calidad_mercado"
                    )

                    if tipo_m in resumen_mercado:
                        resumen_mercado[
                            tipo_m
                        ] += 1

                    if calidad_m in resumen_mercado:
                        resumen_mercado[
                            calidad_m
                        ] += 1

            except Exception as e:

                bloqueos_importantes.append(
                    "Error analizando "
                    + str(item)
                    + ": "
                    + str(e)
                )

                # Mantener el comportamiento fail-closed ante
                # excepciones inesperadas del análisis.
                ronda_incompleta_d76d = True

                print(
                    "D7.6D RONDA INCOMPLETA — "
                    "ERROR ANALIZANDO | activo:",
                    item,
                    "| error:",
                    e,
                )

                break

        demora_analisis_d76c = (
            time.perf_counter()
            - inicio_analisis_d76c
        )

        print(
            "D7.6C TIEMPO ANALISIS TOP:",
            round(demora_analisis_d76c, 3),
            "segundos | activos:",
            len(activos),
        )

        # ==========================================
        # D7.6D — VALIDACION FINAL DE RONDA
        # ==========================================

        if segundo_actual() >= (
            VENTANA_ENTRADA_FIN
            - MARGEN_ENVIO_IQ_SEGUNDOS
        ):
            ronda_incompleta_d76d = True

        if (
            ronda_incompleta_d76d
            or getattr(
                estado,
                "fallo_velas_ronda_d76d",
                False,
            )
        ):
            if timings_activos_d76d:
                print(
                    "D7.6D PERF DESCARTE |",
                    "procesados:",
                    len(timings_activos_d76d),
                    "/",
                    len(activos),
                    "| detalle:",
                    " ; ".join(
                        (
                            f"{x['activo']} "
                            f"tot={x['total']:.3f}s "
                            f"vel={x['velas']:.3f}s "
                            f"graf={x['grafico']:.3f}s "
                            f"merc={x['mercado']:.3f}s "
                            f"base={x['base']:.3f}s "
                            f"estr={x['estrategias']:.3f}s "
                            f"cer={x['cerebro']:.3f}s "
                            f"rank={x['ranking']:.3f}s "
                            f"otros={x['otros']:.3f}s "
                            f"ncer={x['n_cerebro']}"
                        )
                        for x in timings_activos_d76d
                    ),
                )
            segundo_descarta_d76d = (
                segundo_actual()
            )

            estado_ronda_d76f = "DESCARTADA"
            _evento_ronda_sombra("DESCARTADA")
            print(
                "D7.6D RONDA DESCARTADA — "
                "NO SE ORDENA TOP PARCIAL | segundo:",
                segundo_descarta_d76d,
            )

            # Si la ronda falló muy temprano, todavía existe
            # margen suficiente para repetir el universo COMPLETO.
            # Nunca reutilizamos señales parciales y nunca hacemos
            # más de un reintento por vela.
            if (
                segundo_descarta_d76d <= 3
                and ronda_reintento_usado_d76c
                != clave_ronda_d76c
            ):
                ronda_reintento_usado_d76c = (
                    clave_ronda_d76c
                )
                ultima_ronda_live_d76c = None

                print(
                    "D7.6D REINTENTO COMPLETO DE RONDA | vela:",
                    clave_ronda_d76c,
                    "| segundo:",
                    segundo_descarta_d76d,
                )

            time.sleep(0.25)
            continue

        estado_ronda_d76f = "ANALISIS_VALIDADO"
        _evento_ronda_sombra("ANALISIS_VALIDADO")
        print(
            (
                "BÚSQUEDA COMPLETADA | señales finales:"
                if senales
                else "BÚSQUEDA COMPLETADA — SIN SEÑAL FINAL | señales finales:"
            ),
            len(senales),
        )

        # ==========================================
        # MOSTRAR SEÑALES
        # ==========================================
        if senales:

            print(
                "\nSeñales preparadas:",
                len(senales)
            )

            senales = ordenar_candidatas_v3(
                senales
            )

            for s in senales[:5]:

                print(
                    s["activo"],
                    s["tipo"],
                    s["direccion"],
                    "| puntaje:",
                    s["puntaje"],
                    "| calidad:",
                    s.get(
                        "calidad",
                        "N/A"
                    ),
                    "| patrón:",
                    s["patron"],
                    "| RSI:",
                    s["rsi"],
                    "| mercado:",
                    s.get(
                        "tipo_mercado",
                        "N/A"
                    ),
                    "| calidad mercado:",
                    s.get(
                        "calidad_mercado",
                        "N/A"
                    )
                )

        if os.getenv("BOOTIQ_SOLO_OBSERVACION") == "1":
            print(
                "BOOTIQ SOLO OBSERVACION | ronda analizada; "
                "NO se encolan protocolos ni se envian ordenes",
                flush=True,
            )
            time.sleep(0.25)
            continue

        abiertas_ahora = 0

        # ==========================================
        # PROCESAR SEÑALES
        # ==========================================
        for senal in senales:

            if (
                contar_operaciones_activas()
                >= MAX_OPERACIONES_ABIERTAS
            ):
                break

            if activo_con_operacion_activa(
                senal["activo"]
            ):
                continue

            # ======================================
            # AUTORIZACIÓN DEL CEREBRO ÚNICO
            # ======================================
            decision_cerebro = str(
                senal.get(
                    "cerebro_unico_decision",
                    senal.get(
                        "decision_unificada_accion",
                        ""
                    )
                )
            ).upper().strip()

            # Defensa adicional.
            # Normalmente estrategia.py
            # ya elimina estas señales.
            # =================================================
            # STEP 7 LIVE SHADOW — EMBUDO AUTORIZACION DIRECTA
            # =================================================
            # Telemetria pura. Debe ejecutarse ANTES del
            # continue de NO_OPERAR para no perder rechazos.
            d75_alcanzado = bool(
                senal.get("d75_alcanzado", False)
            )
            core4_alcanzado = bool(
                senal.get("core4_alcanzado", False)
            )

            if (
                d75_alcanzado
                or core4_alcanzado
                or decision_cerebro == "OPERAR"
            ):
                print(
                    "STEP7 DIRECTA |",
                    senal.get("activo", "SIN_ACTIVO"),
                    "| D75:",
                    "SI" if d75_alcanzado else "NO",
                    "| RZ:",
                    int(bool(senal.get(
                        "d75_es_reaccion_zona", False
                    ))),
                    "| V3OP:",
                    int(bool(senal.get(
                        "d75_v3_operar_sombra", False
                    ))),
                    "| ALC:",
                    int(bool(senal.get(
                        "d75_tendencia_alcista", False
                    ))),
                    "| CAL:",
                    int(bool(senal.get(
                        "d75_mercado_limpio_normal", False
                    ))),
                    "| DIR:",
                    int(bool(senal.get(
                        "d75_modo_directa", False
                    ))),
                    "| VM:",
                    int(bool(senal.get(
                        "d75_validacion_mercado", False
                    ))),
                    "| D75_OK:",
                    int(bool(senal.get(
                        "d75_cumple", False
                    ))),
                    "| CORE4:",
                    "SI" if core4_alcanzado else "NO",
                    "| MATCH:",
                    int(bool(senal.get(
                        "core4_match_previo", False
                    ))),
                    "| R:",
                    "{}{}{}{}".format(
                        int(bool(senal.get(
                            "core4_r1_previo", False
                        ))),
                        int(bool(senal.get(
                            "core4_r2_previo", False
                        ))),
                        int(bool(senal.get(
                            "core4_r4_previo", False
                        ))),
                        int(bool(senal.get(
                            "core4_r6_previo", False
                        ))),
                    ),
                    "| INV_D:",
                    int(bool(senal.get(
                        "core4_invalidacion_dura_previa", False
                    ))),
                    "| INV_S:",
                    int(bool(senal.get(
                        "core4_invalidacion_selectiva_previa",
                        False,
                    ))),
                    "| ELEG:",
                    int(bool(senal.get(
                        "core4_elegible_estructural_previo",
                        False,
                    ))),
                    "| RESC:",
                    int(bool(senal.get(
                        "core4_elegible_rescate_previo",
                        False,
                    ))),
                    "| FINAL:",
                    decision_cerebro,
                    "| AUT:",
                    senal.get("origen_autoridad", ""),
                )

            if decision_cerebro == "NO_OPERAR":

                estado.metricas_ronda[
                    "cerebro_no_operar"
                ] += 1

                print(
                    "SEÑAL BLOQUEADA POR "
                    "CEREBRO ÚNICO:",
                    senal.get(
                        "activo",
                        ""
                    ),
                    senal.get(
                        "patron",
                        ""
                    )
                )

                continue

            # Una decisión desconocida nunca
            # debe llegar al broker.
            if decision_cerebro not in [
                "OPERAR",
                "OPERAR_CON_PROTOCOLO"
            ]:

                estado.metricas_ronda[
                    "cerebro_sin_autorizacion"
                ] += 1

                print(
                    "SEÑAL SIN AUTORIZACIÓN VÁLIDA:",
                    senal.get(
                        "activo",
                        ""
                    ),
                    "| decisión:",
                    decision_cerebro
                    or "VACÍA"
                )

                continue

            # ======================================
            # OPERAR CON PROTOCOLO
            # ======================================
            # Esta señal nunca puede abrirse
            # directamente.
            #
            # Debe pasar obligatoriamente
            # por pendientes.
            if (
                decision_cerebro
                == "OPERAR_CON_PROTOCOLO"
            ):

                protocolo_sugerido = str(
                    senal.get(
                        "protocolo_sugerido",
                        "",
                    )
                    or ""
                ).upper().strip()

                # PROTOCOLO_RUPTURA_RESISTENCIA permanece
                # exclusivamente en sombra por contrato actual.
                # No puede producir una entrada productiva, por lo
                # que no debe consumir la cola operativa LIVE ni
                # tiempo crítico de procesar_senales_pendientes().
                if (
                    protocolo_sugerido
                    == "PROTOCOLO_RUPTURA_RESISTENCIA"
                ):
                    print(
                        "SEÑAL SOLO SOMBRA — "
                        "NO ENCOLADA EN LIVE:",
                        senal.get("activo", ""),
                        "| protocolo:",
                        protocolo_sugerido,
                    )
                    continue

                estado.metricas_ronda[
                    "senales_aprobadas"
                ] += 1

                estado.metricas_ronda[
                    "autorizadas_protocolo"
                ] += 1

                motivo = (
                    motivo_pendiente_por_accion_precio(
                        senal
                    )
                )

                if (
                    not motivo
                    or motivo
                    == "ENTRADA_NORMAL"
                ):
                    motivo = (
                        "CEREBRO_UNICO_"
                        "REQUIERE_PROTOCOLO"
                    )

                senal[
                    "requiere_protocolo_cerebro"
                ] = True

                senal[
                    "protocolo_confirmado"
                ] = False

                guardar_senal_pendiente(
                    senal,
                    motivo
                )

                print(
                    "SEÑAL ENVIADA A PROTOCOLO:",
                    senal.get(
                        "activo",
                        ""
                    ),
                    "| motivo:",
                    motivo
                )

                time.sleep(0.02)
                continue

            # ======================================
            # OPERAR — EJECUCIÓN DIRECTA
            # ======================================
            # El Cerebro Único ya evaluó:
            #
            # - estrategia
            # - mercado
            # - Price Action
            # - confianza
            # - riesgo
            #
            # bot.py no vuelve a decidir ni
            # envía esta señal a protocolo.
            estado.metricas_ronda[
                "senales_aprobadas"
            ] += 1

            estado.metricas_ronda[
                "autorizadas_directa"
            ] += 1

            senal[
                "requiere_protocolo_cerebro"
            ] = False

            senal[
                "protocolo_confirmado"
            ] = False

            if abrir_operacion(
                senal
            ):

                estado.metricas_ronda[
                    "entradas_abiertas"
                ] += 1

                abiertas_ahora += 1

                operaciones_desde_resumen_mercado += 1

            else:

                estado.metricas_ronda[
                    "directas_no_ejecutadas"
                ] += 1

                print(
                    "OPERACIÓN DIRECTA "
                    "NO EJECUTADA:",
                    senal.get(
                        "activo",
                        ""
                    ),
                    "| decisión:",
                    decision_cerebro
                )

            time.sleep(0.02)

        if abiertas_ahora > 0:

            print(
                "Operaciones abiertas "
                "en esta ronda:",
                abiertas_ahora
            )

            ultima_apertura_confirmada_practice = time.monotonic()

        # Reporte observacional: muestra la causa visible de no abrir
        # ordenes en esta ronda. Nunca altera el permiso del Cerebro.
        if abiertas_ahora == 0:
            from diagnostico_inactividad_practice import (
                resumen_inactividad,
                texto_inactividad,
            )
            resumen_no_trade = resumen_inactividad(
                estado.metricas_ronda,
                len(senales),
                abiertas_ahora,
                memoria_oficial_estado=diagnostico_memoria["estado"],
                segundos_sin_apertura=int(
                    time.monotonic() - ultima_apertura_confirmada_practice
                ),
            )
            print(texto_inactividad(resumen_no_trade), flush=True)

        # ==========================================
        # RESUMEN DE MERCADO CADA 5 OPERACIONES
        # ==========================================
        if (
            operaciones_desde_resumen_mercado
            >= 5
        ):

            print(
                "\n===== RESUMEN DE MERCADO "
                "CADA 5 OPERACIONES ====="
            )

            print(
                "Tendencias:",
                "ALCISTA",
                resumen_mercado[
                    "TENDENCIA_ALCISTA"
                ],
                "| BAJISTA",
                resumen_mercado[
                    "TENDENCIA_BAJISTA"
                ],
                "| RANGO",
                resumen_mercado[
                    "RANGO"
                ]
            )

            print(
                "Calidad:",
                "LIMPIO",
                resumen_mercado[
                    "LIMPIO"
                ],
                "| NORMAL",
                resumen_mercado[
                    "NORMAL"
                ],
                "| SUCIO",
                resumen_mercado[
                    "SUCIO"
                ],
                "| CAOTICO",
                resumen_mercado[
                    "CAOTICO"
                ]
            )

            operaciones_desde_resumen_mercado = 0

            # D7.6F — reporte centralizado fuera de ventana.

        estado_ronda_d76f = "COMPLETADA"
        time.sleep(0.25)


if __name__ == "__main__":
    main()
