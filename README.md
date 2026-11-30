# P2 - Parque eólico de Monte Brañas

Proxecto de Big Data Aplicado (UD1) para a creación dunha plataforma distribuída de almacenamento e consulta de lecturas de aeroxeradores mediante Apache Cassandra.

**Autores:** Marta Mariño, Aroa Torres, Nicolás Jiménez e Mel Varela.

## 1. Infraestrutura e arranque do clúster

### Estrutura do repositorio

- `compose.yml`: definición dos tres nodos iniciais de Cassandra (`cass1`, `cass2`, `cass3`), do contedor cliente `app` (perfil `app`) e do cuarto nodo `cass4` (perfil `crecemento`).
- `cql/esquema.cql`: creación do keyspace `parque_eolico` e das catro táboas, cun factor de replicación de 3 en `dc1`.
- `src/`: scripts en Python para a xeración, carga e consulta das lecturas.
- `requirements.txt`: dependencias de Python necesarias para a aplicación.
- `presentacion/`: presentación do proxecto e guión para a defensa oral.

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

## 4. Carga de datos e consultas (Issue #4)

### 4.1. Carga de lecturas

Implementei o script `src/carga.py`, encargado de obter as lecturas xeradas por `xera_lecturas.py` e almacenalas nas catro táboas de Cassandra.

A carga distribúe os datos da seguinte maneira:

| Táboa | Datos almacenados |
|---|---|
| `lecturas_por_aeroxerador_dia` | Todas as lecturas completas |
| `enerxia_por_aeroxerador_dia` | Datos necesarios para calcular a enerxía producida |
| `alarmas_por_dia` | Lecturas con estado `alarma` |
| `ultima_lectura_aeroxerador` | Lectura máis recente de cada aeroxerador |

Para realizar a carga:

- Empreguei consultas preparadas (*prepared statements*) para reutilizar as instrucións CQL.
- Adaptei os tipos de datos de Python aos tipos definidos no esquema de Cassandra.
- Convertín os valores decimais ao tipo `Decimal`.
- Normalicei as marcas temporais a UTC e obtiven o campo derivado `dia`.
- Utilicei insercións concorrentes, cun máximo de 32 operacións simultáneas.
- Engadín un parámetro para seleccionar o nivel de consistencia.
- Utilicei `USING TIMESTAMP` coa marca temporal da lectura na táboa de últimas lecturas, evitando que unha lectura antiga substitúa outra máis recente.

#### Execución

Unha vez arrancado o clúster e inicializado o esquema, a carga realízase mediante:

```bash
docker compose exec app python carga.py --desde 2026-11-01 --dias 7 --semente 28
```

| Parámetro | Descrición | Valor por defecto |
|---|---|---|
| `--desde` | Data inicial das lecturas | Obrigatorio |
| `--dias` | Número de días | 7 |
| `--semente` | Semente para reproducir os datos | 28 |
| `--consistencia` | Nivel de consistencia: ONE, QUORUM ou ALL | QUORUM |

O nivel de consistencia é configurable para facilitar as posteriores probas de tolerancia a fallos.

### 4.2. Consultas

Implementei o script `src/consultas.py` para responder ás catro preguntas solicitadas pola empresa.

| Consulta | Descrición |
|---|---|
| C1 | Lecturas dun aeroxerador nun día, das máis recentes ás máis antigas |
| C2 | Enerxía producida por un aeroxerador nun día |
| C3 | Alarmas de todo o parque nun día, en orde horaria |
| C4 | Última lectura de cada aeroxerador do parque |

As consultas utilizan as claves de partición das táboas, evitando percorridos completos e o uso de `ALLOW FILTERING`.

Para calcular a enerxía producida, sumei as potencias das lecturas e multipliquei o resultado por 10/60, xa que cada lectura representa un intervalo de dez minutos.

A fórmula empregada é:

$$
E = \sum_{i=1}^{n} P_i \cdot \frac{10}{60}
$$

Utilicei o tipo `Decimal` para manter a precisión dos cálculos e expresar o resultado en kWh, redondeado a dous decimais.

Na consulta das últimas lecturas realicei unha consulta por cada aeroxerador utilizando a súa clave primaria.

Ademais, mantiven unha orde determinista na presentación dos resultados para facilitar a comparación das consultas antes e despois da ampliación do clúster.

#### Execución

Para executar as catro consultas:

