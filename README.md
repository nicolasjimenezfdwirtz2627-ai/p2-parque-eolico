
# P2 - Parque eólico de Monte Brañas

Proxecto de Big Data Aplicado (UD1) para a creación dunha plataforma distribuída de almacenamento e consulta de lecturas de aeroxeradores mediante Apache Cassandra.

## 1. Infraestrutura e arranque do clúster

### Estrutura do repositorio

- `compose.yml`: definición dos tres nodos de Cassandra (`cass1`, `cass2`, `cass3`) e do contedor cliente `app`.
- `cql/esquema.cql`: creación do keyspace `parque_eolico` e das catro táboas, cun factor de replicación de 3 en `dc1`.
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

## 3. Modelo de datos (Issue #3)

### 3.1. Paso do contrato de datos a tipos de CQL

Para transformar o contrato de datos do sistema SCADA ás táboas de Cassandra, escolléronse os tipos de CQL que mellor se axustan ao dominio e á precisión de cada variable.

| Campo | Tipo no contrato | Tipo en CQL | Xustificación |
|---|---|---|---|
| `aeroxerador_id` | texto (`MB-01` a `MB-12`) | `text` | Identificador alfanumérico de lonxitude variable. |
| `data_hora` | data e hora | `timestamp` | Almacena a marca temporal con precisión de milisegundos e permite ordenar as lecturas cronoloxicamente. |
| `dia` (campo derivado) | data (`YYYY-MM-DD`) | `date` | Extráese de `data_hora` para empregalo como parte da clave de partición e limitar o seu tamaño. |
| `vento_ms` | decimal, 1 decimal | `decimal` | Permite almacenar valores decimais exactos, evitando os erros de representación dos tipos de coma flotante. |
| `direccion_grao` | enteiro (0-359) | `int` | Enteiro de 32 bits con signo, suficiente para representar a dirección do vento. |
| `potencia_kw` | decimal, 1 decimal | `decimal` | Permite almacenar a potencia con precisión decimal para calcular a enerxía producida. |
| `rotor_rpm` | decimal, 1 decimal | `decimal` | Permite representar con precisión decimal as revolucións por minuto. |
| `temp_xerador_c` | decimal, 1 decimal | `decimal` | Permite almacenar a temperatura coa precisión requirida. |
| `estado` | texto (`ok`, `alarma`, `parado`) | `text` | Cadea de texto para representar os estados operativos. |

O tipo `decimal` permite almacenar valores de precisión arbitraria. O cumprimento da precisión dun único decimal está controlado polo xerador de lecturas.

### 3.2. Estratexia de replicación

O keyspace `parque_eolico` está configurado mediante `NetworkTopologyStrategy`:

```sql
CREATE KEYSPACE IF NOT EXISTS parque_eolico
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
```

O factor de replicación é 3, polo que, no clúster inicial de tres nodos, cada partición dispón dunha réplica en cada nodo.

Esta configuración proporciona redundancia dos datos. A dispoñibilidade das operacións ante a caída de nodos depende tamén do nivel de consistencia empregado.

### 3.3. Xustificación das claves de partición e columnas de agrupación

O deseño segue o enfoque *query-driven*, creando unha táboa específica para cada consulta solicitada pola empresa.

Este modelo utiliza a desnormalización para facilitar as consultas sen necesidade de realizar JOINs nin utilizar `ALLOW FILTERING`.

Ademais, as claves escollidas garanten que ningunha partición medre indefinidamente co paso do tempo.

#### Táboa 1. `lecturas_por_aeroxerador_dia`

**Consulta:** lecturas dun aeroxerador nun día, das máis recentes ás máis antigas.

- **Clave de partición:** `(aeroxerador_id, dia)`.
- **Columna de agrupación:** `data_hora`.
- **Orde:** descendente (`DESC`).

A consulta filtra por un aeroxerador concreto e un día determinado:

```sql
WHERE aeroxerador_id = ? AND dia = ?
```

Ao combinar ambos os campos nunha clave de partición composta, todas as lecturas dese día para ese aeroxerador pertencen á mesma partición lóxica.

Cassandra pode localizar as réplicas correspondentes sen necesidade de percorrer todas as particións da táboa.

A columna de agrupación `data_hora` identifica cada lectura dentro da partición e permite recuperalas desde a máis recente ata a máis antiga.

**Tamaño das particións ao cabo dun ano:**

- 6 lecturas por hora.
- 6 × 24 = 144 lecturas por aeroxerador e día.
- 12 × 365 = 4380 particións nun ano de 365 días.

Cada partición ten un máximo de **144 filas**, independentemente do número de anos almacenados.

#### Táboa 2. `enerxia_por_aeroxerador_dia`

**Consulta:** enerxía producida por un aeroxerador nun día.

- **Clave de partición:** `(aeroxerador_id, dia)`.
- **Columna de agrupación:** `data_hora`.

