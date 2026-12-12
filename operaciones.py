import time
import math
import queue
import threading
import json
from datetime import datetime, timezone

import estado
from config import (
    MONTO_BASE,
    TIEMPO_EXPIRACION,
    CANDLE_TIME,
    VENTANA_ENTRADA_INICIO,
    VENTANA_ENTRADA_FIN,
    MARGEN_ENVIO_IQ_SEGUNDOS,
    HISTORIAL_CSV,
    MODO_CUENTA,
)
from historial import (
    guardar_operaciones_pendientes,
    asegurar_historial_csv,
    guardar_historial,
    actualizar_historial_cierre,
)
from validaciones_estrategia import registrar_zona_operada
from motor_aprendizaje_historico import evaluar_salud_prospectiva_fuente


def normalizar_resultado(resultado):
    try:
        resultado = round(float(resultado), 2)
        if not math.isfinite(resultado):
            return None
        print(
            "RESULTADO BRUTO IQ:",
            resultado
        )
        if resultado > MONTO_BASE * 1.2:
            return round(MONTO_BASE * 0.87, 2)

        if resultado < -MONTO_BASE:
            return -MONTO_BASE

        return resultado

    except Exception:
        return None
# ============================================================
# PASO 5.5C — AUDITORÍA DE LA ORDEN REAL DEVUELTA POR IQ
# ============================================================

def obtener_auditoria_orden_async(
    order_id,
    timeout=1.2,
):
    inicio = time.time()

    while time.time() - inicio < timeout:
        try:
            datos = estado.Iq.get_async_order(
                int(order_id)
            )

            if datos is not None:
                return datos

        except Exception:
            pass

        time.sleep(0.05)

    return None