```bash
docker compose exec app python consultas.py --dia 2026-11-01 --aeroxerador MB-01
```

Tamén é posible executar unha consulta individual:

```bash
docker compose exec app python consultas.py --dia 2026-11-01 --aeroxerador MB-01 --consulta 2
```

| Parámetro | Descrición | Valor por defecto |
|---|---|---|
| `--dia` | Data das consultas diarias | Obrigatorio |
| `--aeroxerador` | Identificador do aeroxerador | MB-01 |
| `--consulta` | Consulta 1, 2, 3, 4 ou todas | todas |
| `--consistencia` | Nivel de consistencia: ONE, QUORUM ou ALL | QUORUM |

A consulta C4 devolve as últimas lecturas dispoñibles, independentemente da data indicada no parámetro `--dia`.

### 4.3. Validación definitiva da integración

Unha vez integradas as issues #1, #2 e #3, adaptei os scripts de carga e consultas aos nomes definitivos do contrato de datos.

Para evitar que os datos das probas provisionais interferisen nos resultados, creei un entorno Docker independente, denominado `parque-eolico-validacion`, con novos contedores, rede e volumes.

Deste xeito, puiden comprobar o funcionamento do proxecto desde cero, empregando exclusivamente os ficheiros definitivos do repositorio.

```bash
docker compose -p parque-eolico-validacion --profile app up -d --wait
```

Comprobei que:

- Os tres nodos estaban en estado `UN`.
- O datacenter era `dc1`.
- O driver de Cassandra para Python estaba dispoñible (versión 3.30.1).
- O esquema creaba correctamente as catro táboas.
- O keyspace utilizaba `NetworkTopologyStrategy` cun factor de replicación de 3.
- O xerador e o script de carga eran compatibles cos campos definitivos.

Todas as probas de integración realizáronse cun nivel de consistencia QUORUM.

### 4.4. Probas de funcionamento

#### Proba 1. Carga de sete días

Carguei as lecturas comprendidas entre o 1 e o 7 de novembro de 2026, empregando a semente 28.

```bash
docker compose -p parque-eolico-validacion exec app python carga.py --desde 2026-11-01 --dias 7 --semente 28
```

Resultado:

```text
Lecturas xeradas: 12096
Nivel de consistencia: QUORUM
lecturas: 12096 insercións procesadas
enerxia: 12096 insercións procesadas
alarmas: 131 insercións procesadas
ultimas: 12 insercións procesadas

Carga completada correctamente.
```

Comprobei mediante consultas a Cassandra que o número de rexistros almacenados coincidía cos resultados da carga.

| Táboa | Rexistros esperados | Rexistros obtidos |
|---|---:|---:|
| Lecturas | 12096 | 12096 |
| Enerxía | 12096 | 12096 |
| Alarmas | 131 | 131 |
| Últimas lecturas | 12 | 12 |

A distribución de estados foi a seguinte:

| Estado | Lecturas | Porcentaxe |
|---|---:|---:|
| ok | 8427 | 69,67 % |
| parado | 3538 | 29,25 % |
| alarma | 131 | 1,08 % |
| Total | 12096 | 100 % |

#### Proba 2. Execución das catro consultas

Executei as catro consultas para o aeroxerador MB-01 e o día 1 de novembro de 2026.

```bash
docker compose -p parque-eolico-validacion exec app python consultas.py --dia 2026-11-01 --aeroxerador MB-01
```

| Consulta | Resultado obtido |
|---|---|
| C1 | 144 lecturas, desde as 23:50 ata as 00:00 |
| C2 | 44880,55 kWh de enerxía producida |
| C3 | 18 alarmas do parque nese día |
| C4 | 12 últimas lecturas, correspondentes ao 7 de novembro ás 23:50 |

Todas as consultas devolveron os resultados esperados.

#### Proba 3. Validación automática das consultas

Realicei unha proba automática para comprobar os resultados almacenados en Cassandra fronte aos datos proporcionados polo xerador.

Non limitei a comprobación a un único aeroxerador ou día, senón que validei os 12 aeroxeradores durante os sete días.

Comprobei:

- As 84 particións diarias da táboa de lecturas.
- As 144 lecturas de cada partición, sen ocos nin duplicados.
- A orde descendente das lecturas.
- O cálculo da enerxía nas 84 particións, comparándoo cos datos do xerador.
- As 131 alarmas e a súa orde cronolóxica.
- Que todas as alarmas corresponden a aeroxeradores en funcionamento.
- A última lectura de cada un dos 12 aeroxeradores.

