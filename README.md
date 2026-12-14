# Despacho de caminhões em mina a céu aberto

Kauan, Lucas e Rafael | Introdução à Simulação

Qual política movimenta mais material com a mesma frota em 24 horas? O despacho dinâmico movimentou em média 350.235,36 t contra 317.494,56 t no fixo (+10,31%). A espera conjunta aumentou 1,04 s por chegada à carga. Recomendamos o dinâmico se a prioridade é a movimentação total nesta rede. Não estimamos lucro.

## Como reproduzir

Extraia o ZIP antes de rodar. No terminal da pasta, use Python 3.13, versão usada nos testes.

```sh
python -m pip install -r requirements.txt
python executar.py
python verificar.py
```

O primeiro script executa as duas políticas e substitui os CSVs da execução anterior. Para analisar somente os arquivos entregues, use `python mine-stats.py`. No Linux, ajuste o comando para python3 se necessário. Os scripts .sh são atalhos opcionais para Bash.

Para acompanhar um dia em detalhe, rode o comando abaixo. Acrescente `--dinamic` e mude a semente para 67890 para observar a primeira replicação dinâmica.

```sh
python mine-sim.py --input config-mina.dat --wasteoreratio 1.5 --horizon 24 --replication 1 --seed 12345 --payload 240 --output result-single.csv --tracing log-events-mine.dat
```

O log usa tabulações. O grafo opcional mine-start.dot representa a rede de entrada, que inclui arcos não elegíveis no experimento. Os slides 4 a 6 mostram os três fluxos de DCA-Mina.drawio, adaptados do desenho do Rafael. O slide 7 reúne os sete eventos.

## Arquivos

- mine-sim.py implementa as entidades, filas FIFO, reservas, despacho e sete funções on_fim_*. O SimPy gerencia relógio e eventos futuros.
- fixa.json e dinamica.json definem os experimentos. A chave dinamic mantém a grafia original. Os dois usam config-mina.dat, cópia de config-mina-1.dat do simulador didático, com posições iniciais, materiais e parâmetros de tempo também presentes nas tabelas da pasta Viagens reais minas.
- brutos/fixa.csv e brutos/dinamica.csv têm uma linha por replicação, sem comparação estatística. REPLICATION começa em 1. SEED é a semente inicial mais o índice da execução a partir de zero.
- mine-stats.py gera analise.csv. As colunas trazem médias, desvios amostrais, diferença dinâmica menos fixa, limites do IC de 95%, estatística t, graus de liberdade e p bilateral. Quando a biblioteca retorna zero por precisão numérica, mostramos <0.001.
- verificar.py testa as saídas e reconstrói a primeira replicação de cada política com o log de eventos.
- Slides.pdf contém a apresentação completa. A IA ChatGPT (Codex) auxiliou na revisão e implementação, testes, análise e materiais.

## Experimento

Mesmas 5 máquinas, 30 caminhões de 240 t, REM alvo 1,5, um posto por britador e 500 replicações de 24 h por política. Sementes 12345 a 12844 e 67890 a 68389. A posição inicial integra o problema, sem descarte de aquecimento. O horizonte de 24 h é escolha do grupo. O exemplo didático usa 6 h.

A política fixa distribui os caminhões no início conforme a meta de material, priorizando menor número de atribuições por máquina, depois por destino e então menor tempo previsto. Repete a combinação escolhida. A dinâmica reavalia a meta e minimiza o tempo estimado a cada despacho, incluindo o inicial. A comparação mede o efeito conjunto dessas regras.

A meta usa a massa já despachada. Abaixo da proporção, o sistema prioriza estéril. Acima, minério. No empate e no primeiro despacho, a chance de estéril é 60%. MTSCT estima a duração somando viagens, manobras aplicáveis, serviços e espera. Cada caminhão a caminho conta como compromisso, sem bloquear fisicamente o recurso. A previsão usa tempos médios completos para quem está em serviço e não conhece o tempo restante exato.

Frentes de minério 9639 e 9819. Frentes de estéril 9712, 9687 e 9793. Exigimos arco carregado e material compatível, com retorno vazio documentado para todas as cinco frentes. Restam 14 pares e seis destinos (168, 556, 2252 para minério e 170, 553, 1765 para estéril). É uma restrição experimental para evitar imputar tempos faltantes. Os tempos seguem normais com piso zero e parâmetros por etapa e trajeto. Os zeros de entrada foram mantidos. Estéril vai direto à pilha. Minério exige vaga e manobra. Não há novo despacho nos últimos 15 minutos. Eventos no instante de corte ou depois ficam fora do dia.

## Eventos do DCA

FIM_ALOCACAO acontece no relógio zero para a alocação inicial de ambas as políticas. No fim do basculamento de minério, o caminhão libera a vaga ou transfere o atendimento ao primeiro da fila. O estéril não disputa vaga. Restando até 15 minutos, não há novo despacho. Caso contrário, a fixa segue a rota original (REDESPACHO no log). A dinâmica agenda FIM_ALOCACAO no mesmo instante, registra os compromissos de carga e, para minério, de descarga, e agenda a chegada à máquina. A decisão não adiciona tempo, mas a ordem de processamento de eventos simultâneos pode mudar a sequência de sorteios.

O desenho original trazia tempos triangulares e uma manobra constante. A adaptação mantém as tabelas por trajeto e local do material de aula. O verificador testa também cada retorno à alocação no registro da primeira execução de cada política.

## Indicadores por replicação

- TOTAL_TONNES soma ORE_PRODUCTION (minério) e WASTE_PRODUCTION (estéril) em t efetivamente descarregadas. WASTE_ORE_RATIO divide a segunda pela primeira.
- MEAN_LOADED_TRAVEL é a duração média sorteada em minutos das viagens cheias iniciadas, inclusive a duração prevista das ainda em trânsito no corte.
- MEAN_QUEUE_LOADING usa espera na carga por chegada à máquina. MEAN_QUEUE_DUMPING usa espera no britador por chegada de minério. MEAN_TOTAL_QUEUE_TIME soma os minutos nas duas filas e divide pelas chegadas à carga. Incluímos esperas nulas e a parcela já transcorrida das esperas em aberto. Todos em minutos.
- WORKING_HOURS soma as horas ocupadas das cinco máquinas, incluindo manobra. AVERAGE_PHYSICAL_UTILIZATION divide esse tempo por 120 horas e multiplica por 100. IDLE_TIME é o percentual complementar.

## Interpretação

Teste t de Welch bilateral para grupos independentes, nível de 5%. A unidade é um dia simulado. Para o indicador principal TOTAL_TONNES, a diferença média é +32.740,80 t, IC de 95% de +32.564,80 a +32.916,80 t, p < 0,001. Rejeitamos igualdade das médias. Outros testes são exploratórios, sem ajuste de multiplicidade. Os resultados dependem da rede, das distribuições e das regras adotadas. O modelo não inclui congestionamento viário, falhas mecânicas ou custos. As verificações são internas e não estabelecem validação de campo.