A consulta necesita acceder aos rexistros dun aeroxerador nun día concreto para calcular a enerxía producida.

Utilízase a mesma clave de partición que na táboa anterior, pero almacénanse unicamente os campos necesarios para o cálculo.

A columna `data_hora` permite identificar de maneira independente cada lectura de potencia, evitando que se sobrescriban as lecturas correspondentes a distintas horas.

A enerxía diaria calcúlase sumando as potencias das lecturas e multiplicando o resultado por 10/60, xa que cada lectura representa un intervalo de dez minutos.

**Tamaño das particións ao cabo dun ano:**

- 4380 particións nun ano de 365 días.
- Máximo de **144 filas por partición**.

#### Táboa 3. `alarmas_por_dia`

**Consulta:** alarmas dun día en todo o parque, en orde horaria.

- **Clave de partición:** `dia`.
- **Columnas de agrupación:** `data_hora`, `aeroxerador_id`.
- **Orde:** ascendente (`ASC`) en ambas as columnas.

A consulta necesita recuperar todas as alarmas do parque para unha data concreta:

```sql
WHERE dia = ?
```

Nesta táboa almacénanse unicamente as lecturas que teñen estado `alarma`.

A columna `data_hora` permite obter os rexistros en orde cronolóxica.

Engádese `aeroxerador_id` como segunda columna de agrupación para garantir a unicidade da clave primaria. Deste xeito, se dous aeroxeradores entran en alarma no mesmo intervalo de dez minutos, as súas lecturas non se sobrescriben entre si.

**Tamaño das particións ao cabo dun ano:**

- 12 × 144 = 1728 lecturas diarias en todo o parque.
- 1728 × 0,01 = aproximadamente 17 alarmas diarias.
- Ata 365 particións nun ano de 365 días.

No peor escenario posible, se todas as lecturas do día estivesen en estado de alarma, o máximo sería de **1728 filas por partición**.

#### Táboa 4. `ultima_lectura_aeroxerador`

**Consulta:** última lectura de cada aeroxerador do parque para o panel de control.

- **Clave de partición:** `aeroxerador_id`.
- **Columnas de agrupación:** ningunha.

O panel de control necesita coñecer o estado máis recente de cada aeroxerador, sen recuperar todo o seu historial.

Ao utilizar unicamente `aeroxerador_id` como clave primaria, as operacións de inserción ou actualización (UPSERT) actúan sobre a mesma fila do aeroxerador.

Non obstante, un UPSERT por si só non garante que se conserve a lectura cronoloxicamente máis recente.

Para resolver este problema, a implementación do script `carga.py` utiliza `USING TIMESTAMP` coa marca temporal da lectura, evitando que unha lectura antiga substitúa outra máis recente.

**Tamaño das particións ao cabo dun ano:**

- 12 particións, unha por aeroxerador.
- **1 fila por partición**.

O tamaño mantense constante independentemente do tempo transcorrido.

### 3.4. Resumo do modelo de datos

| Táboa | Clave de partición | Columnas de agrupación | Máximo de filas por partición | Particións nun ano |
|---|---|---|---:|---:|
| `lecturas_por_aeroxerador_dia` | `(aeroxerador_id, dia)` | `data_hora DESC` | 144 | 4380 |
| `enerxia_por_aeroxerador_dia` | `(aeroxerador_id, dia)` | `data_hora ASC` | 144 | 4380 |
| `alarmas_por_dia` | `dia` | `data_hora ASC, aeroxerador_id ASC` | 1728 | Ata 365 |
| `ultima_lectura_aeroxerador` | `aeroxerador_id` | Ningunha | 1 | 12 |

Os cálculos corresponden aos 12 aeroxeradores do parque de Monte Brañas durante un ano de 365 días.

O modelo permite que aumente o volume total de datos sen que as particións medren indefinidamente. A desnormalización implica almacenar parte da información en varias táboas, a cambio de facilitar as consultas previstas.

Durante a integración da issue unificouse o nome do campo `direccion_grao` co contrato de datos e adaptouse o nome do datacenter a `dc1`, mantendo a compatibilidade coa infraestrutura e co xerador de lecturas.

### 3.5. Validación do esquema

Durante a integración da issue realizouse unha proba de creación do esquema nun keyspace temporal denominado `parque_eolico_issue3_test`, evitando modificar os datos das probas anteriores.

Comprobouse mediante `DESCRIBE KEYSPACE` que:

- O keyspace utiliza `NetworkTopologyStrategy`.
- O factor de replicación é 3 no datacenter `dc1`.
- As catro táboas créanse correctamente.
- As claves de partición e as columnas de agrupación coinciden co modelo deseñado.
- Os tipos e os nomes dos campos coinciden co contrato de datos.

Os tres nodos do clúster atopábanse en estado `UN` durante a validación.

A creación do esquema completouse sen erros.

