# p2-parque-eolico

## 1. Infraestrutura e arranque do clúster

### Estrutura do repositorio
- `compose.yaml`: definición dos 3 nodos de Cassandra (`cass1`, `cass2`, `cass3`) e do contedor cliente `app`.
- `cql/esquema.cql`: creación do *keyspace* `parque_eolico` (factor de replicación 3 en `dc1`) e das táboas.
- `src/`: scripts en Python e dependencias (`requirements.txt`).

### Arrancar o clúster de Cassandra
Para levantar os tres nodos en segundo plano (arrancan de xeito secuencial grazas aos *healthchecks*):
```bash
docker compose up -d
```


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
- Utilicei insercións concorrentes, cun máximo de 32 operacións simultáneas.
- Engadín un parámetro para seleccionar o nivel de consistencia.
- Utilicei a data e hora da lectura como marca temporal de escritura na táboa de últimas lecturas mediante `USING TIMESTAMP`, evitando que unha lectura antiga substitúa outra máis recente.

#### Execución

Unha vez integrado o xerador de lecturas e creado o esquema definitivo, o comando de carga será:

```bash
docker compose exec app python carga.py --desde 2026-11-01 --dias 7 --semente 28
```

Parámetros dispoñibles:

| Parámetro | Descrición | Valor por defecto |
|---|---|---|
| `--desde` | Data inicial das lecturas | Obrigatorio |
| `--dias` | Número de días | 7 |
| `--semente` | Semente para reproducir os datos | 28 |
| `--consistencia` | Nivel de consistencia: ONE, QUORUM ou ALL | QUORUM |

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

Utilicei o tipo `Decimal` para manter a precisión dos cálculos e expresar o resultado en kWh.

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
| `--consistencia` | Nivel de consistencia | QUORUM |

A consulta C4 devolve as últimas lecturas dispoñibles, independentemente da data indicada no parámetro `--dia`.

### 4.3. Probas de funcionamento

Realicei as probas desde o contedor `app`, conectado á mesma rede Docker que os tres nodos de Cassandra.

Durante as probas utilicei un nivel de consistencia QUORUM.

#### Proba 1. Carga dun día

Carguei as lecturas correspondentes ao 1 de novembro de 2026, empregando a semente 28.

| Táboa | Rexistros almacenados |
|---|---:|
| Lecturas | 1728 |
| Enerxía | 1728 |
| Alarmas | 55 |
| Últimas lecturas | 12 |

Comprobei mediante consultas CQL que o número de rexistros almacenados coincidía co resultado do script de carga.

#### Proba 2. Validación das consultas

Executei as catro consultas e obtiven os seguintes resultados:

| Consulta | Resultado |
|---|---|
| C1 | 144 lecturas de MB-01, en orde descendente |
| C2 | 44972,73 kWh producidos por MB-01 |
| C3 | 55 alarmas en orde cronolóxica |
| C4 | 12 últimas lecturas, correspondentes ás 23:50 |

#### Proba 3. Carga de sete días

Ampliei a carga ao período comprendido entre o 1 e o 7 de novembro de 2026.

| Táboa | Rexistros almacenados |
|---|---:|
| Lecturas | 12096 |
| Enerxía | 12096 |
| Alarmas | 343 |
| Últimas lecturas | 12 |

Comprobei que non se duplicaron as filas correspondentes ao primeiro día, xa que Cassandra utiliza as claves primarias para identificar cada rexistro.

#### Proba 4. Protección fronte a lecturas antigas

Despois de cargar os sete días, gardei a saída da consulta C4 nun ficheiro temporal.

Volvín cargar as lecturas do primeiro día e executei novamente a consulta C4, gardando o resultado noutro ficheiro.

Comparei ambos os ficheiros:

```bash
diff -s /tmp/ultimas_antes.txt /tmp/ultimas_despois.txt
```

Resultado:

```text
Files /tmp/ultimas_antes.txt and /tmp/ultimas_despois.txt are identical
```

Deste xeito, comprobei que a carga de lecturas antigas non substitúe as lecturas máis recentes dos aeroxeradores.

### 4.4. Estado da integración

As probas realizáronse empregando versións provisionais do xerador de lecturas (Issue #2) e do modelo de datos (Issue #3), sen modificar as ramas dos demais membros do grupo.

Os resultados validan o funcionamento da carga e das consultas, pero será necesario repetir as probas de integración cando estean dispoñibles as versións definitivas das dependencias.

O número de alarmas poderá variar tras as correccións do xerador.