def _paridad_causal_sigue_vigente(
    timestamp_servidor, monotonic_inicio, monotonic_actual,
    vela_cerrada_esperada,
):
    """Defensa previa a buy: la latencia local no puede caducar la señal.

    La muestra inicial procede del reloj IQ (o su fallback ya existente).
    Se extrapola con monotonic: no añade llamadas de red ni altera
    umbrales/ventanas. Ante datos invalidos se bloquea el envio.
    """
    try:
        servidor = float(timestamp_servidor)
        transcurrido = float(monotonic_actual) - float(monotonic_inicio)
        if (not math.isfinite(servidor) or not math.isfinite(transcurrido)
                or servidor <= 0 or transcurrido < 0):
            return False
        ahora_estimado = servidor + transcurrido
        segundo = int(ahora_estimado % CANDLE_TIME)
        ultimo = VENTANA_ENTRADA_FIN - MARGEN_ENVIO_IQ_SEGUNDOS
        ultima_cerrada = (int(ahora_estimado // CANDLE_TIME) - 1) * CANDLE_TIME
        return (
            VENTANA_ENTRADA_INICIO <= segundo < ultimo
            and ultima_cerrada == vela_cerrada_esperada
        )
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False


def abrir_operacion(senal):
    # Modo de captura prospectiva: impedimento absoluto antes de consultar
    # relojes, broker, dinero, historial o permisos del Cerebro.
    # Solo se activa mediante opt-in explicito por variable de entorno.
    import os
    if os.getenv("BOOTIQ_SOLO_OBSERVACION") == "1":
        print("SOMBRA SIN ORDEN | apertura denegada por BOOTIQ_SOLO_OBSERVACION", flush=True)
        return False
    # Prohibir el envio de una señal contra un nivel historico fuerte
    # sin ruptura confirmada, aun si otra autoridad otorga puntuacion.
    # La guardia solo actua cuando estrategia.py dejo evidencia causal.
    if senal.get("bloqueo_barrera_historica_fuerte") is True:
        print("ORDEN BLOQUEADA: barrera historica fuerte sin ruptura", flush=True)
        return False
    # ==========================================
    # AUTORIZACIÓN FINAL DEL CEREBRO ÚNICO
    # ==========================================
    decision_cerebro = str(
        senal.get("cerebro_unico_decision", "")
    ).upper().strip()

    protocolo_confirmado = bool(
        senal.get("protocolo_confirmado", False)
    )

    if decision_cerebro == "NO_OPERAR":
        print(
            "OPERACIÓN BLOQUEADA POR CEREBRO ÚNICO:",
            senal.get("activo", ""),
            "| decisión: NO_OPERAR"
        )
        return False

    if decision_cerebro not in [
        "OPERAR",
        "OPERAR_CON_PROTOCOLO"
    ]:
        print(
            "OPERACIÓN BLOQUEADA: DECISIÓN INVÁLIDA O VACÍA:",
            senal.get("activo", ""),
            "| decisión:",
            decision_cerebro or "VACÍA"
        )
        return False

    if (
        decision_cerebro == "OPERAR_CON_PROTOCOLO"
        and not protocolo_confirmado
    ):
        print(
            "OPERACIÓN BLOQUEADA: PROTOCOLO NO CONFIRMADO:",
            senal.get("activo", "")
        )
        return False

    # Paridad semántica LIVE ↔ BACKTEST.
    # Solo trazabilidad; no modifica autorización ni ejecución.
    estado_operacion = (
        "OPERADA_PROTOCOLO"
        if decision_cerebro == "OPERAR_CON_PROTOCOLO"
        else "OPERADA_DIRECTA"
    )

    activo = str(
        senal.get("activo", "")
    ).strip()
    
    direccion = str(
        senal.get("direccion", "")
    ).lower().strip()
    
    tipo = str(
        senal.get("tipo", "turbo")
    ).lower().strip()
    
    puntaje = senal.get("puntaje", 0)
    patron = senal.get("patron", "")
    rsi = senal.get("rsi", "")
    razon = senal.get("razon", "")
    if not activo:
        print("OPERACIÓN NO ENVIADA: ACTIVO VACÍO")
        return False
    
    if direccion not in ["call", "put"]:
        print(
            "OPERACIÓN NO ENVIADA: DIRECCIÓN INVÁLIDA:",
            direccion or "VACÍA"
        )
        return False
    
    if tipo not in ["turbo", "binary", "digital"]:
        print(
            "OPERACIÓN NO ENVIADA: TIPO NO SOPORTADO:",
            tipo or "VACÍO"
        )
        return False
        # ============================================================
    # F5.7-A — PARIDAD TEMPORAL BACKTEST ↔ LIVE
    # ============================================================
    #
    # BACKTEST entra al cierre de la vela de entrada.
    #
    # LIVE solo puede enviar la orden inmediatamente después
    # de que esa misma vela haya cerrado.
    #
    # Este bloque NO decide estrategia.
    # Solo impide ejecutar una autorización que ya quedó vieja.
    # ============================================================

     # Usar primero el reloj del broker.
    # La expiración de IQ se calcula contra este reloj,
    # no contra el reloj local de Windows.
    monotonic_paridad_inicio = time.monotonic()
    try:
        ahora_paridad = float(
            estado.Iq.get_server_timestamp()
        )

        if ahora_paridad <= 0:
            raise ValueError(
                "timestamp IQ inválido"
            )

    except Exception:
        # Fallback únicamente si IQ no expone temporalmente
        # el reloj del servidor.
        ahora_paridad = time.time()

    segundo_paridad = int(
        ahora_paridad % CANDLE_TIME
    )
    ultimo_segundo_envio = (
        VENTANA_ENTRADA_FIN
        - MARGEN_ENVIO_IQ_SEGUNDOS
    )

    if not (
        VENTANA_ENTRADA_INICIO
        <= segundo_paridad
        < ultimo_segundo_envio
    ):
        print(
            "OPERACIÓN NO ENVIADA POR PARIDAD TEMPORAL:",
            activo,
            "| segundo:",
            segundo_paridad,
            "| ventana:",
            VENTANA_ENTRADA_INICIO,
            "-",
            ultimo_segundo_envio - 1,
        )
        return False

    # La última vela cerrada que LIVE debería estar ejecutando.
    vela_cerrada_esperada = (
        int(ahora_paridad // CANDLE_TIME) - 1
    ) * CANDLE_TIME

    if decision_cerebro == "OPERAR_CON_PROTOCOLO":
        vela_referencia = senal.get(
            "protocolo_live_vela_entrada_from"
        )

        ruta_paridad = "PROTOCOLO"

    else:
        vela_referencia = senal.get(
            "vela_senal_from"
        )

        ruta_paridad = "DIRECTA"

    try:
        vela_referencia = int(
            float(vela_referencia)
        )
    except (TypeError, ValueError):
        vela_referencia = 0

    if vela_referencia <= 0:
        print(
            "OPERACIÓN NO ENVIADA POR PARIDAD:",
            activo,
            "| ruta:",
            ruta_paridad,
            "| falta timestamp de vela de entrada",
        )
        return False

    if vela_referencia != vela_cerrada_esperada:
        print(
            "OPERACIÓN NO ENVIADA POR VELA OBSOLETA:",
            activo,
            "| ruta:",
            ruta_paridad,
            "| vela señal/confirmación:",
            vela_referencia,
            "| última cerrada esperada:",
            vela_cerrada_esperada,
            "| segundo:",
            segundo_paridad,
        )
        return False
    from utils import segundo_actual

    # No consultar balance en la ruta crítica de envío.
    # Esta lectura no participa en autorización, monto ni riesgo
    # y puede bloquear la orden después de haber validado timing.
    balance_antes = None

    # Condicion absoluta del proyecto: NUNCA REAL.
    # La conexion y la reconexion ya verifican PRACTICE, pero la cuenta
    # puede cambiar entre esa verificacion y este envio. Comprobar
    # todas las autoridades, no solo bootstrap; revalidar tiempo despues.
    from bootstrap_practice import cuenta_practice_verificada
    if not cuenta_practice_verificada(getattr(estado, "Iq", None)):
        print("ORDEN BLOQUEADA: cuenta PRACTICE no confirmada", flush=True)
        return False

    # F9: defensa final compartida por la entrada directa y la
    # pendiente. Las comprobaciones previas pueden quedar obsoletas
    # antes del envío, por eso el límite se revalida aquí.
    # No se consulta balance ni se cambia la ventana de entrada.
    # Cupo de 20 aperturas confirmadas: defensa final compartida por
    # entradas directas y protocolos. Ninguna orden 21 llega al broker.
    from control_bloques_20_practice import admite_apertura, registrar_apertura
    if not admite_apertura():
        print("BLOQUE20 PRACTICE: cupo completo, orden no enviada", flush=True)
        return False
    from config import MAX_OPERACIONES_ABIERTAS
    from utils import contar_operaciones_activas, activo_con_operacion_activa
    if contar_operaciones_activas() >= MAX_OPERACIONES_ABIERTAS:
        print("OPERACION BLOQUEADA POR CAPACIDAD LIVE:", activo, flush=True)
        return False
    if activo_con_operacion_activa(activo):
        print("OPERACION BLOQUEADA POR ACTIVO YA ABIERTO:", activo, flush=True)
        return False

    # Verificar de nuevo despues de los controles que pueden bloquear,
    # en especial la comprobacion de cuenta PRACTICE de bootstrap.
    # No consulta IQ: solo descarta una vela/ventana caducada.
    if not _paridad_causal_sigue_vigente(
        ahora_paridad, monotonic_paridad_inicio, time.monotonic(),
        vela_cerrada_esperada,
    ):
        print(
            "OPERACION NO ENVIADA: PARIDAD CADUCADA ANTES DE BUY:",
            activo, "| vela:", vela_referencia, flush=True,
        )
        return False

    # Medir desde el inicio del envío al broker, después de las
    # verificaciones PRACTICE/cupo/paridad. No cambiar el permiso de entrada.
    segundo_antes = segundo_actual()
    tiempo_antes = time.time()
    try:
        if tipo in ["turbo", "binary"]:
            check, order_id = estado.Iq.buy(
                MONTO_BASE,
                activo,
                direccion,
                TIEMPO_EXPIRACION
            )

        elif tipo == "digital":
            check, order_id = estado.Iq.buy_digital_spot_v2(
                activo,
                MONTO_BASE,
                direccion,
                TIEMPO_EXPIRACION
            )

        else:
            print("Tipo no soportado:", tipo)
            return False

        if not check:
            print(
                "Operación rechazada:",
                activo,
                tipo
            )
            estado.cooldown_activos[
                activo
            ] = time.time()
            return False
        # Contabilizar en el MISMO instante de confirmacion IQ,
        # antes de grabar el CSV. Si luego falla persistencia, el
        # cupo sigue cerrado (nunca se envian ordenes adicionales).
        registrar_apertura(order_id)

        
        
        # ============================================================
        # PASO 5.5C — INSTANTE REAL DE RESPUESTA DE IQ
        # ============================================================
        
        segundo_despues = segundo_actual()
        tiempo_despues = time.time()
        
        demora_envio = round(
            tiempo_despues - tiempo_antes,
            3
        )
        
        order_id_original = order_id
        
        # No bloquear la ruta crítica esperando get_async_order().
        # IQ ya confirmó la apertura mediante check/order_id.
        # Esta consulta era únicamente diagnóstica y podía consumir
        # hasta 1.2 s antes de procesar la siguiente candidata.
        orden_async_5_5c = None
        
        order_id = str(order_id_original)
        # ============================================================
        # PASO 5.5C — PERSISTIR RESPUESTA REAL DE IQ
        # ============================================================
        
        if orden_async_5_5c is None:
            auditoria_orden_iq_json = ""
        else:
            try:
                auditoria_orden_iq_json = json.dumps(
                    orden_async_5_5c,
                    ensure_ascii=False,
                    default=str,
                )
            except Exception:
                auditoria_orden_iq_json = str(
                    orden_async_5_5c
                )
        # ============================================================
        # PASO 5.5C — MOSTRAR ESTRUCTURA REAL DE LA ORDEN
        # ============================================================
        
        if orden_async_5_5c is None:
            print(
                "AUDITORIA 5.5C ORDEN IQ:",
                activo,
                "| order_id:",
                order_id,
                "| datos: NO_DISPONIBLES",
            )
        
        else:
            print(
                "AUDITORIA 5.5C ORDEN IQ:",
                activo,
                "| order_id:",
                order_id,
                "| tipo dato:",
                type(
                    orden_async_5_5c
                ).__name__,
            )
        
            if isinstance(
                orden_async_5_5c,
                dict,
            ):
                print(
                    "AUDITORIA 5.5C CLAVES IQ:",
                    activo,
                    "|",
                    list(
                        orden_async_5_5c.keys()
                    ),
                )
        
            print(
                "AUDITORIA 5.5C DATOS IQ:",
                activo,
                "|",
                orden_async_5_5c,
            )
        if segundo_despues > (
            VENTANA_ENTRADA_FIN
            - MARGEN_ENVIO_IQ_SEGUNDOS
        ):
            print(
                "ADVERTENCIA: respuesta de orden posterior "
                "al margen de entrada:",
                activo,
                "| segundo antes:",
                segundo_antes,
                "| segundo después:",
                segundo_despues,
                "| demora:",
                demora_envio
            )
        
        op = {
            "order_id": order_id,
            "estado_operacion": estado_operacion,
            "activo": activo,
            "tipo": tipo,
            "direccion": direccion,
            "puntaje": puntaje,
            "patron": patron,
            "rsi": rsi,
            "razon": razon,

            # D8-E8 — CONTEXTO PRE-ENTRADA
            # Solo telemetria. No participa en decisiones.
            "prioridad": senal.get("prioridad", ""),
            "score_final": senal.get("score_final", ""),
            "consenso": senal.get("consenso", ""),
            "nivel_consenso": senal.get("nivel_consenso", ""),
            "calidad": senal.get("calidad", ""),

            "tipo_mercado": senal.get("tipo_mercado", ""),
            "calidad_mercado": senal.get("calidad_mercado", ""),
            "score_mercado": senal.get("score_mercado", ""),
            "regimen_mercado": senal.get("regimen_mercado", ""),
            "razon_regimen": senal.get("razon_regimen", ""),
            "estado_tendencia": senal.get("estado_tendencia", ""),
            "fuerza_tendencia": senal.get("fuerza_tendencia", ""),
            "direccion_tendencia": senal.get(
                "direccion_tendencia",
                "",
            ),

            "accion_precio": senal.get("accion_precio", ""),
            "pa_tipo": senal.get("pa_tipo", ""),
            "pa_direccion": senal.get("pa_direccion", ""),
            "pa_fuerza": senal.get("pa_fuerza", ""),

            "tipo_setup": senal.get("tipo_setup", ""),
            "calidad_setup": senal.get("calidad_setup", ""),
            "modo_entrada_setup": senal.get(
                "modo_entrada_setup",
                "",
            ),
            "familia_setup": senal.get("familia_setup", ""),
            "subtipo_setup": senal.get("subtipo_setup", ""),
            "nivel_setup": senal.get("nivel_setup", ""),

            # D8-E6 — TRAZABILIDAD REAL DEL PROTOCOLO LIVE
            "protocolo_sugerido": senal.get(
                "protocolo_sugerido",
                "",
            ),
            "protocolo_live_tipo": senal.get(
                "tipo_protocolo_live",
                senal.get(
                    "protocolo_live_sombra_tipo",
                    "",
                ),
            ),
            "protocolo_live_estado": senal.get(
                "protocolo_live_sombra_estado",
                "",
            ),
            "accion_confirmacion_ia": senal.get(
                "accion_confirmacion_ia",
                "",
            ),
            "protocolo_espera_velas": senal.get(
                "protocolo_live_sombra_espera",
                -1,
            ),
            "protocolo_espera_timestamp": senal.get(
                "protocolo_live_espera_timestamp",
                -1,
            ),
            "motivo_confirmacion_protocolo_live": senal.get(
                "motivo_confirmacion_protocolo_live",
                "",
            ),
            "decision_post_protocolo": senal.get(
                "decision_post_protocolo",
                "",
            ),
            "probabilidad_post_protocolo": senal.get(
                "probabilidad_post_protocolo",
                "",
            ),
            "muestra_post_protocolo": senal.get(
                "muestra_post_protocolo",
                "",
            ),
            "confiabilidad_post_protocolo": senal.get(
                "confiabilidad_post_protocolo",
                "",
            ),

            # C-C2 LIVE — identidad exacta producida por
            # motor_protocolos. Solo persistencia/auditoría.
            "auditoria_protocolo_tipo": senal.get(
                "auditoria_protocolo_tipo",
                "",
            ),
            "auditoria_protocolo_subtipo": senal.get(
                "auditoria_protocolo_subtipo",
                "",
            ),
            "auditoria_protocolo_familia": senal.get(
                "auditoria_protocolo_familia",
                "",
            ),
            "auditoria_protocolo_operada": senal.get(
                "auditoria_protocolo_operada",
                False,
            ),
            "auditoria_protocolo_idx_senal": senal.get(
                "auditoria_protocolo_idx_senal",
                -1,
            ),
            "auditoria_protocolo_idx_entrada": senal.get(
                "auditoria_protocolo_idx_entrada",
                -1,
            ),
            "auditoria_protocolo_espera_velas": senal.get(
                "auditoria_protocolo_espera_velas",
                -1,
            ),
            "auditoria_protocolo_motivo": senal.get(
                "auditoria_protocolo_motivo",
                "",
            ),
            "auditoria_protocolo_riesgo": senal.get(
                "auditoria_protocolo_riesgo",
                "",
            ),
            "auditoria_protocolo_nivel_riesgo": senal.get(
                "auditoria_protocolo_nivel_riesgo",
                "",
            ),
            "auditoria_protocolo_indice_confirmacion": senal.get(
                "auditoria_protocolo_indice_confirmacion",
                "",
            ),
            "auditoria_protocolo_nivel_confirmacion": senal.get(
                "auditoria_protocolo_nivel_confirmacion",
                "",
            ),
            "auditoria_protocolo_accion_confirmacion": senal.get(
                "auditoria_protocolo_accion_confirmacion",
                "",
            ),
            "auditoria_protocolo_tipo_mercado": senal.get(
                "auditoria_protocolo_tipo_mercado",
                "",
            ),
            "auditoria_protocolo_tendencia": senal.get(
                "auditoria_protocolo_tendencia",
                "",
            ),
            "auditoria_protocolo_pa_tipo": senal.get(
                "auditoria_protocolo_pa_tipo",
                "",
            ),
            "auditoria_protocolo_probabilidad": senal.get(
                "auditoria_protocolo_probabilidad",
                "",
            ),

            "hora_apertura": time.time(),

            # Capacidad LIVE: una posición TURBO de N minutos
            # deja de ocupar slot en el límite de vela que IQ
            # usa como expiration_time, aunque su resultado aún
            # no haya sido recuperado localmente.
            "expiracion_iq": (
                (
                    int(
                        ahora_paridad
                        // CANDLE_TIME
                    )
                    + max(
                        1,
                        int(
                            (
                                (
                                    TIEMPO_EXPIRACION
                                    * 60
                                )
                                + CANDLE_TIME
                                - 1
                            )
                            // CANDLE_TIME
                        ),
                    )
                )
                * CANDLE_TIME
            ),

            "balance_antes": balance_antes,
            "segundo_entrada": segundo_despues,
            "demora_envio": demora_envio,
            # ==========================================
            # PASO 5.5C — PARIDAD DE EJECUCIÓN
            # ==========================================
            
            "tiempo_envio_inicio": tiempo_antes,
            "tiempo_respuesta_iq": tiempo_despues,
            
            "segundo_antes": segundo_antes,
            "segundo_entrada": segundo_despues,
            
            "vela_confirmacion_from": senal.get(
                "protocolo_live_vela_entrada_from"
            ),
            
            "precio_confirmacion_close": senal.get(
                "protocolo_live_vela_entrada_close"
            ),
            
            "precio_confirmacion_open": senal.get(
                "protocolo_live_vela_entrada_open"
            ),
            
            "precio_confirmacion_high": senal.get(
                "protocolo_live_vela_entrada_high"
            ),
            
            "precio_confirmacion_low": senal.get(
                "protocolo_live_vela_entrada_low"
            ),
            "tiempo_expiracion": TIEMPO_EXPIRACION,

            "auditoria_orden_iq_json": (
                auditoria_orden_iq_json
            ),
        }
        
        estado.operaciones_abiertas.append(op)
        guardar_operaciones_pendientes()

        try:
            if "precio_zona" in senal and "vol" in senal:
                registrar_zona_operada(
                    activo,
                    direccion,
                    senal["precio_zona"],
                    senal["vol"]
                )
        except Exception:
            pass

        # guardar_historial() asegura y valida el CSV
        # internamente. Evitamos repetir esa lectura/reescritura
        # completa antes de cada append.

        # ==================================================
        # D8-R6C — FUENTES V3 SOLO PARA TELEMETRIA
        # ==================================================

        fuente_principal_v3 = senal.get(
            "fuente_probabilidad_principal",
            {},
        )

        if not isinstance(
            fuente_principal_v3,
            dict,
        ):
            fuente_principal_v3 = {}

        fuente_respaldo_v3 = senal.get(
            "fuente_probabilidad_respaldo",
            {},
        )

        if not isinstance(
            fuente_respaldo_v3,
            dict,
        ):
            fuente_respaldo_v3 = {}

        # ==================================================
        # D8-R8B — SALUD PROSPECTIVA FUERA DE RUTA CRITICA
        # ==================================================
        # Esta medición es exclusivamente shadow y recorría todo
        # historial_bot.csv después de cada orden aceptada. No puede
        # bloquear el procesamiento de otra candidata de la misma
        # ronda. Conservamos el esquema con valores vacíos.
        salud_fuente_v3 = {
            "salud_fuente_n": 0,
            "salud_fuente_wins": 0,
            "salud_fuente_losses": 0,
            "salud_fuente_wr": "",
            "salud_fuente_prob_historica": "",
            "salud_fuente_delta_pp": "",
            "salud_fuente_ultimas5_wr": "",
            "salud_fuente_ultimas10_wr": "",
        }

        # F5: solo lectura de snapshot ya calculado en estrategia.
        # Nunca usar velas posteriores ni volver a calcular indicadores.
        indicadores_fase5 = senal.get(
            "indicadores_tecnicos_snapshot_fase5"
        )
        if not isinstance(indicadores_fase5, dict):
            indicadores_fase5 = {}

        # Un solo instante UTC con zona horaria para la apertura:
        # evita dos relojes divergentes y permite particiones temporales
        # prospectivas. Es el registro local, NO un fill de IQ.
        fecha_registro_utc = datetime.now(timezone.utc).isoformat()
        guardar_historial({
            "fecha": fecha_registro_utc,
            # R9-14: telemetria del mismo registro, sin recalculo.
            "fecha_apertura_registro_local_utc": fecha_registro_utc,
            "estado": "ABIERTA",
            "order_id": order_id,
            # Evidencia del modo CONFIGURADO (no reemplaza verificar IQ).
            "modo_cuenta_configurado": MODO_CUENTA,
            "estado_operacion": estado_operacion,
            "activo": activo,
            "tipo": tipo,
            "direccion": direccion,
        
            "puntaje": puntaje,
            "patron": patron,
            # Conservar el RSI antiguo de la senal si existe; de lo
            # contrario usar exclusivamente el snapshot pre-entrada.
            "rsi": (
                rsi if rsi not in (None, "")
                else indicadores_fase5.get("rsi", "")
            ),
            "ema9": indicadores_fase5.get("ema9", ""),
            "ema21": indicadores_fase5.get("ema21", ""),
            "bb_superior": indicadores_fase5.get("bb_superior", ""),
            "bb_media": indicadores_fase5.get("bb_media", ""),
            "bb_inferior": indicadores_fase5.get("bb_inferior", ""),
            "precio_cierre_indicadores": indicadores_fase5.get("ultima_close", ""),
            "razon": razon,
        
            # D8-E8 — CONTEXTO PRE-ENTRADA
            # Solo telemetria. No participa en decisiones.
            "prioridad": senal.get("prioridad", ""),
            "score_final": senal.get("score_final", ""),
            "consenso": senal.get("consenso", ""),
            "nivel_consenso": senal.get("nivel_consenso", ""),
            "calidad": senal.get("calidad", ""),

            "tipo_mercado": senal.get("tipo_mercado", ""),
            "calidad_mercado": senal.get("calidad_mercado", ""),
            "score_mercado": senal.get("score_mercado", ""),
            "regimen_mercado": senal.get("regimen_mercado", ""),
            "razon_regimen": senal.get("razon_regimen", ""),
            "estado_tendencia": senal.get("estado_tendencia", ""),
            "fuerza_tendencia": senal.get("fuerza_tendencia", ""),
            "direccion_tendencia": senal.get(
                "direccion_tendencia",
                "",
            ),

            "accion_precio": senal.get("accion_precio", ""),
            "pa_tipo": senal.get("pa_tipo", ""),
            "pa_direccion": senal.get("pa_direccion", ""),
            "pa_fuerza": senal.get("pa_fuerza", ""),

            "tipo_setup": senal.get("tipo_setup", ""),
            "calidad_setup": senal.get("calidad_setup", ""),
            "modo_entrada_setup": senal.get(
                "modo_entrada_setup",
                "",
            ),
            "familia_setup": senal.get("familia_setup", ""),
            "subtipo_setup": senal.get("subtipo_setup", ""),
            "nivel_setup": senal.get("nivel_setup", ""),

            "resultado": "",

            # ==========================================
            # D7.7C — TRAZABILIDAD DEL CEREBRO
            # ==========================================
            # Solo auditoria. No cambia ejecucion.

            "origen_autoridad": senal.get(
                "origen_autoridad",
                "SIN_DATOS",
            ),

            "decision_sombra_origen": senal.get(
                "decision_sombra_origen",
                "",
            ),

            "core4_rescate": senal.get(
                "core4_rescate",
                False,
            ),

            "core4_reglas": senal.get(
                "core4_reglas",
                "",
            ),

            "directa_ruta_validada": senal.get(
                "directa_ruta_validada",
                False,
            ),

            "validacion_mercado_ok": senal.get(
                "validacion_mercado_ok",
                "",
            ),

            "razon_validacion_mercado": senal.get(
                "razon_validacion_mercado",
                "",
            ),

            # Fase 4.9: evidencia PA y riesgos base al momento de entrada.
            # Telemetria solamente; no participa en decisiones.
            "validacion_accion_precio_ok": senal.get(
                "validacion_accion_precio_ok", ""
            ),
            "razon_validacion_accion_precio": senal.get(
                "razon_validacion_accion_precio", ""
            ),
            "riesgos_base": senal.get("riesgos_base", ""),
            "auditoria_riesgo_compuesto_json": (
                json.dumps(senal["auditoria_riesgo_compuesto"], ensure_ascii=False, sort_keys=True)
                if isinstance(senal.get("auditoria_riesgo_compuesto"), dict)
                else ""
            ),


            # ==========================================
            # D8-E6 — TRAZABILIDAD REAL PROTOCOLO LIVE
            # Solo auditoría. No cambia ninguna decisión.
            # ==========================================

            "protocolo_sugerido": senal.get(
                "protocolo_sugerido",
                "",
            ),

            "protocolo_live_tipo": senal.get(
                "tipo_protocolo_live",
                senal.get(
                    "protocolo_live_sombra_tipo",
                    "",
                ),
            ),

            "protocolo_live_estado": senal.get(
                "protocolo_live_sombra_estado",
                "",
            ),

            "accion_confirmacion_ia": senal.get(
                "accion_confirmacion_ia",
                "",
            ),

            "protocolo_espera_velas": senal.get(
                "protocolo_live_sombra_espera",
                -1,
            ),

            "protocolo_espera_timestamp": senal.get(
                "protocolo_live_espera_timestamp",
                -1,
            ),

            "motivo_confirmacion_protocolo_live": senal.get(
                "motivo_confirmacion_protocolo_live",
                "",
            ),

            "decision_post_protocolo": senal.get(
                "decision_post_protocolo",
                "",
            ),

            "probabilidad_post_protocolo": senal.get(
                "probabilidad_post_protocolo",
                "",
            ),

            "muestra_post_protocolo": senal.get(
                "muestra_post_protocolo",
                "",
            ),

            "confiabilidad_post_protocolo": senal.get(
                "confiabilidad_post_protocolo",
                "",
            ),

            # C-C2 LIVE — identidad exacta producida por
            # motor_protocolos. Solo persistencia/auditoría.
            "auditoria_protocolo_tipo": senal.get(
                "auditoria_protocolo_tipo",
                "",
            ),
            "auditoria_protocolo_subtipo": senal.get(
                "auditoria_protocolo_subtipo",
                "",
            ),
            "auditoria_protocolo_familia": senal.get(
                "auditoria_protocolo_familia",
                "",
            ),
            "auditoria_protocolo_operada": senal.get(
                "auditoria_protocolo_operada",
                False,
            ),
            "auditoria_protocolo_idx_senal": senal.get(
                "auditoria_protocolo_idx_senal",
                -1,
            ),
            "auditoria_protocolo_idx_entrada": senal.get(
                "auditoria_protocolo_idx_entrada",
                -1,
            ),
            "auditoria_protocolo_espera_velas": senal.get(
                "auditoria_protocolo_espera_velas",
                -1,
            ),
            "auditoria_protocolo_motivo": senal.get(
                "auditoria_protocolo_motivo",
                "",
            ),
            "auditoria_protocolo_riesgo": senal.get(
                "auditoria_protocolo_riesgo",
                "",
            ),
            "auditoria_protocolo_nivel_riesgo": senal.get(
                "auditoria_protocolo_nivel_riesgo",
                "",
            ),
            "auditoria_protocolo_indice_confirmacion": senal.get(
                "auditoria_protocolo_indice_confirmacion",
                "",
            ),
            "auditoria_protocolo_nivel_confirmacion": senal.get(
                "auditoria_protocolo_nivel_confirmacion",
                "",
            ),
            "auditoria_protocolo_accion_confirmacion": senal.get(
                "auditoria_protocolo_accion_confirmacion",
                "",
            ),
            "auditoria_protocolo_tipo_mercado": senal.get(
                "auditoria_protocolo_tipo_mercado",
                "",
            ),
            "auditoria_protocolo_tendencia": senal.get(
                "auditoria_protocolo_tendencia",
                "",
            ),
            "auditoria_protocolo_pa_tipo": senal.get(
                "auditoria_protocolo_pa_tipo",
                "",
            ),
            "auditoria_protocolo_probabilidad": senal.get(
                "auditoria_protocolo_probabilidad",
                "",
            ),

            # ==========================================
            # D8-R6C — TRAZABILIDAD V3
            # Solo auditoria. No cambia ejecucion.
            # ==========================================

            "probabilidad_v3": senal.get(
                "probabilidad_v3",
                senal.get(
                    "probabilidad_estimada",
                    fuente_principal_v3.get(
                        "probabilidad_ajustada",
                        "",
                    ),
                ),
            ),

            "muestra_probabilidad": senal.get(
                "muestra_probabilidad",
                fuente_principal_v3.get(
                    "total",
                    "",
                ),
            ),

            "wins_probabilidad": senal.get(
                "wins_probabilidad",
                fuente_principal_v3.get(
                    "wins",
                    "",
                ),
            ),

            "losses_probabilidad": senal.get(
                "losses_probabilidad",
                fuente_principal_v3.get(
                    "losses",
                    "",
                ),
            ),

            "confiabilidad_probabilidad": senal.get(
                "confiabilidad_probabilidad",
                fuente_principal_v3.get(
                    "confiabilidad",
                    "",
                ),
            ),

            "nivel_probabilidad_principal": senal.get(
                "nivel_probabilidad_principal",
                senal.get(
                    "directa_nivel_probabilidad",
                    fuente_principal_v3.get(
                        "nivel",
                        "",
                    ),
                ),
            ),

            "clave_probabilidad_principal": senal.get(
                "clave_probabilidad_principal",
                senal.get(
                    "directa_clave_probabilidad",
                    fuente_principal_v3.get(
                        "clave",
                        "",
                    ),
                ),
            ),

            "fuente_probabilidad_principal_json": json.dumps(
                fuente_principal_v3,
                ensure_ascii=False,
                default=str,
            ),

            "fuente_probabilidad_respaldo_json": json.dumps(
                fuente_respaldo_v3,
                ensure_ascii=False,
                default=str,
            ),

            # ==========================================
            # D8-R8B — SALUD PROSPECTIVA SOMBRA
            # ==========================================

            "salud_fuente_n": salud_fuente_v3.get(
                "salud_fuente_n",
                0,
            ),

            "salud_fuente_wins": salud_fuente_v3.get(
                "salud_fuente_wins",
                0,
            ),

            "salud_fuente_losses": salud_fuente_v3.get(
                "salud_fuente_losses",
                0,
            ),

            "salud_fuente_wr": salud_fuente_v3.get(
                "salud_fuente_wr",
                "",
            ),

            "salud_fuente_prob_historica": salud_fuente_v3.get(
                "salud_fuente_prob_historica",
                "",
            ),

            "salud_fuente_delta_pp": salud_fuente_v3.get(
                "salud_fuente_delta_pp",
                "",
            ),

            "salud_fuente_ultimas5_wr": salud_fuente_v3.get(
                "salud_fuente_ultimas5_wr",
                "",
            ),

            "salud_fuente_ultimas10_wr": salud_fuente_v3.get(
                "salud_fuente_ultimas10_wr",
                "",
            ),

            # ==========================================
            # PASO 5.5C — PARIDAD DE EJECUCIÓN
            # ==========================================
        
            "paridad_live_estado": senal.get("paridad_live_estado", ""),
            "paridad_live_resultado_actual": senal.get("paridad_live_resultado_actual", ""),
            "paridad_live_razon_actual": senal.get("paridad_live_razon_actual", ""),
            "paridad_live_estado_sombra": senal.get("paridad_live_estado_sombra", ""),
            "paridad_live_motivo_sombra": senal.get("paridad_live_motivo_sombra", ""),

            "segundo_antes": segundo_antes,
            "segundo_entrada": segundo_despues,
            "demora_envio": demora_envio,
        
            "tiempo_envio_inicio": tiempo_antes,
            "tiempo_respuesta_iq": tiempo_despues,
            "tiempo_expiracion": TIEMPO_EXPIRACION,

            # ==========================================
            # D8-E5 — VELA EXACTA QUE ORIGINO LA SENAL
            # Solo telemetria. No modifica la decision.
            # ==========================================

            "vela_senal_from": senal.get(
                "vela_senal_from"
            ),

            "precio_senal_open": senal.get(
                "vela_senal_open"
            ),

            "precio_senal_close": senal.get(
                "vela_senal_close"
            ),

            "precio_senal_high": senal.get(
                "vela_senal_high"
            ),

            "precio_senal_low": senal.get(
                "vela_senal_low"
            ),

            "vela_confirmacion_from": senal.get(
                "protocolo_live_vela_entrada_from"
            ),
        
            "precio_confirmacion_open": senal.get(
                "protocolo_live_vela_entrada_open"
            ),
        
            "precio_confirmacion_close": senal.get(
                "protocolo_live_vela_entrada_close"
            ),
        
            "precio_confirmacion_high": senal.get(
                "protocolo_live_vela_entrada_high"
            ),
        
            "precio_confirmacion_low": senal.get(
                "protocolo_live_vela_entrada_low"
            ),
        
            "auditoria_orden_iq_json": (
                auditoria_orden_iq_json
            ),
        })
        print(
            "AUDITORIA EJECUCION 5.5C:",
            activo,
            "| vela confirmacion:",
            senal.get(
                "protocolo_live_vela_entrada_from"
            ),
            "| close confirmacion:",
            senal.get(
                "protocolo_live_vela_entrada_close"
            ),
            "| segundo antes:",
            segundo_antes,
            "| segundo despues:",
            segundo_despues,
            "| demora:",
            demora_envio,
        )
        print("OPERACIÓN ABIERTA:", activo, tipo, direccion)
        print("ID:", order_id)
        print("Operaciones abiertas:", len(estado.operaciones_abiertas))

        print("Puntaje:", puntaje)
        print("Patrón:", patron)
        print("Segundo entrada:", segundo_despues, "| demora envío:", demora_envio)

        estado.cooldown_activos[activo] = time.time()
        return True

    except Exception as e:
        print("Error abriendo operación:", activo, tipo, e)
        estado.cooldown_activos[activo] = time.time()
        return False


def check_win_v3_con_timeout(
    order_id,
    timeout=2,
):
    q = queue.Queue()

    def worker():
        try:
            # El timeout interno termina ligeramente
            # antes que el timeout exterior del hilo.
            timeout_interno = max(
                0.5,
                float(timeout) - 0.25,
            )

            resultado = estado.Iq.check_win_v3(
                int(order_id),
                timeout=timeout_interno,
            )

            q.put(resultado)

        except Exception as e:
            print(
                "check_win_v3 falló:",
                order_id,
                e,
            )
            q.put(None)

    hilo = threading.Thread(
        target=worker,
        daemon=True,
    )
    hilo.start()

    try:
        return q.get(
            timeout=timeout
        )

    except queue.Empty:
        print(
            "check_win_v3 timeout final:",
            order_id,
        )
        return None

def obtener_resultado_historial_turbo_con_timeout(
    order_id,
    timeout=4,
    limit=100,
):
    q = queue.Queue()

    def worker():
        try:
            timeout_interno = max(
                0.5,
                float(timeout) - 0.25,
            )

            respuesta = (
                estado.Iq.get_position_history_v2(
                    "turbo-option",
                    limit,
                    0,
                    0,
                    0,
                    timeout=timeout_interno,
                )
            )

            q.put(respuesta)

        except Exception as e:
            print(
                "get_position_history_v2 falló:",
                order_id,
                e,
            )
            q.put(None)

    hilo = threading.Thread(
        target=worker,
        daemon=True,
    )
    hilo.start()

    try:
        respuesta = q.get(
            timeout=timeout
        )

    except queue.Empty:
        print(
            "get_position_history_v2 timeout:",
            order_id,
        )
        return None

    if not respuesta:
        return None

    if not isinstance(
        respuesta,
        tuple,
    ):
        return None

    if len(respuesta) < 2:
        return None

    check, data = respuesta

    if not check:
        return None

    if not isinstance(
        data,
        dict,
    ):
        return None

    posiciones = data.get(
        "positions",
        [],
    )

    for posicion in posiciones:

        if not isinstance(
            posicion,
            dict,
        ):
            continue

        external_id = posicion.get(
            "external_id"
        )

        try:
            coincide = (
                int(external_id)
                == int(order_id)
            )

        except Exception:
            coincide = (
                str(external_id)
                == str(order_id)
            )

        if not coincide:
            continue

        if (
            str(
                posicion.get(
                    "status",
                    "",
                )
            ).lower()
            != "closed"
        ):
            continue

        for campo in (
            "pnl_realized",
            "pnl_net",
            "pnl",
        ):
            valor = posicion.get(
                campo
            )

            if valor is None:
                continue

            try:
                resultado = float(
                    valor
                )

                print(
                    "RESULTADO RECUPERADO "
                    "POR HISTORIAL IQ:",
                    order_id,
                    "|",
                    campo,
                    "=",
                    resultado,
                )

                # Devuelve resultado REAL bruto.
                # La normalización se hace una sola
                # vez en obtener_resultado_operacion().
                return resultado

            except Exception:
                continue

    return None
def obtener_resultado_operacion(op):
    try:
        order_id = op["order_id"]
        tipo = op["tipo"]

        tiempo_abierta = (
            time.time()
            - float(
                op["hora_apertura"]
            )
        )

        tiempo_minimo = (
            TIEMPO_EXPIRACION * 60
        ) + 15

        if tiempo_abierta < tiempo_minimo:
            return None

        # ================================================
        # BINARY / TURBO
        # ================================================
        if tipo in [
            "turbo",
            "binary",
        ]:
            # Primera fuente:
            # resultado normal de IQ / websocket.
            resultado = (
                check_win_v3_con_timeout(
                    order_id,
                    timeout=2,
                )
            )

            # ================================================
            # R8 TECH — RECUPERACION POST-RECONEXION
            # ================================================
            #
            # BootIQ puede etiquetar la señal como TURBO o BINARY,
            # pero con expiración de 1 minuto IQ puede persistir
            # ambas como instrument_type="turbo-option".
            #
            # Validado empíricamente con una orden BINARY de BootIQ
            # recuperada en IQ como turbo-option.
            #
            # Si se perdió option-closed después de una
            # desconexión, consultar el historial persistente
            # del servidor mediante external_id/order_id.
            #
            if (
                resultado is None
                and tipo in {
                    "turbo",
                    "binary",
                }
            ):
                resultado = (
                    obtener_resultado_historial_turbo_con_timeout(
                        order_id,
                        timeout=4,
                        limit=100,
                    )
                )

            if resultado is None:
                return None

            # Compatibilidad por si alguna versión
            # de check_win_v3 devuelve tupla.
            if isinstance(
                resultado,
                tuple,
            ):
                if len(resultado) >= 2:
                    resultado = resultado[1]
                else:
                    return None

            return normalizar_resultado(
                resultado
            )

        # ================================================
        # DIGITAL
        # ================================================
        if tipo == "digital":
            for intento in range(
                1,
                11,
            ):
                check, win = (
                    estado.Iq.check_win_digital_v2(
                        order_id
                    )
                )

                if check:
                    return normalizar_resultado(
                        win
                    )

                time.sleep(0.5)

            return None

    except Exception as e:
        print(
            "Error obteniendo resultado:",
            op["activo"],
            op["tipo"],
            e,
        )

    return None
def revisar_operaciones_abiertas():

    if not estado.operaciones_abiertas:
        return

    pendientes = []
    consultas_resultado = 0

    for indice, op in enumerate(estado.operaciones_abiertas):

        tiempo_abierta = time.time() - float(op["hora_apertura"])
        tiempo_cierre = (TIEMPO_EXPIRACION * 60) + 10

        if tiempo_abierta < tiempo_cierre:
            pendientes.append(op)
            continue

        resultado = op.get("resultado_pendiente_csv")
        if resultado is None:
            if consultas_resultado >= 1:
                pendientes.append(op)
                pendientes.extend(
                    estado.operaciones_abiertas[indice + 1:]
                )
                break

            resultado = obtener_resultado_operacion(op)
            consultas_resultado += 1

        if resultado is not None:
            op["resultado_pendiente_csv"] = resultado

            # El cierre ya esta confirmado. Leer solamente la cache
            # local del websocket: no hacer ninguna solicitud al broker.
            from auditoria_precio_iq_practice import leer_cache_orden
            precio_iq_auditado = leer_cache_orden(
                getattr(estado, "Iq", None), op["order_id"]
            )
            cierre_persistido = actualizar_historial_cierre(
                op["order_id"],
                resultado,
                auditoria_orden_iq_json=precio_iq_auditado,
            )

            if not cierre_persistido:
                print(
                    "D7.7 CIERRE PENDIENTE DE PERSISTENCIA:",
                    op["activo"],
                    op["order_id"],
                )
                pendientes.append(op)
                continue

            # Registrar solo cierres confirmados y persistidos.
            # O(1) por orden; no relectura del CSV ni autoridad operativa.
            if MODO_CUENTA == "PRACTICE":
                try:
                    from monitor_deriva_estrategias import observar_cierre_sombra
                    diagnostico = observar_cierre_sombra(
                        op.get("patron", ""), resultado, op.get("order_id"),
                        regimen_mercado=op.get("regimen_mercado"),
                    )
                    if diagnostico and (
                        diagnostico["estado"] == "DETERIORO_CANDIDATO"
                        or diagnostico.get("estado_regimen") == "DETERIORO_CANDIDATO"
                    ):
                        print("DERIVA_ESTRATEGIA_SHADOW:", diagnostico)
                except Exception as exc:
                    print("DERIVA_ESTRATEGIA_SHADOW_ERROR:", type(exc).__name__)

            bloqueo_activo_aplicado = False

            # Las rachas históricas eran telemetría sin autoridad
            # y exigían dos lecturas completas adicionales del CSV
            # por cada LOSS. No se calculan en la ruta de cierre.

            print(
                "OPERACIÓN CERRADA:",
                op["activo"],
                op["tipo"],
                op["direccion"]
            )
            
            print("Resultado real por order_id:", resultado)

            # R9-04 SOMBRA: marca de conciliación persistida.
            # No participa en saldo, decisiones ni envíos al broker.
            estado.ultima_conciliacion_cierre_monotonic = time.monotonic()
            print(
                "R9-04 SOMBRA CIERRE CONCILIADO | order_id:",
                op["order_id"],
                "| monotonic:",
                round(estado.ultima_conciliacion_cierre_monotonic, 3),
                flush=True,
            )

            if not bloqueo_activo_aplicado:
                estado.cooldown_activos[op["activo"]] = time.time()
            
            continue
        # No cerrar por balance.
        # Si IQ no devuelve el resultado por order_id, queda pendiente.
        print(
            "Resultado real aún no disponible por order_id:",
            op["activo"],
            op["order_id"]
        )

        pendientes.append(op)

    estado.operaciones_abiertas = pendientes
    guardar_operaciones_pendientes()
