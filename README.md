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

Cada despacho reserva a máquina e, quando aplicável, o britador de minério para o caminhão enquanto ele está em deslocamento. Ao chegar à máquina, a reserva da máquina é transferida para a fila/ocupação simulada; a reserva do destino permanece até a chegada carregado, quando a fila ou o slot passa a representar o caminhão. No redespacho, a reserva anterior é liberada antes do novo compromisso. Isso evita que despachos no mesmo instante ignorem caminhões ainda em viagem.

As alternativas respeitam a compatibilidade entre material da máquina, destino e arco `MOV.CHEIO`. A seleção REM permanece a existente no simulador.

## Como executar

Alocação fixa:

```bash
python mine-sim.py --input config-mina.dat --wasteoreration 1.5 --horizon 6 --replication 1 --seed 12345 --payload 240 --output resultado-fixo.csv
```

Alocação dinâmica MTSCT:

```bash
python mine-sim.py --input config-mina.dat --wasteoreration 1.5 --horizon 6 --replication 1 --seed 12345 --payload 240 --output resultado-mtsct.csv --dinamic
```

A grafia do argumento é exatamente `--dinamic`. As opções de rastreamento (`--tracing`) continuam disponíveis nas duas modalidades.

### Scripts de execução

`run-experiment.sh` executa as alternativas 1 e 2 e depois compara os CSVs:

```bash
bash run-experiment.sh                 # ambas fixas
bash run-experiment.sh --dinamic       # ambas com MTSCT
bash run-experiment.sh --dinamic-opt1  # só a Alternativa 1 com MTSCT
bash run-experiment.sh --dinamic-opt2  # só a Alternativa 2 com MTSCT
```

`run-single.sh` executa uma replicação do cenário de teste, com rastreamento habilitado:

```bash
bash run-single.sh             # alocação fixa
bash run-single.sh --dinamic   # alocação dinâmica MTSCT
```

## KPIs disponíveis

O CSV mantém os indicadores existentes:

- `ORE_PRODUCTION`: produção de minério em toneladas.
- `WASTE_PRODUCTION`: produção de estéril em toneladas.
- `WASTE_ORE_RATIO`: relação entre toneladas de estéril e minério.
- `MEAN_QUEUE_LOADING`: espera média nas filas de carregamento, em minutos.
- `MEAN_QUEUE_DUMPING`: espera média nas filas de descarga de minério, em minutos.
- `IDLE_TIME`: percentual de tempo ocioso agregado das máquinas de carga.

## Metodologia e referências

A política dinâmica segue o critério MTSCT (*Minimizing Truck Semi-Cycle Time*) apresentado por Zeng, Baafi e Fan (2022). O artigo fundamenta a seleção da alternativa pelo menor tempo estimado de semicírculo; as reservas são a adaptação operacional necessária para que os caminhões já despachados participem da estimativa deste simulador por eventos discretos.

ZENG, W.; BAAFI, E. Y.; FAN, H. **A simulation model to study truck-allocation options**. *Journal of the Southern African Institute of Mining and Metallurgy*, v. 122, n. 12, p. 741–750, 2022. [DOI: 10.17159/2411-9717/2100/2022](https://doi.org/10.17159/2411-9717/2100/2022). [Texto completo SciELO](https://www.scielo.org.za/scielo.php?pid=S2225-62532022001200011&script=sci_arttext).

## Premissas e limitações

- A fila de descarga só existe para destinos de minério (britadores) no modelo atual.
- A espera futura em destinos de estéril é zero; nenhuma fila nova foi criada.
- Não há dados detalhados de estradas, cruzamentos ou interferências, portanto congestionamento em vias não é estimado.
- O algoritmo usa médias dos tempos de configuração para decidir, mas a simulação continua com tempos aleatórios.
