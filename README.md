
# P2 - Parque eólico de Monte Brañas

Proxecto de Big Data Aplicado (UD1) para a creación dunha plataforma distribuída de almacenamento e consulta de lecturas de aeroxeradores mediante Apache Cassandra.

## 1. Infraestrutura e arranque do clúster

### Estrutura do repositorio

- `compose.yml`: definición dos tres nodos de Cassandra (`cass1`, `cass2`, `cass3`) e do contedor cliente `app`.
- `cql/esquema.cql`: esquema CQL do proxecto, co keyspace `parque_eolico` e un factor de replicación de 3 en `dc1`.
- `src/`: scripts en Python para a xeración, carga e consulta das lecturas.
- `requirements.txt`: dependencias de Python necesarias para a aplicación.

### Arrancar o clúster de Cassandra

Para levantar os tres nodos en segundo plano (arrancan de xeito secuencial grazas aos healthchecks):

```bash
docker compose up -d
```

Para arrancar tamén o contedor da aplicación:

```bash
docker compose --profile app up -d
```

Comprobar o estado dos contedores:

```bash
docker compose --profile app ps
```

Comprobar o estado dos nodos de Cassandra:

```bash
docker compose exec cass1 nodetool status
```

Os tres nodos deben aparecer en estado `UN` (Up/Normal) dentro do datacenter `dc1`.

### Inicialización do esquema

```bash
docker compose exec cass1 cqlsh -f /cql/esquema.cql
```

O keyspace utiliza `NetworkTopologyStrategy` cun factor de replicación de 3.

### Comprobar o driver de Python

```bash
docker compose exec app python -c "import cassandra; print(cassandra.__version__)"
```

O contedor `app` comparte a rede Docker cos nodos de Cassandra, permitindo a conexión desde os scripts de Python.

### Deter os contedores

```bash
docker compose --profile app down
```

Os datos consérvanse nos volumes persistentes de cada nodo.

## 2. Xerador de lecturas (Issue #2)

O script `src/xera_lecturas.py` xera lecturas simuladas dos 12 aeroxeradores do parque eólico de Monte Brañas, seguindo o contrato de datos establecido.

A función `xerar_batch()` recibe unha data inicial, un número de días e un xerador de números aleatorios inicializado cunha semente. Devolve unha lista de dicionarios coas lecturas, que posteriormente utiliza o script de carga.

### Características

- 12 aeroxeradores identificados desde MB-01 ata MB-12.
- Unha lectura cada 10 minutos.
- 144 lecturas por aeroxerador e día.
- 1728 lecturas diarias en todo o parque.
- Campos, rangos e precisión decimal acordes co contrato de datos.
- Potencia calculada en función da velocidade do vento.
- Estados coherentes coa potencia e a velocidade do rotor.
- Aproximadamente un 1 % de lecturas en estado de alarma.
- Xeración reproducible mediante unha semente.

### Parámetros

| Parámetro | Descrición | Valor por defecto |
|---|---|---|
| `--desde` | Data inicial da xeración | Data actual |
| `--dias` | Número de días | 7 |
| `--semente` | Semente aleatoria | 28 |

### Execución

```bash
docker compose exec app python xera_lecturas.py --desde 2026-11-01 --dias 7 --semente 28
```

O xerador pode executarse de maneira independente, aínda que a súa función principal é proporcionar as lecturas ao script `carga.py`. A execución directa non almacena os datos nin os mostra pola terminal.

### Probas de validación

Realizouse unha proba automática con sete días de datos, desde o 1 de novembro de 2026 e coa semente 28.

Obtivéronse 12096 lecturas coa seguinte distribución de estados:

| Estado | Lecturas | Porcentaxe |
|---|---:|---:|
| ok | 8427 | 69,67 % |
| parado | 3538 | 29,25 % |
| alarma | 131 | 1,08 % |
| **Total** | **12096** | **100 %** |

Comprobacións realizadas:

- Número total de lecturas.
- Nomes dos campos do contrato.
- Identificadores dos 12 aeroxeradores.
- Ausencia de ocos e duplicados.
- Rangos e precisión decimal.
- Coherencia da potencia coa velocidade do vento.
- Coherencia dos estados coa potencia e o rotor.
- Porcentaxe de alarmas próxima ao 1 %.
- Reproducibilidade empregando a mesma semente.

Resultado das probas:

```text
[OK] Número total de lecturas: 12096
[OK] Campos do contrato correctos
[OK] 12 aeroxeradores correctos
[OK] Sen ocos nin duplicados
[OK] Rangos e precisión decimal correctos
[OK] Potencia coherente co vento
[OK] Estados coherentes coa potencia e o rotor
[OK] Porcentaxe de alarmas próxima ao 1 %
[OK] Xeración reproducible coa mesma semente

TODAS AS PROBAS SUPERADAS
```

Durante a revisión e integración da issue corrixíronse os nomes dos campos, a precisión decimal e a xeración dos estados de alarma para cumprir o contrato de datos.
