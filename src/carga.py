
import argparse
import random
from datetime import datetime, timezone
from decimal import Decimal

from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster
from cassandra.concurrent import execute_concurrent_with_args

from xera_lecturas import xerar_batch


NODOS = ["cass1", "cass2", "cass3"]
KEYSPACE = "parque_eolico"


def obter_campo(lectura, nome, alternativo):
    """Permite utilizar os nomes actuais e os do contrato de datos."""
    if nome in lectura:
        return lectura[nome]
    return lectura[alternativo]


def normalizar_lectura(lectura):
    """Adapta os campos e tipos de datos ao esquema de Cassandra."""

    hora = lectura["data_hora"]

    if hora.tzinfo is None:
        hora = hora.replace(tzinfo=timezone.utc)
    else:
        hora = hora.astimezone(timezone.utc)

    return {
        "aeroxerador_id": obter_campo(
            lectura, "aeroxerador_id", "aeroxenerador_id"
        ),
        "data_hora": hora,
        "dia": hora.date(),
        "vento_ms": Decimal(str(lectura["vento_ms"])),
        "direccion_graos": int(
            obter_campo(lectura, "direccion_grao", "direccion_graos")
        ),
        "potencia_kw": Decimal(str(lectura["potencia_kw"])),
        "rotor_rpm": Decimal(str(
            obter_campo(lectura, "rotor_rpm", "rotor_rmp")
        )),
        "temp_xerador_c": Decimal(str(lectura["temp_xerador_c"])),
        "estado": lectura["estado"]
    }


def preparar_consultas(sesion, consistencia):
    """Prepara as insercións nas catro táboas."""

    consultas = {
        "lecturas": sesion.prepare("""
            INSERT INTO lecturas_por_aeroxerador_dia
            (aeroxerador_id, dia, data_hora, vento_ms,
             direccion_graos, potencia_kw, rotor_rpm,
             temp_xerador_c, estado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """),

        "enerxia": sesion.prepare("""
            INSERT INTO enerxia_por_aeroxerador_dia
            (aeroxerador_id, dia, data_hora, potencia_kw)
            VALUES (?, ?, ?, ?)
        """),

        "alarmas": sesion.prepare("""
            INSERT INTO alarmas_por_dia
            (dia, data_hora, aeroxerador_id, vento_ms,
             potencia_kw, temp_xerador_c, estado)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """),

        "ultimas": sesion.prepare("""
            INSERT INTO ultima_lectura_aeroxerador
            (aeroxerador_id, data_hora, vento_ms,
             direccion_graos, potencia_kw, rotor_rpm,
             temp_xerador_c, estado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            USING TIMESTAMP ?
        """)
    }

    for consulta in consultas.values():
        consulta.consistency_level = consistencia

    return consultas


def cargar_lecturas(sesion, lecturas, consistencia):
    """Distribúe as lecturas nas táboas correspondentes."""

    consultas = preparar_consultas(sesion, consistencia)

    datos_lecturas = []
    datos_enerxia = []
    datos_alarmas = []
    ultimas_lecturas = {}

    for lectura in lecturas:
        l = normalizar_lectura(lectura)

        datos_lecturas.append((
            l["aeroxerador_id"],
            l["dia"],
            l["data_hora"],
            l["vento_ms"],
            l["direccion_graos"],
            l["potencia_kw"],
            l["rotor_rpm"],
            l["temp_xerador_c"],
            l["estado"]
        ))

        datos_enerxia.append((
            l["aeroxerador_id"],
            l["dia"],
            l["data_hora"],
            l["potencia_kw"]
        ))

        if l["estado"] == "alarma":
            datos_alarmas.append((
                l["dia"],
                l["data_hora"],
                l["aeroxerador_id"],
                l["vento_ms"],
                l["potencia_kw"],
                l["temp_xerador_c"],
                l["estado"]
            ))

        identificador = l["aeroxerador_id"]

        if (
            identificador not in ultimas_lecturas
            or l["data_hora"] > ultimas_lecturas[identificador]["data_hora"]
        ):
            ultimas_lecturas[identificador] = l

    datos_ultimas = []

    for l in ultimas_lecturas.values():
        timestamp = int(l["data_hora"].timestamp() * 1_000_000)

        datos_ultimas.append((
            l["aeroxerador_id"],
            l["data_hora"],
            l["vento_ms"],
            l["direccion_graos"],
            l["potencia_kw"],
            l["rotor_rpm"],
            l["temp_xerador_c"],
            l["estado"],
            timestamp
        ))

    grupos = {
        "lecturas": datos_lecturas,
        "enerxia": datos_enerxia,
        "alarmas": datos_alarmas,
        "ultimas": datos_ultimas
    }

    for nome, datos in grupos.items():
        if datos:
            execute_concurrent_with_args(
                sesion,
                consultas[nome],
                datos,
                concurrency=32,
                raise_on_first_error=True
            )

        print(f"{nome}: {len(datos)} insercións procesadas")

    print("\nCarga completada correctamente.")


def main():
    parser = argparse.ArgumentParser(
        description="Carga de lecturas do parque eólico en Cassandra"
    )

    parser.add_argument(
        "--desde", type=datetime.fromisoformat, required=True,
        help="Data inicial (AAAA-MM-DD)"
    )

    parser.add_argument("--dias", type=int, default=7)
    parser.add_argument("--semente", type=int, default=28)

    parser.add_argument(
        "--consistencia",
        choices=["ONE", "QUORUM", "ALL"],
        default="QUORUM"
    )

    args = parser.parse_args()

    if args.dias < 1:
        parser.error("O número de días debe ser maior que cero")

    rng = random.Random(args.semente)

    lecturas = xerar_batch(args.desde, args.dias, rng)

    print(f"Lecturas xeradas: {len(lecturas)}")
    print(f"Nivel de consistencia: {args.consistencia}")

    consistencia = getattr(ConsistencyLevel, args.consistencia)

    cluster = Cluster(NODOS)

    try:
        sesion = cluster.connect(KEYSPACE)
        cargar_lecturas(sesion, lecturas, consistencia)
    finally:
        cluster.shutdown()


if __name__ == "__main__":
    main()