Resultado:

```text
[OK] C1: 84 particións con 144 lecturas
[OK] Lecturas ordenadas, sen ocos nin duplicados
[OK] C2: enerxía correcta nas 84 particións
[OK] C3: 131 alarmas correctas e ordenadas
[OK] C4: últimas lecturas dos 12 aeroxeradores

Distribución de estados:
alarma: 131
ok: 8427
parado: 3538

TODAS AS PROBAS DE INTEGRACION SUPERADAS
```

#### Proba 4. Reproducibilidade das consultas

Executei dúas veces as mesmas consultas, sen modificar os datos almacenados, e gardei os resultados en ficheiros temporais.

```bash
docker compose -p parque-eolico-validacion exec -T app python consultas.py --dia 2026-11-01 --aeroxerador MB-01 > /tmp/consultas_definitivas.txt

docker compose -p parque-eolico-validacion exec -T app python consultas.py --dia 2026-11-01 --aeroxerador MB-01 > /tmp/consultas_repeticion.txt

diff -s /tmp/consultas_definitivas.txt /tmp/consultas_repeticion.txt
```

Resultado:

```text
Files /tmp/consultas_definitivas.txt and /tmp/consultas_repeticion.txt are identical
```

Comprobei que a saída das consultas é reproducible, o que facilitará a comparación dos resultados durante as probas de crecemento do clúster.

#### Proba 5. Recarga de datos antigos

Despois de cargar os sete días, volvín cargar as lecturas correspondentes ao primeiro día, utilizando a mesma semente.

```bash
docker compose -p parque-eolico-validacion exec app python carga.py --desde 2026-11-01 --dias 1 --semente 28
```

Executei novamente as catro consultas e comparei os resultados cos anteriores.

```bash
docker compose -p parque-eolico-validacion exec -T app python consultas.py --dia 2026-11-01 --aeroxerador MB-01 > /tmp/consultas_recarga.txt

diff -s /tmp/consultas_definitivas.txt /tmp/consultas_recarga.txt
```

Resultado:

```text
Files /tmp/consultas_definitivas.txt and /tmp/consultas_recarga.txt are identical
```

Comprobei que as lecturas antigas non substituíron as últimas lecturas do 7 de novembro.

Finalmente, realicei unha comprobación dos rexistros almacenados mediante Python e o driver de Cassandra.

```text
[OK] lecturas_por_aeroxerador_dia: 12096 rexistros
[OK] enerxia_por_aeroxerador_dia: 12096 rexistros
[OK] alarmas_por_dia: 131 rexistros
[OK] ultima_lectura_aeroxerador: 12 rexistros

PROBA DE RECARGA SUPERADA
Non se duplicaron os rexistros
```

Deste xeito, comprobei que a recarga dos mesmos datos non produce duplicados nin altera os resultados das consultas.

### 4.5. Conclusión

As probas realizadas permitíronme verificar o funcionamento conxunto da infraestrutura, o xerador, o modelo de datos e os scripts de carga e consultas.

A aplicación cumpre os requisitos correspondentes á issue #4 e queda preparada para as posteriores probas de consistencia, tolerancia a fallos, recuperación de nodos e crecemento do clúster.

Como limitación, a recarga dun mesmo período con datos diferentes podería requirir a eliminación das alarmas anteriores dese período. As probas de recarga realizáronse empregando a mesma semente e os mesmos datos.

## 5. Tolerancia a fallos e niveis de consistencia (Issue #5)

### 5.1. Niveis de consistencia escollidos

O keyspace `parque_eolico` está configurado con `NetworkTopologyStrategy` e un factor de replicación **$RF = 3$** no datacenter `dc1`. Isto implica que cada dato se almacena nos tres nodos do clúster (`cass1`, `cass2` e `cass3`), e que o quórum calcúlase como:

$$\text{QUORUM} = \left\lfloor \frac{RF}{2} \right\rfloor + 1 = \left\lfloor \frac{3}{2} \right\rfloor + 1 = 2 \text{ nodos}$$

En función da criticidade de cada operación do parque eólico, escolléronse os seguintes niveis de consistencia:

