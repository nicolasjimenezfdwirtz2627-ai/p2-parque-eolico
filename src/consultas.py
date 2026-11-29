
import argparse
from datetime import date
from decimal import Decimal

from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster


NODOS = ["cass1", "cass2", "cass3"]
KEYSPACE = "parque_eolico"

AEROXERADORES = [
    f"MB-{numero:02d}" for numero in range(1, 13)
]


def preparar_consultas(sesion, consistencia):
    """Prepara as catro consultas solicitadas pola empresa."""

    consultas = {
        "lecturas": sesion.prepare("""
            SELECT *
            FROM lecturas_por_aeroxerador_dia
            WHERE aeroxerador_id = ? AND dia = ?
            ORDER BY data_hora DESC
        """),

        "enerxia": sesion.prepare("""
            SELECT potencia_kw
            FROM enerxia_por_aeroxerador_dia
            WHERE aeroxerador_id = ? AND dia = ?
        """),

        "alarmas": sesion.prepare("""
            SELECT *
            FROM alarmas_por_dia
            WHERE dia = ?
            ORDER BY data_hora ASC, aeroxerador_id ASC
        """),

        "ultimas": sesion.prepare("""
            SELECT *
            FROM ultima_lectura_aeroxerador
            WHERE aeroxerador_id = ?
        """)
    }

    for consulta in consultas.values():
        consulta.consistency_level = consistencia

    return consultas


def mostrar_lectura(fila):
    """Mostra os campos dunha lectura completa."""

    print(
        f"{fila.aeroxerador_id} | "
        f"{fila.data_hora:%Y-%m-%d %H:%M:%S} | "
        f"Vento: {fila.vento_ms:.1f} m/s | "
        f"Dirección: {fila.direccion_graos} graos | "
        f"Potencia: {fila.potencia_kw:.1f} kW | "
        f"Rotor: {fila.rotor_rpm:.1f} rpm | "
        f"Temperatura: {fila.temp_xerador_c:.1f} C | "
        f"Estado: {fila.estado}"
    )


def consulta_lecturas(sesion, consulta, aeroxerador, dia):
    """C1: Lecturas dun aeroxerador nun día."""

    print("\n=== C1. LECTURAS POR AEROXERADOR E DIA ===")
    print(f"Aeroxerador: {aeroxerador}")
    print(f"Data: {dia}")

    filas = list(
        sesion.execute(consulta, (aeroxerador, dia))
    )

    for fila in filas:
        mostrar_lectura(fila)

    print(f"Total de lecturas: {len(filas)}")

    return filas


def consulta_enerxia(sesion, consulta, aeroxerador, dia):
    """C2: Enerxía producida nun día, expresada en kWh."""

    print("\n=== C2. ENERXIA PRODUCIDA ===")
    print(f"Aeroxerador: {aeroxerador}")
    print(f"Data: {dia}")

    filas = list(
        sesion.execute(consulta, (aeroxerador, dia))
    )

    if not filas:
        print("Non hai lecturas dispoñibles.")
        return None

    potencia_total = sum(
        (fila.potencia_kw for fila in filas),
        Decimal("0")
    )

    enerxia = potencia_total * Decimal("10") / Decimal("60")
    enerxia = enerxia.quantize(Decimal("0.01"))

    print(f"Lecturas utilizadas: {len(filas)}")
    print(f"Enerxía total: {enerxia} kWh")

    return enerxia


def consulta_alarmas(sesion, consulta, dia):
    """C3: Alarmas de todo o parque nun día."""

    print("\n=== C3. ALARMAS DO PARQUE ===")
    print(f"Data: {dia}")

    filas = list(sesion.execute(consulta, (dia,)))

    for fila in filas:
        print(
            f"{fila.data_hora:%Y-%m-%d %H:%M:%S} | "
            f"{fila.aeroxerador_id} | "
            f"Vento: {fila.vento_ms:.1f} m/s | "
            f"Potencia: {fila.potencia_kw:.1f} kW | "
            f"Temperatura: {fila.temp_xerador_c:.1f} C | "
            f"Estado: {fila.estado}"
        )

    print(f"Total de alarmas: {len(filas)}")

    return filas


def consulta_ultimas(sesion, consulta):
    """C4: Última lectura de cada aeroxerador."""

    print("\n=== C4. ULTIMAS LECTURAS DO PARQUE ===")

    filas = []

    for aeroxerador in AEROXERADORES:
        fila = sesion.execute(
            consulta, (aeroxerador,)
        ).one()

        if fila is not None:
            mostrar_lectura(fila)
            filas.append(fila)
        else:
            print(f"{aeroxerador}: sen lecturas")

    print(f"Aeroxeradores con datos: {len(filas)}")

    return filas


def main():
    parser = argparse.ArgumentParser(
        description="Consultas do parque eólico de Monte Brañas"
    )

    parser.add_argument(
        "--aeroxerador",
        choices=AEROXERADORES,
        default="MB-01"
    )

    parser.add_argument(
        "--dia",
        type=date.fromisoformat,
        required=True,
        help="Data da consulta (AAAA-MM-DD)"
    )

    parser.add_argument(
        "--consistencia",
        choices=["ONE", "QUORUM", "ALL"],
        default="QUORUM"
    )

    parser.add_argument(
        "--consulta",
        choices=["1", "2", "3", "4", "todas"],
        default="todas"
    )

    args = parser.parse_args()

    consistencia = getattr(
        ConsistencyLevel, args.consistencia
    )

    cluster = Cluster(NODOS)

    try:
        sesion = cluster.connect(KEYSPACE)

        consultas = preparar_consultas(
            sesion, consistencia
        )

        print("PARQUE EOLICO DE MONTE BRANAS")
        print(f"Nivel de consistencia: {args.consistencia}")

        if args.consulta in ("1", "todas"):
            consulta_lecturas(
                sesion, consultas["lecturas"],
                args.aeroxerador, args.dia
            )

        if args.consulta in ("2", "todas"):
            consulta_enerxia(
                sesion, consultas["enerxia"],
                args.aeroxerador, args.dia
            )

        if args.consulta in ("3", "todas"):
            consulta_alarmas(
                sesion, consultas["alarmas"], args.dia
            )

        if args.consulta in ("4", "todas"):
            consulta_ultimas(
                sesion, consultas["ultimas"]
            )

    finally:
        cluster.shutdown()


if __name__ == "__main__":
    main()
