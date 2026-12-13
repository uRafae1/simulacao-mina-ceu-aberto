# Simulação de mina a céu aberto

Simulador de eventos discretos em Python/SimPy para transporte por caminhões entre máquinas de carga e pontos de descarga.

## Estratégias de alocação

Sem `--dinamic`, o simulador utiliza alocação fixa. No início do turno, cada caminhão recebe uma máquina e um destino compatíveis com o material escolhido pela regra REM existente. A escolha considera as atribuições iniciais já feitas, balanceando a quantidade de caminhões por máquina e destino. A combinação fica fixa até o fim do turno.

Com `--dinamic`, o caminhão escolhe novamente uma combinação compatível ao concluir o basculamento e iniciar outro ciclo. A regra REM continua definindo o material a movimentar. Entre as máquinas desse material e seus destinos válidos, o MTSCT seleciona a alternativa com o menor tempo estimado.

### Estimativa MTSCT

Para cada alternativa, são somados os tempos médios de deslocamento vazio, espera na máquina, manobra de carga, carregamento, deslocamento carregado, espera no destino, manobra de descarga e basculamento:

```text
MTSCT = deslocamento vazio
      + espera estimada na máquina
      + manobra de carga
      + carregamento
      + deslocamento carregado
      + espera estimada no destino
      + manobra de descarga
      + basculamento
```

Os tempos de serviço usam as médias definidas no arquivo de entrada (por exemplo `MOV.VAZIO`, `CARGA` e `BASCULAMENTO`). Na execução dos eventos, os tempos continuam sendo sorteados pelas distribuições normais configuradas, como antes.

A espera estimada na máquina usa a fila atual, o estado ocupado/livre e as reservas de caminhões em deslocamento para essa máquina, multiplicados pelo tempo médio de serviço de carga. Para britador de minério, a espera considera sua fila, slots livres e caminhões já comprometidos a caminho. O modelo não estima congestionamento em estradas. Destinos de estéril não têm fila modelada, portanto sua espera estimada é zero.

### Reservas e compatibilidade

As reservas são registros usados pelo MTSCT para estimar a espera futura e evitar que a escolha ignore caminhões já comprometidos com uma alternativa. No despacho, o sistema registra a máquina escolhida e, para minério, o britador de destino. Essas reservas entram na contagem de caminhões a caminho usada no cálculo do tempo de espera; elas não bloqueiam os recursos nem substituem as filas, a ocupação das máquinas ou os slots da simulação.

Quando o caminhão chega à máquina, sua reserva para essa máquina é retirada e a fila ou o estado de ocupação passa a contabilizá-lo. A reserva do britador de minério permanece até a chegada do caminhão carregado; então é retirada e a fila ou o slot real assume essa contabilização. No novo despacho, qualquer reserva anterior ainda ativa é liberada antes do registro do próximo compromisso. Os destinos de estéril não recebem reserva de fila, pois essa fila não está modelada.

As alternativas respeitam a compatibilidade entre material da máquina, destino e arco `MOV.CHEIO`. A seleção REM permanece a existente no simulador.

## Como executar

### Preparar o ambiente

Requer Python 3 e as dependências do simulador:

```bash
python3 -m pip install numpy simpy
chmod +x run-experiment.sh run-single.sh
```

O relatório estatístico (`mine-stats.py`) usa apenas a biblioteca padrão.

### Scripts de execução

Para comparar os dois modos com a configuração `config-mina.dat`, execute:

```bash
./run-experiment.sh
```

O script roda 500 replicações de 24 horas para cada alternativa: a Alternativa 1 usa alocação fixa e a Alternativa 2 usa MTSCT. Em seguida, compara `result-mina-1.csv` e `result-mina-2.csv` com `mine-stats.py`.

Para uma replicação rápida do cenário, com rastreamento de eventos:

```bash
./run-single.sh             # alocação fixa
./run-single.sh --dinamic   # alocação dinâmica MTSCT
```

O relatório estatístico também pode ser executado separadamente. Ele usa teste t de Welch, intervalo de confiança bilateral e teste de significância; o nível de confiança padrão é 95%:

```bash
python3 mine-stats.py --opt1 result-mina-1.csv --opt2 result-mina-2.csv --conflevel 0.95
```

## KPIs disponíveis

O CSV mantém os indicadores existentes:

- `ORE_PRODUCTION`: produção de minério em toneladas.
- `WASTE_PRODUCTION`: produção de estéril em toneladas.
- `WASTE_ORE_RATIO`: relação entre toneladas de estéril e minério.
- `MEAN_QUEUE_LOADING`: espera média nas filas de carregamento, em minutos.
- `MEAN_QUEUE_DUMPING`: espera média nas filas de descarga de minério, em minutos.
- `MEAN_TOTAL_QUEUE_TIME`: soma das esperas médias de carregamento e descarga, em minutos por ciclo.
- `IDLE_TIME`: percentual de tempo ocioso agregado das máquinas de carga.
- `WORKING_HOURS`: total de horas operacionais acumuladas por todas as máquinas de carga durante a replicação (máquina-horas).
- `AVERAGE_PHYSICAL_UTILIZATION`: média da utilização operacional de todas as máquinas de carga, ponderada pelas horas disponíveis.

`MEAN_TOTAL_QUEUE_TIME` é calculado como `MEAN_QUEUE_LOADING + MEAN_QUEUE_DUMPING`; o tempo de descarga corresponde às filas de minério modeladas. Se não houver chegadas a uma fila durante a replicação, sua média é zero.

`AVERAGE_PHYSICAL_UTILIZATION` é calculada por `soma das horas em trabalho / (número de máquinas × horas da simulação) × 100`. O tempo em trabalho é obtido internamente para cada máquina como `horizonte da simulação − tempo ocioso acumulado`; conta o período em manobra de carga ou carregamento e é limitado ao horizonte. O CSV exibe somente o total de horas trabalhadas da frota e a utilização média agregada, sem valores individuais por máquina. Tempo aguardando na fila não é trabalho operacional. A média agregada é complementar ao `IDLE_TIME`.

## Metodologia e referências

A política dinâmica segue o critério MTSCT (*Minimizing Truck Semi-Cycle Time*) apresentado por Zeng, Baafi e Fan (2022). O artigo fundamenta a seleção da alternativa pelo menor tempo estimado de semicírculo; as reservas são a adaptação operacional necessária para que os caminhões já despachados participem da estimativa deste simulador por eventos discretos.

ZENG, W.; BAAFI, E. Y.; FAN, H. **A simulation model to study truck-allocation options**. *Journal of the Southern African Institute of Mining and Metallurgy*, v. 122, n. 12, p. 741–750, 2022. [DOI: 10.17159/2411-9717/2100/2022](https://doi.org/10.17159/2411-9717/2100/2022). [Texto completo SciELO](https://www.scielo.org.za/scielo.php?pid=S2225-62532022001200011&script=sci_arttext).

## Premissas e limitações

- A fila de descarga só existe para destinos de minério (britadores) no modelo atual.
- A espera futura em destinos de estéril é zero; nenhuma fila nova foi criada.
- Não há dados detalhados de estradas, cruzamentos ou interferências, portanto congestionamento em vias não é estimado.
- O algoritmo usa médias dos tempos de configuração para decidir, mas a simulação continua com tempos aleatórios.