| Operación | Táboas implicadas | Nivel de consistencia | Xustificación |
| :--- | :--- | :---: | :--- |
| **Escribir lecturas** | `lecturas_por_aeroxerador_dia`, `enerxia_por_aeroxerador_dia`, `ultima_lectura_aeroxerador` | `ONE` | Priorízase a **dispoñibilidade e baixa latencia** na inxesta continua de telemetría (1.728 lecturas diarias). Abonda con que un único nodo confirme a escritura en disco para non perder datos aínda que caian dous servidores; os restantes sincronízanse en segundo plano mediante *Hinted Handoff* ou *Read Repair*. |
| **Ler lecturas** | `lecturas_por_aeroxerador_dia`, `enerxia_por_aeroxerador_dia`, `ultima_lectura_aeroxerador` | `QUORUM` | Require resposta de polo menos 2 nodos para asegurar que os informes diarios e cálculos de enerxía devolven información actualizada e coherente, mantendo a tolerancia ante a caída de 1 servidor. |
| **Escribir alarmas** | `alarmas_por_dia` | `QUORUM` | As alarmas son eventos críticos de seguridade e mantemento. Exíxese confirmación en polo menos 2 réplicas antes de dar a escritura por válida, evitando que unha alarma se perda se cae un nodo antes de replicar. |
| **Ler alarmas** | `alarmas_por_dia` | `QUORUM` | Ao combinar escritura en `QUORUM` (2 nodos) e lectura en `QUORUM` (2 nodos) cun factor de replicación de 3 ($2 + 2 > 3$), garántese **consistencia forte**: as lecturas sempre solapan polo menos cunha réplica actualizada e nunca devolven estados obsoletos. |

---

### 5.2. Control da consistencia desde Python (`--consistencia`)

Para realizar as probas de tolerancia a fallos directamente desde a aplicación Python (sen recorrer só a `cqlsh`), utilízase o parámetro `--consistencia` implementado nos scripts `src/consultas.py` e `src/carga.py`.

Internamente, ambos os scripts reciben o nivel indicado por liña de comandos (`ONE`, `QUORUM` ou `ALL`), tradúceno á constante correspondente de `cassandra.ConsistencyLevel` mediante `getattr(ConsistencyLevel, args.consistencia)` e asígnano directamente á propiedade `.consistency_level` das consultas preparadas (*prepared statements*) antes de executalas contra o clúster.

---

### 5.3. Probas de fallo desde Python

Partindo do clúster cos tres nodos activos (`UN`) e os 7 días de datos cargados (12.096 lecturas e 131 alarmas), realizáronse dúas probas detendo contedores de Cassandra con `docker compose stop`.

#### Proba 1: Operación exitosa cun nodo parado (`cass3` detido + `ONE`)

1. **Estado do clúster:** Detense o nodo `cass3`, quedando 2 nodos activos (`cass1` e `cass2`) de 3.
2. **Operación executada:** Lectura das alarmas do día `2026-11-01` (consulta C3) mediante `consultas.py` con nivel de consistencia `ONE`.

```bash
docker compose stop cass3
docker compose exec app python consultas.py --dia 2026-11-01 --consulta 3 --consistencia ONE
```

**Saída obtida:**

