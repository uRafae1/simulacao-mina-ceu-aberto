"""Diferença dinâmica menos fixa. Cada linha de entrada é uma replicação."""
import argparse
import csv
import numpy as np
from scipy.stats import ttest_ind

parser = argparse.ArgumentParser()
parser.add_argument("--opt1", default="brutos/fixa.csv")
parser.add_argument("--opt2", default="brutos/dinamica.csv")
parser.add_argument("--conflevel", type=float, default=0.95)
args = parser.parse_args()

def ler(nome):
    dados = np.genfromtxt(nome, names=True, delimiter=",")
    if dados.size < 2 or not all(np.isfinite(dados[k]).all() for k in dados.dtype.names):
        raise ValueError("São necessárias replicações válidas.")
    return dados

fixa, dinamica = ler(args.opt1), ler(args.opt2)
with open("analise.csv", "w", newline="", encoding="utf8") as arquivo:
    tabela = csv.writer(arquivo)
    tabela.writerow(["KPI", "media_fixa", "media_dinamica", "dp_fixa", "dp_dinamica",
                     "diferenca", "ic_inf", "ic_sup", "t", "gl", "p_bilateral"])
    for kpi in fixa.dtype.names:
        if kpi in ("REPLICATION", "SEED"):
            continue
        a, b = fixa[kpi], dinamica[kpi]
        teste = ttest_ind(b, a, equal_var=False)
        ic = teste.confidence_interval(args.conflevel)
        delta = b.mean() - a.mean()
        p = teste.pvalue if teste.pvalue > 0 else "<0.001"
        tabela.writerow([kpi, a.mean(), b.mean(), a.std(ddof=1), b.std(ddof=1),
                         delta, ic.low, ic.high, teste.statistic, teste.df, p])
        print(f"{kpi}: {a.mean():.4f} -> {b.mean():.4f}  diferença {delta:.4f} "
              f"IC {args.conflevel:.0%} [{ic.low:.4f}, {ic.high:.4f}] p {p}")
