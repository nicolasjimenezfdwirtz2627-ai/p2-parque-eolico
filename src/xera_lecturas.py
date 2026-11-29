import argparse
import csv
import random
from datetime import datetime, timedelta

def aeroxenerador(id: str, hora: datetime, ult_vento: float, rng):

    vento = ult_vento + (rng.randint(-50, 50) / 10)
    vento = round(vento, 2)
    if(vento < 0.0):
        vento = 0.0
    elif(vento > 30.0):
        vento = 30.0

    ult_vento = vento

    dire = hora.minute + rng.randint(-20, 20)
    if(dire < 0):
        dire = 360 - -dire

    potencia = 0.0
    if vento < 3.0 or vento > 25.0:
        potencia = 0.0
    elif vento < 12.0:
        potencia = 250.0 * vento
    else:
        potencia = 3000 + (rng.randint(-400, 00) / 10)

    potencia = round(potencia, 2)

    rotor = potencia / 187.5
    if rotor > 15.7:
        rotor = 16.0
    rotor = round(rotor, 2)

    temp = potencia / 43
    if temp == 0:
        temp = rng.randint(100, 150) / 10
    temp = round(temp, 2)

    if(rng.randint(0, 100) < 98):
        if(rotor == 0):
            estado = "parado"
        else:
            estado = "ok"
    else:
        estado = "alarma"
        temp = rng.randint(80, 90)
    
    return {
        "aeroxenerador_id" : id,
        "data_hora" : hora,
        "vento_ms" : vento,
        "direccion_graos" : dire,
        "potencia_kw": potencia,
        "rotor_rmp" : rotor,
        "temp_xerador_c" : temp,
        "estado" : estado
    }

def xerar_batch(dia_inicial: datetime, num_dias, rng):

    lecturas = []
    ult_vento = round((rng.randint(0, 300) / 10), 2)
    dia_actual = datetime.strptime(f"{dia_inicial.day}-{dia_inicial.month}-{dia_inicial.year} 00:00:00", "%d-%m-%Y %H:%M:%S")

    for dia in range(0, num_dias):
        for xer in range(1, 13):

            for i in range(0, 143):
                lecturas.append(aeroxenerador(f"MB-{'{:0>2}'.format(xer)}", dia_actual, ult_vento, rng))
                dia_actual += timedelta(minutes = 10)
                ult_vento = lecturas[-1]["vento_ms"]
            #Se hace una generación más para el último dato del día antes de reiniciar la variable de la hora
            lecturas.append(aeroxenerador(f"MB-{'{:0>2}'.format(xer)}", dia_actual, ult_vento, rng))
            dia_actual = datetime.strptime(f"{dia_actual.day}-{dia_actual.month}-{dia_actual.year} 00:00:00", "%d-%m-%Y %H:%M:%S")

        dia_actual = datetime.strptime(f"{dia_actual.day}-{dia_actual.month}-{dia_actual.year} 00:00:00", "%d-%m-%Y %H:%M:%S")
        dia_actual += timedelta(days = 1)

    return lecturas

def main():
    ap = argparse.ArgumentParser(description="Xenera os datos dos eolicos")
    ap.add_argument("--semente", type = int, default = 28)
    ap.add_argument("--desde", type = datetime.fromisoformat, default = datetime.now(),
                    help = "dia dende o que se empeza a xenerar (AAAA-MM-DD)")
    ap.add_argument("--dias", type = int, default = 7, help = "número de dias con rexistros")
    args = ap.parse_args()

    rng = random.Random(args.semente)

    return xerar_batch(args.desde, args.dias, rng)

if __name__ == "__main__":
    main()