```text
PARQUE EOLICO DE MONTE BRANAS
Nivel de consistencia: ONE

=== C3. ALARMAS DO PARQUE ===
Data: 2026-11-01
2026-11-01 00:50:00 | MB-07 | Vento: 9.9 m/s | Potencia: 2475.0 kW | Temperatura: 86.0 C | Estado: alarma
2026-11-01 02:40:00 | MB-11 | Vento: 13.8 m/s | Potencia: 2993.8 kW | Temperatura: 89.0 C | Estado: alarma
2026-11-01 03:00:00 | MB-12 | Vento: 10.0 m/s | Potencia: 2500.0 kW | Temperatura: 89.0 C | Estado: alarma
2026-11-01 03:40:00 | MB-05 | Vento: 19.7 m/s | Potencia: 2994.5 kW | Temperatura: 89.0 C | Estado: alarma
2026-11-01 04:00:00 | MB-09 | Vento: 3.4 m/s | Potencia: 850.0 kW | Temperatura: 86.0 C | Estado: alarma
2026-11-01 04:10:00 | MB-10 | Vento: 11.1 m/s | Potencia: 2775.0 kW | Temperatura: 83.0 C | Estado: alarma
2026-11-01 05:50:00 | MB-05 | Vento: 20.3 m/s | Potencia: 2982.1 kW | Temperatura: 87.0 C | Estado: alarma
2026-11-01 06:50:00 | MB-12 | Vento: 15.0 m/s | Potencia: 2967.7 kW | Temperatura: 85.0 C | Estado: alarma
2026-11-01 08:10:00 | MB-09 | Vento: 23.3 m/s | Potencia: 2997.8 kW | Temperatura: 84.0 C | Estado: alarma
2026-11-01 10:40:00 | MB-02 | Vento: 22.9 m/s | Potencia: 2977.2 kW | Temperatura: 87.0 C | Estado: alarma
2026-11-01 12:00:00 | MB-09 | Vento: 3.2 m/s | Potencia: 800.0 kW | Temperatura: 89.0 C | Estado: alarma
2026-11-01 12:20:00 | MB-08 | Vento: 11.5 m/s | Potencia: 2875.0 kW | Temperatura: 87.0 C | Estado: alarma
2026-11-01 16:50:00 | MB-06 | Vento: 11.1 m/s | Potencia: 2775.0 kW | Temperatura: 84.0 C | Estado: alarma
2026-11-01 16:50:00 | MB-09 | Vento: 14.7 m/s | Potencia: 2984.0 kW | Temperatura: 81.0 C | Estado: alarma
2026-11-01 18:30:00 | MB-04 | Vento: 11.0 m/s | Potencia: 2750.0 kW | Temperatura: 87.0 C | Estado: alarma
2026-11-01 19:40:00 | MB-07 | Vento: 10.0 m/s | Potencia: 2500.0 kW | Temperatura: 86.0 C | Estado: alarma
2026-11-01 20:00:00 | MB-05 | Vento: 19.4 m/s | Potencia: 2966.6 kW | Temperatura: 88.0 C | Estado: alarma
2026-11-01 22:40:00 | MB-09 | Vento: 13.2 m/s | Potencia: 2994.8 kW | Temperatura: 85.0 C | Estado: alarma
Total de alarmas: 18
```

* **Explicación:** Cunha replicación $RF = 3$, o nivel `ONE` require unicamente **1 réplica** para responder á lectura. Ao estar detido o nodo `cass3`, o clúster dispón de **2 réplicas activas** (`cass1` e `cass2`), superando o mínimo esixido ($2 \ge 1$), polo que a consulta devólvese con éxito e mínima latencia sen interrupción do servizo.

---

#### Proba 2: Operación fallida con dous nodos parados (`cass2` e `cass3` detidos + `QUORUM`)

1. **Estado do clúster:** Detense tamén `cass2`, quedando parados 2 nodos (`cass2` e `cass3`) e só 1 nodo activo (`cass1`).
2. **Operación executada:** Intento de escritura dun novo día de lecturas mediante `carga.py` con nivel de consistencia `QUORUM`.

```bash
docker compose stop cass2
docker compose exec app python carga.py --desde 2026-11-10 --dias 1 --consistencia QUORUM
```

**Saída obtida:**

```text
Lecturas xeradas: 1728
Nivel de consistencia: QUORUM
Traceback (most recent call last):
  File "/app/carga.py", line 216, in <module>
    main()
  File "/app/carga.py", line 210, in main
    cargar_lecturas(sesion, lecturas, consistencia)
  File "/app/carga.py", line 160, in cargar_lecturas
    execute_concurrent_with_args(
  File "cassandra/concurrent.py", line 169, in cassandra.concurrent.execute_concurrent_with_args
  File "cassandra/concurrent.py", line 44, in cassandra.concurrent.execute_concurrent
  File "cassandra/concurrent.py", line 140, in cassandra.concurrent.ConcurrentExecutorListResults.execute
  File "cassandra/concurrent.py", line 71, in cassandra.concurrent._ConcurrentExecutor.execute
  File "cassandra/concurrent.py", line 154, in cassandra.concurrent.ConcurrentExecutorListResults._results
  File "cassandra/concurrent.py", line 158, in cassandra.concurrent.ConcurrentExecutorListResults._results
cassandra.cluster.NoHostAvailable: ('Unable to complete the operation against any hosts', {<Host: 172.18.0.2:9042 dc1>: Unavailable('Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level QUORUM" info={\'consistency\': \'QUORUM\', \'required_replicas\': 2, \'alive_replicas\': 1}')})
```

* **Explicación:** O nivel `QUORUM` esixe **2 réplicas dispoñibles** (`required_replicas: 2`), pero ao estaren parados `cass2` e `cass3` só queda **1 réplica activa** (`alive_replicas: 1`, correspondente a `cass1`). Como non se acada o mínimo esixido ($1 < 2$), Cassandra rexeita a operación inmediatamente lanzando a excepción `Unavailable` sen escribir datos inconsistentes.

---

#### Restauración do clúster

Tras as probas, arríncanse de novo os nodos detidos e verifícase que os tres volven estar operativos (`UN`):

```bash
docker compose start cass2 cass3
docker compose exec cass1 nodetool status
```

```text
Datacenter: dc1
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  172.18.0.3  641.25 KiB  16      100.0%            a25a8a8d-672c-4e4c-8817-0797812d8260  rack1
UN  172.18.0.4  765.87 KiB  16      100.0%            7eb1c69c-6b36-450d-af89-0e13532999df  rack1
UN  172.18.0.2  97.17 KiB   16      100.0%            2a0379c6-075c-4506-9fd5-53d62c9010e4  rack1
```

## 6. Caída dun nodo (Issue #6)

Para comprobar o comportamento do sistema ante a caida dun dos nodos, vaise a simular unha caída parcial e a incorporación de datos novos, para despois comprobar tras a recuperación do sistema a integridade dos novos datos.

### 6.1 Simular a caida dun nodo

Imos a deter o nodo 2. Para iso, usaremos o comando de docker:

```bash
docker compose stop cass2
```

Revisando co comando `docker compose --profile app ps`, podese comprobar que o nodo 2 xa non aparece na lista de nodos funcionando.

### 6.2 Carga e comprobación dos datos

Agora imos a realizar unha nova carga de datos, niste caso dun só día.

```bash
docker compose exec app python carga.py --desde 2026-11-11 --dias 1
```

Podemos utilizar o comando `docker compose exec app python consultas.py --dia 2026-11-01 --aeroxerador MB-01` para corroborar que se crearon sen problema, pese a que haxa un nodo caido.

Agora, levantase o nodo de novo mediante o comando:

```bash
docker compose start cass2
```

E finalmente, comprobar se conten os novos datos mediante o seguinte comando, e revisando que o porcentaxe de `owns` é do 100%:

```bash
docker compose exec cass2 nodetool status
```

Ademais, podese ver que a load é exactamente a mesma se cambiamos o nodo no que consultamos o status, confirmando así que os nodos comparten todos os novos datos.

#### Como conseguiu o nodo os novos datos?

O nodo caído é capaz de recuperar os novos datos unha vez volve a estar dispoñible grazas ó enfoque AP de Cassandra, que fai que se poidan seguir realizando escrituras ainda con datos caidos, inclusive se algúns se quedan desfasados. É a forma que ten Cassandra de sincronizar os nodos, o que permite que unha vez o nodo volva, os demais lle indiquen que datos ten que actualizar.

## 7. Crecemento do clúster (Issue #7)

Para demostrar a capacidade de escalabilidade horizontal da plataforma sen interromper o servizo, engadiuse un cuarto nodo (`cass4`) ao clúster en quente cos 8 días de datos xa cargados (os 7 días iniciais máis o día adicional da proba de recuperación).

### 7.1. Estado inicial antes da ampliación

Cos tres nodos en marcha e todos os datos cargados, gardouse a saída das consultas en `consultas_antes.txt` e rexistrouse o estado inicial do clúster mediante `nodetool status`:

```bash
docker compose exec -T app python consultas.py --dia 2026-11-01 --aeroxerador MB-01 > consultas_antes.txt
docker compose exec cass1 nodetool status
```

```text
Datacenter: dc1
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  172.20.0.3  125.95 KiB  16      100.0%            90f522dc-6880-4514-a5c8-a6155db72905  rack1
UN  172.20.0.2  97.16 KiB   16      100.0%            166de1c2-f706-4b02-b768-af1623285792  rack1
UN  172.20.0.4  109.72 KiB  16      100.0%            bf31591f-29aa-41c8-8c95-d1556c213aea  rack1
```

Con 3 nodos e un factor de replicación de 3, cada nodo posúe o **100,0 %** efectivo dos datos (`Owns`) e ocupa entre **97,16 KiB e 125,95 KiB** (`Load`).

### 7.2. Incorporación do cuarto nodo (`cass4`) e `nodetool cleanup`

Engadiuse o servizo `cass4` en `compose.yml` baixo o perfil `crecemento` (empregando `cass1` como semente e un volume propio `cass4_datos`) e levantouse sen parar o clúster:

```bash
docker compose --profile crecemento up -d cass4
```

Unha vez que `cass4` (`172.20.0.6`) completou a súa unión ao anel e pasou a estado `UN`, executouse `nodetool cleanup` nos tres nodos antigos:

```bash
docker compose exec cass1 nodetool cleanup
docker compose exec cass2 nodetool cleanup
docker compose exec cass3 nodetool cleanup
```

**Que fai `nodetool cleanup`:** cando se engade un nodo novo, Cassandra transfire por *streaming* as particións correspondentes aos seus novos rangos de tokens, pero non borra automaticamente os datos antigos nos nodos orixinais por seguridade. `nodetool cleanup` elimina das SSTables locais de cada nodo antigo os datos que xa non pertencen ao seu rango de tokens tras a entrada de `cass4`.

Estado do clúster tras a incorporación de `cass4` e a limpeza (`nodetool status`):

```text
Datacenter: dc1
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  172.20.0.3  679.49 KiB  16      74.7%             90f522dc-6880-4514-a5c8-a6155db72905  rack1
UN  172.20.0.2  534.88 KiB  16      74.7%             166de1c2-f706-4b02-b768-af1623285792  rack1
UN  172.20.0.6  538.03 KiB  16      73.2%             db10f144-da91-4319-8f9d-146f04b8c0f0  rack1
UN  172.20.0.4  663.27 KiB  16      77.4%             bf31591f-29aa-41c8-8c95-d1556c213aea  rack1
```

A propiedade efectiva (`Owns`) repártese de maneira equilibrada entre os catro servidores (entre o **73,2 % e o 77,4 %**, correspondente ás 3 copias repartidas entre 4 nodos), cun espazo ocupado (`Load`) de entre **534,88 KiB e 679,49 KiB** por nodo (incluíndo metadatos do sistema e *compactions*).

### 7.3. Comparación das consultas antes e despois

Finalmente, executouse de novo `consultas.py` cos mesmos parámetros iniciais e comparáronse ambos os ficheiros:

```bash
docker compose exec -T app python consultas.py --dia 2026-11-01 --aeroxerador MB-01 > consultas_despois.txt
diff -s consultas_antes.txt consultas_despois.txt
```

```text
Files consultas_antes.txt and consultas_despois.txt are identical
```

Os resultados son exactamente iguais antes e despois de ampliar o clúster, confirmando que a redistribución dos datos é transparente para a aplicación.

## 8. Presentación e defensa oral

Preparei a presentación e o guión da defensa oral do proxecto, organizando os contidos segundo os requisitos do enunciado e distribuíndo a exposición entre os catro membros do equipo.

### 8.1. Material da presentación

- [Presentación do proxecto (PowerPoint)](presentacion/presentacion_parque_eolico.pptx)
- [Guión da defensa oral (Word)](presentacion/guion_parque_eolico.docx)

A presentación está composta por sete diapositivas, cun formato visual que resume as decisións técnicas, a arquitectura, o modelo de datos e os resultados das probas realizadas.

### 8.2. Distribución da exposición

| Membro | Contido | Tempo previsto |
|---|---|---:|
| Nicolás | Infraestrutura e crecemento | 1:05 |
| Mel | Xerador de lecturas e recuperación | 0:55 |
| Aroa | Modelo de datos e consistencia | 1:25 |
| Marta | Carga de datos e consultas | 1:05 |
| Equipo | Portada e peche | 0:15 |
| **Total** | | **4:45** |

O tempo previsto respecta o límite máximo de cinco minutos establecido no enunciado.

### 8.3. Propostas de mellora

Como posibles ampliacións futuras da plataforma, propóñense:

- Incorporar un identificador de parque para xestionar varios parques eólicos.
- Conectar a plataforma cun sistema SCADA real.
- Desenvolver un panel de control para visualizar as lecturas, a produción de enerxía e as alarmas.
- Incorporar ferramentas de monitorización do clúster.
- Automatizar as probas de integración.
- Distribuír os nodos entre máquinas físicas independentes para mellorar a tolerancia a fallos.

A presentación e o guión serven como apoio á exposición e á preparación da defensa individual do proxecto.
