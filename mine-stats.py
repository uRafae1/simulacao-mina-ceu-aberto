#!/usr/bin/env python3
"""Welch two-sample t tests for simulation KPI CSV files."""

import argparse
import csv
import math
import sys
from typing import Dict, List, Tuple


SIMULATION_KPIS = [
    "ORE_PRODUCTION",
    "WASTE_PRODUCTION",
    "WASTE_ORE_RATIO",
    "MEAN_QUEUE_LOADING",
    "MEAN_QUEUE_DUMPING",
    "MEAN_TOTAL_QUEUE_TIME",
    "WORKING_HOURS",
    "AVERAGE_PHYSICAL_UTILIZATION",
    "IDLE_TIME",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compara médias de KPIs de duas alternativas com teste t de Welch."
    )
    parser.add_argument("--opt1", required=True, help="CSV da Alternativa 1.")
    parser.add_argument("--opt2", required=True, help="CSV da Alternativa 2.")
    parser.add_argument(
        "--conflevel",
        type=float,
        default=0.95,
        help="Nível de confiança entre 0 e 1 (padrão: 0.95).",
    )
    args = parser.parse_args()
    if not 0.0 < args.conflevel < 1.0:
        parser.error("--conflevel deve estar no intervalo (0, 1), por exemplo 0.95.")
    return args


def read_csv(path: str) -> Tuple[List[str], List[Dict[str, str]]]:
    try:
        with open(path, newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise ValueError("arquivo CSV sem cabeçalho")
            rows = [row for row in reader if any((v or "").strip() for v in row.values())]
            return reader.fieldnames, rows
    except (OSError, csv.Error, UnicodeError, ValueError) as exc:
        raise ValueError(f"Não foi possível ler '{path}': {exc}") from exc


def finite_numeric_column(rows: List[Dict[str, str]], column: str) -> List[float]:
    values = []
    for row in rows:
        raw = row.get(column)
        if raw is None or not raw.strip():
            continue
        try:
            value = float(raw)
        except ValueError:
            continue
        if math.isfinite(value):
            values.append(value)
    return values


def beta_continued_fraction(a: float, b: float, x: float) -> float:
    """Continued fraction used by the regularized incomplete beta function."""
    max_iterations = 250
    epsilon = 3.0e-14
    tiny = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d

    for m in range(1, max_iterations + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < epsilon:
            return h
    raise ArithmeticError("Não houve convergência no cálculo da função beta.")


def regularized_beta(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return front * beta_continued_fraction(a, b, x) / a
    return 1.0 - front * beta_continued_fraction(b, a, 1.0 - x) / b


def student_t_cdf(t_value: float, degrees_freedom: float) -> float:
    if degrees_freedom <= 0.0:
        raise ValueError("Graus de liberdade devem ser positivos.")
    if t_value == 0.0:
        return 0.5
    x = degrees_freedom / (degrees_freedom + t_value * t_value)
    tail = 0.5 * regularized_beta(x, degrees_freedom / 2.0, 0.5)
    return 1.0 - tail if t_value > 0.0 else tail


def student_t_quantile(probability: float, degrees_freedom: float) -> float:
    if not 0.0 < probability < 1.0:
        raise ValueError("A probabilidade deve estar no intervalo (0, 1).")
    if probability == 0.5:
        return 0.0
    if probability < 0.5:
        return -student_t_quantile(1.0 - probability, degrees_freedom)

    low, high = 0.0, 1.0
    while student_t_cdf(high, degrees_freedom) < probability:
        high *= 2.0
    for _ in range(100):
        middle = (low + high) / 2.0
        if student_t_cdf(middle, degrees_freedom) < probability:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


def welch_test(x1: List[float], x2: List[float], conflevel: float):
    n1, n2 = len(x1), len(x2)
    mean1, mean2 = sum(x1) / n1, sum(x2) / n2
    var1 = sum((value - mean1) ** 2 for value in x1) / (n1 - 1)
    var2 = sum((value - mean2) ** 2 for value in x2) / (n2 - 1)
    difference = mean1 - mean2
    term1, term2 = var1 / n1, var2 / n2
    standard_error = math.sqrt(term1 + term2)
    degrees_freedom = (term1 + term2) ** 2 / (
        term1**2 / (n1 - 1) + term2**2 / (n2 - 1)
    )
    statistic = difference / standard_error
    beta_x = degrees_freedom / (degrees_freedom + statistic * statistic)
    p_value = regularized_beta(beta_x, degrees_freedom / 2.0, 0.5)
    alpha = 1.0 - conflevel
    critical = student_t_quantile(1.0 - alpha / 2.0, degrees_freedom)
    margin = critical * standard_error
    return mean1, math.sqrt(var1), mean2, math.sqrt(var2), difference, statistic, degrees_freedom, p_value, difference - margin, difference + margin


def main() -> int:
    args = parse_args()
    try:
        columns1, rows1 = read_csv(args.opt1)
        columns2, rows2 = read_csv(args.opt2)
        common_columns = [column for column in columns1 if column in columns2]
        if not common_columns:
            raise ValueError("Nenhuma coluna em comum encontrada entre os arquivos informados.")

        # List the simulation's six published KPIs first, then any additional
        # shared numeric columns, matching the R script's generic behavior.
        ordered_columns = [c for c in SIMULATION_KPIS if c in common_columns]
        ordered_columns.extend(c for c in common_columns if c not in SIMULATION_KPIS)

        alpha = 1.0 - args.conflevel
        print("=" * 80)
        print("RELATÓRIO DE COMPARAÇÃO DE ALTERNATIVAS (TESTE t-STUDENT PARA DIFERENÇA DE MÉDIAS)")
        print("=" * 80)
        print(f"Alternativa 1 (--opt1): {args.opt1} (n = {len(rows1)})")
        print(f"Alternativa 2 (--opt2): {args.opt2} (n = {len(rows2)})")
        print(f"Nível de confiança    : {args.conflevel * 100:.2f}% (alfa = {alpha:.4f})")
        print("-" * 80)
        print()

        for column in ordered_columns:
            x1 = finite_numeric_column(rows1, column)
            x2 = finite_numeric_column(rows2, column)
            print(f"Variável: {column}")
            if len(x1) < 2 or len(x2) < 2:
                print("  Amostra insuficiente (n < 2) para execução do teste t.\n")
                continue

            mean1 = sum(x1) / len(x1)
            mean2 = sum(x2) / len(x2)
            sd1 = math.sqrt(sum((v - mean1) ** 2 for v in x1) / (len(x1) - 1))
            sd2 = math.sqrt(sum((v - mean2) ** 2 for v in x2) / (len(x2) - 1))
            difference = mean1 - mean2
            print(f"  Média Opt1 : {mean1:12.4f} (DP = {sd1:10.4f})")
            print(f"  Média Opt2 : {mean2:12.4f} (DP = {sd2:10.4f})")
            print(f"  Diferença  : {difference:12.4f} (Opt1 - Opt2)")

            if sd1 == 0.0 and sd2 == 0.0:
                print("  Variância nula em ambas as amostras; teste t não aplicável.\n")
                continue

            result = welch_test(x1, x2, args.conflevel)
            _, _, _, _, _, statistic, degrees_freedom, p_value, ci_low, ci_high = result
            significance = "SIM (rejeita H0)" if p_value < alpha else "NÃO (não rejeita H0)"
            print(
                f"  Estatística t : {statistic:10.4f} | gl = {degrees_freedom:8.2f} "
                f"| p-valor = {p_value:.6f}"
            )
            print(f"  IC {args.conflevel * 100:.1f}%      : [{ci_low:12.4f}, {ci_high:12.4f}]")
            print(f"  Significativo : {significance}\n")
        print("=" * 80)
        return 0
    except (OSError, ValueError, ArithmeticError, ZeroDivisionError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
#!/usr/bin/env python3
"""Welch two-sample t tests for simulation KPI CSV files."""

import argparse
import csv
import math
import sys
from typing import Dict, List, Tuple


SIMULATION_KPIS = [
    "ORE_PRODUCTION",
    "WASTE_PRODUCTION",
    "WASTE_ORE_RATIO",
    "MEAN_QUEUE_LOADING",
    "MEAN_QUEUE_DUMPING",
    "MEAN_TOTAL_QUEUE_TIME",
    "WORKING_HOURS",
    "AVERAGE_PHYSICAL_UTILIZATION",
    "IDLE_TIME",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compara médias de KPIs de duas alternativas com teste t de Welch."
    )
    parser.add_argument("--opt1", required=True, help="CSV da Alternativa 1.")
    parser.add_argument("--opt2", required=True, help="CSV da Alternativa 2.")
    parser.add_argument(
        "--conflevel",
        type=float,
        default=0.95,
        help="Nível de confiança entre 0 e 1 (padrão: 0.95).",
    )
    args = parser.parse_args()
    if not 0.0 < args.conflevel < 1.0:
        parser.error("--conflevel deve estar no intervalo (0, 1), por exemplo 0.95.")
    return args


def read_csv(path: str) -> Tuple[List[str], List[Dict[str, str]]]:
    try:
        with open(path, newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise ValueError("arquivo CSV sem cabeçalho")
            rows = [row for row in reader if any((v or "").strip() for v in row.values())]
            return reader.fieldnames, rows
    except (OSError, csv.Error, UnicodeError, ValueError) as exc:
        raise ValueError(f"Não foi possível ler '{path}': {exc}") from exc


def finite_numeric_column(rows: List[Dict[str, str]], column: str) -> List[float]:
    values = []
    for row in rows:
        raw = row.get(column)
        if raw is None or not raw.strip():
            continue
        try:
            value = float(raw)
        except ValueError:
            continue
        if math.isfinite(value):
            values.append(value)
    return values


def beta_continued_fraction(a: float, b: float, x: float) -> float:
    """Continued fraction used by the regularized incomplete beta function."""
    max_iterations = 250
    epsilon = 3.0e-14
    tiny = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d

    for m in range(1, max_iterations + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < epsilon:
            return h
    raise ArithmeticError("Não houve convergência no cálculo da função beta.")


def regularized_beta(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return front * beta_continued_fraction(a, b, x) / a
    return 1.0 - front * beta_continued_fraction(b, a, 1.0 - x) / b


def student_t_cdf(t_value: float, degrees_freedom: float) -> float:
    if degrees_freedom <= 0.0:
        raise ValueError("Graus de liberdade devem ser positivos.")
    if t_value == 0.0:
        return 0.5
    x = degrees_freedom / (degrees_freedom + t_value * t_value)
    tail = 0.5 * regularized_beta(x, degrees_freedom / 2.0, 0.5)
    return 1.0 - tail if t_value > 0.0 else tail


def student_t_quantile(probability: float, degrees_freedom: float) -> float:
    if not 0.0 < probability < 1.0:
        raise ValueError("A probabilidade deve estar no intervalo (0, 1).")
    if probability == 0.5:
        return 0.0
    if probability < 0.5:
        return -student_t_quantile(1.0 - probability, degrees_freedom)

    low, high = 0.0, 1.0
    while student_t_cdf(high, degrees_freedom) < probability:
        high *= 2.0
    for _ in range(100):
        middle = (low + high) / 2.0
        if student_t_cdf(middle, degrees_freedom) < probability:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


def welch_test(x1: List[float], x2: List[float], conflevel: float):
    n1, n2 = len(x1), len(x2)
    mean1, mean2 = sum(x1) / n1, sum(x2) / n2
    var1 = sum((value - mean1) ** 2 for value in x1) / (n1 - 1)
    var2 = sum((value - mean2) ** 2 for value in x2) / (n2 - 1)
    difference = mean1 - mean2
    term1, term2 = var1 / n1, var2 / n2
    standard_error = math.sqrt(term1 + term2)
    degrees_freedom = (term1 + term2) ** 2 / (
        term1**2 / (n1 - 1) + term2**2 / (n2 - 1)
    )
    statistic = difference / standard_error
    beta_x = degrees_freedom / (degrees_freedom + statistic * statistic)
    p_value = regularized_beta(beta_x, degrees_freedom / 2.0, 0.5)
    alpha = 1.0 - conflevel
    critical = student_t_quantile(1.0 - alpha / 2.0, degrees_freedom)
    margin = critical * standard_error
    return mean1, math.sqrt(var1), mean2, math.sqrt(var2), difference, statistic, degrees_freedom, p_value, difference - margin, difference + margin


def main() -> int:
    args = parse_args()
    try:
        columns1, rows1 = read_csv(args.opt1)
        columns2, rows2 = read_csv(args.opt2)
        common_columns = [column for column in columns1 if column in columns2]
        if not common_columns:
            raise ValueError("Nenhuma coluna em comum encontrada entre os arquivos informados.")

        # List the simulation's six published KPIs first, then any additional
        # shared numeric columns, matching the R script's generic behavior.
        ordered_columns = [c for c in SIMULATION_KPIS if c in common_columns]
        ordered_columns.extend(c for c in common_columns if c not in SIMULATION_KPIS)

        alpha = 1.0 - args.conflevel
        print("=" * 80)
        print("RELATÓRIO DE COMPARAÇÃO DE ALTERNATIVAS (TESTE t-STUDENT PARA DIFERENÇA DE MÉDIAS)")
        print("=" * 80)
        print(f"Alternativa 1 (--opt1): {args.opt1} (n = {len(rows1)})")
        print(f"Alternativa 2 (--opt2): {args.opt2} (n = {len(rows2)})")
        print(f"Nível de confiança    : {args.conflevel * 100:.2f}% (alfa = {alpha:.4f})")
        print("-" * 80)
        print()

        for column in ordered_columns:
            x1 = finite_numeric_column(rows1, column)
            x2 = finite_numeric_column(rows2, column)
            print(f"Variável: {column}")
            if len(x1) < 2 or len(x2) < 2:
                print("  Amostra insuficiente (n < 2) para execução do teste t.\n")
                continue

            mean1 = sum(x1) / len(x1)
            mean2 = sum(x2) / len(x2)
            sd1 = math.sqrt(sum((v - mean1) ** 2 for v in x1) / (len(x1) - 1))
            sd2 = math.sqrt(sum((v - mean2) ** 2 for v in x2) / (len(x2) - 1))
            difference = mean1 - mean2
            print(f"  Média Opt1 : {mean1:12.4f} (DP = {sd1:10.4f})")
            print(f"  Média Opt2 : {mean2:12.4f} (DP = {sd2:10.4f})")
            print(f"  Diferença  : {difference:12.4f} (Opt1 - Opt2)")

            if sd1 == 0.0 and sd2 == 0.0:
                print("  Variância nula em ambas as amostras; teste t não aplicável.\n")
                continue

            result = welch_test(x1, x2, args.conflevel)
            _, _, _, _, _, statistic, degrees_freedom, p_value, ci_low, ci_high = result
            significance = "SIM (rejeita H0)" if p_value < alpha else "NÃO (não rejeita H0)"
            print(
                f"  Estatística t : {statistic:10.4f} | gl = {degrees_freedom:8.2f} "
                f"| p-valor = {p_value:.6f}"
            )
            print(f"  IC {args.conflevel * 100:.1f}%      : [{ci_low:12.4f}, {ci_high:12.4f}]")
            print(f"  Significativo : {significance}\n")
        print("=" * 80)
        return 0
    except (OSError, ValueError, ArithmeticError, ZeroDivisionError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
#!/usr/bin/env python3
"""Welch two-sample t tests for simulation KPI CSV files."""

import argparse
import csv
import math
import sys
from typing import Dict, List, Tuple


SIMULATION_KPIS = [
    "ORE_PRODUCTION",
    "WASTE_PRODUCTION",
    "WASTE_ORE_RATIO",
    "MEAN_QUEUE_LOADING",
    "MEAN_QUEUE_DUMPING",
    "MEAN_TOTAL_QUEUE_TIME",
    "WORKING_HOURS",
    "AVERAGE_PHYSICAL_UTILIZATION",
    "IDLE_TIME",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compara médias de KPIs de duas alternativas com teste t de Welch."
    )
    parser.add_argument("--opt1", required=True, help="CSV da Alternativa 1.")
    parser.add_argument("--opt2", required=True, help="CSV da Alternativa 2.")
    parser.add_argument(
        "--conflevel",
        type=float,
        default=0.95,
        help="Nível de confiança entre 0 e 1 (padrão: 0.95).",
    )
    args = parser.parse_args()
    if not 0.0 < args.conflevel < 1.0:
        parser.error("--conflevel deve estar no intervalo (0, 1), por exemplo 0.95.")
    return args


def read_csv(path: str) -> Tuple[List[str], List[Dict[str, str]]]:
    try:
        with open(path, newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise ValueError("arquivo CSV sem cabeçalho")
            rows = [row for row in reader if any((v or "").strip() for v in row.values())]
            return reader.fieldnames, rows
    except (OSError, csv.Error, UnicodeError, ValueError) as exc:
        raise ValueError(f"Não foi possível ler '{path}': {exc}") from exc


def finite_numeric_column(rows: List[Dict[str, str]], column: str) -> List[float]:
    values = []
    for row in rows:
        raw = row.get(column)
        if raw is None or not raw.strip():
            continue
        try:
            value = float(raw)
        except ValueError:
            continue
        if math.isfinite(value):
            values.append(value)
    return values


def beta_continued_fraction(a: float, b: float, x: float) -> float:
    """Continued fraction used by the regularized incomplete beta function."""
    max_iterations = 250
    epsilon = 3.0e-14
    tiny = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d

    for m in range(1, max_iterations + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < epsilon:
            return h
    raise ArithmeticError("Não houve convergência no cálculo da função beta.")


def regularized_beta(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return front * beta_continued_fraction(a, b, x) / a
    return 1.0 - front * beta_continued_fraction(b, a, 1.0 - x) / b


def student_t_cdf(t_value: float, degrees_freedom: float) -> float:
    if degrees_freedom <= 0.0:
        raise ValueError("Graus de liberdade devem ser positivos.")
    if t_value == 0.0:
        return 0.5
    x = degrees_freedom / (degrees_freedom + t_value * t_value)
    tail = 0.5 * regularized_beta(x, degrees_freedom / 2.0, 0.5)
    return 1.0 - tail if t_value > 0.0 else tail


def student_t_quantile(probability: float, degrees_freedom: float) -> float:
    if not 0.0 < probability < 1.0:
        raise ValueError("A probabilidade deve estar no intervalo (0, 1).")
    if probability == 0.5:
        return 0.0
    if probability < 0.5:
        return -student_t_quantile(1.0 - probability, degrees_freedom)

    low, high = 0.0, 1.0
    while student_t_cdf(high, degrees_freedom) < probability:
        high *= 2.0
    for _ in range(100):
        middle = (low + high) / 2.0
        if student_t_cdf(middle, degrees_freedom) < probability:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


def welch_test(x1: List[float], x2: List[float], conflevel: float):
    n1, n2 = len(x1), len(x2)
    mean1, mean2 = sum(x1) / n1, sum(x2) / n2
    var1 = sum((value - mean1) ** 2 for value in x1) / (n1 - 1)
    var2 = sum((value - mean2) ** 2 for value in x2) / (n2 - 1)
    difference = mean1 - mean2
    term1, term2 = var1 / n1, var2 / n2
    standard_error = math.sqrt(term1 + term2)
    degrees_freedom = (term1 + term2) ** 2 / (
        term1**2 / (n1 - 1) + term2**2 / (n2 - 1)
    )
    statistic = difference / standard_error
    beta_x = degrees_freedom / (degrees_freedom + statistic * statistic)
    p_value = regularized_beta(beta_x, degrees_freedom / 2.0, 0.5)
    alpha = 1.0 - conflevel
    critical = student_t_quantile(1.0 - alpha / 2.0, degrees_freedom)
    margin = critical * standard_error
    return mean1, math.sqrt(var1), mean2, math.sqrt(var2), difference, statistic, degrees_freedom, p_value, difference - margin, difference + margin


def main() -> int:
    args = parse_args()
    try:
        columns1, rows1 = read_csv(args.opt1)
        columns2, rows2 = read_csv(args.opt2)
        common_columns = [column for column in columns1 if column in columns2]
        if not common_columns:
            raise ValueError("Nenhuma coluna em comum encontrada entre os arquivos informados.")

        # List the simulation's six published KPIs first, then any additional
        # shared numeric columns, matching the R script's generic behavior.
        ordered_columns = [c for c in SIMULATION_KPIS if c in common_columns]
        ordered_columns.extend(c for c in common_columns if c not in SIMULATION_KPIS)

        alpha = 1.0 - args.conflevel
        print("=" * 80)
        print("RELATÓRIO DE COMPARAÇÃO DE ALTERNATIVAS (TESTE t-STUDENT PARA DIFERENÇA DE MÉDIAS)")
        print("=" * 80)
        print(f"Alternativa 1 (--opt1): {args.opt1} (n = {len(rows1)})")
        print(f"Alternativa 2 (--opt2): {args.opt2} (n = {len(rows2)})")
        print(f"Nível de confiança    : {args.conflevel * 100:.2f}% (alfa = {alpha:.4f})")
        print("-" * 80)
        print()

        for column in ordered_columns:
            x1 = finite_numeric_column(rows1, column)
            x2 = finite_numeric_column(rows2, column)
            print(f"Variável: {column}")
            if len(x1) < 2 or len(x2) < 2:
                print("  Amostra insuficiente (n < 2) para execução do teste t.\n")
                continue

            mean1 = sum(x1) / len(x1)
            mean2 = sum(x2) / len(x2)
            sd1 = math.sqrt(sum((v - mean1) ** 2 for v in x1) / (len(x1) - 1))
            sd2 = math.sqrt(sum((v - mean2) ** 2 for v in x2) / (len(x2) - 1))
            difference = mean1 - mean2
            print(f"  Média Opt1 : {mean1:12.4f} (DP = {sd1:10.4f})")
            print(f"  Média Opt2 : {mean2:12.4f} (DP = {sd2:10.4f})")
            print(f"  Diferença  : {difference:12.4f} (Opt1 - Opt2)")

            if sd1 == 0.0 and sd2 == 0.0:
                print("  Variância nula em ambas as amostras; teste t não aplicável.\n")
                continue

            result = welch_test(x1, x2, args.conflevel)
            _, _, _, _, _, statistic, degrees_freedom, p_value, ci_low, ci_high = result
            significance = "SIM (rejeita H0)" if p_value < alpha else "NÃO (não rejeita H0)"
            print(
                f"  Estatística t : {statistic:10.4f} | gl = {degrees_freedom:8.2f} "
                f"| p-valor = {p_value:.6f}"
            )
            print(f"  IC {args.conflevel * 100:.1f}%      : [{ci_low:12.4f}, {ci_high:12.4f}]")
            print(f"  Significativo : {significance}\n")
        print("=" * 80)
        return 0
    except (OSError, ValueError, ArithmeticError, ZeroDivisionError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
#!/usr/bin/env python3
"""Welch two-sample t tests for simulation KPI CSV files."""

import argparse
import csv
import math
import sys
from typing import Dict, List, Tuple


SIMULATION_KPIS = [
    "ORE_PRODUCTION",
    "WASTE_PRODUCTION",
    "WASTE_ORE_RATIO",
    "MEAN_QUEUE_LOADING",
    "MEAN_QUEUE_DUMPING",
    "MEAN_TOTAL_QUEUE_TIME",
    "WORKING_HOURS",
    "AVERAGE_PHYSICAL_UTILIZATION",
    "IDLE_TIME",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compara médias de KPIs de duas alternativas com teste t de Welch."
    )
    parser.add_argument("--opt1", required=True, help="CSV da Alternativa 1.")
    parser.add_argument("--opt2", required=True, help="CSV da Alternativa 2.")
    parser.add_argument(
        "--conflevel",
        type=float,
        default=0.95,
        help="Nível de confiança entre 0 e 1 (padrão: 0.95).",
    )
    args = parser.parse_args()
    if not 0.0 < args.conflevel < 1.0:
        parser.error("--conflevel deve estar no intervalo (0, 1), por exemplo 0.95.")
    return args


def read_csv(path: str) -> Tuple[List[str], List[Dict[str, str]]]:
    try:
        with open(path, newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise ValueError("arquivo CSV sem cabeçalho")
            rows = [row for row in reader if any((v or "").strip() for v in row.values())]
            return reader.fieldnames, rows
    except (OSError, csv.Error, UnicodeError, ValueError) as exc:
        raise ValueError(f"Não foi possível ler '{path}': {exc}") from exc


def finite_numeric_column(rows: List[Dict[str, str]], column: str) -> List[float]:
    values = []
    for row in rows:
        raw = row.get(column)
        if raw is None or not raw.strip():
            continue
        try:
            value = float(raw)
        except ValueError:
            continue
        if math.isfinite(value):
            values.append(value)
    return values


def beta_continued_fraction(a: float, b: float, x: float) -> float:
    """Continued fraction used by the regularized incomplete beta function."""
    max_iterations = 250
    epsilon = 3.0e-14
    tiny = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d

    for m in range(1, max_iterations + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < epsilon:
            return h
    raise ArithmeticError("Não houve convergência no cálculo da função beta.")


def regularized_beta(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return front * beta_continued_fraction(a, b, x) / a
    return 1.0 - front * beta_continued_fraction(b, a, 1.0 - x) / b


def student_t_cdf(t_value: float, degrees_freedom: float) -> float:
    if degrees_freedom <= 0.0:
        raise ValueError("Graus de liberdade devem ser positivos.")
    if t_value == 0.0:
        return 0.5
    x = degrees_freedom / (degrees_freedom + t_value * t_value)
    tail = 0.5 * regularized_beta(x, degrees_freedom / 2.0, 0.5)
    return 1.0 - tail if t_value > 0.0 else tail


def student_t_quantile(probability: float, degrees_freedom: float) -> float:
    if not 0.0 < probability < 1.0:
        raise ValueError("A probabilidade deve estar no intervalo (0, 1).")
    if probability == 0.5:
        return 0.0
    if probability < 0.5:
        return -student_t_quantile(1.0 - probability, degrees_freedom)

    low, high = 0.0, 1.0
    while student_t_cdf(high, degrees_freedom) < probability:
        high *= 2.0
    for _ in range(100):
        middle = (low + high) / 2.0
        if student_t_cdf(middle, degrees_freedom) < probability:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


def welch_test(x1: List[float], x2: List[float], conflevel: float):
    n1, n2 = len(x1), len(x2)
    mean1, mean2 = sum(x1) / n1, sum(x2) / n2
    var1 = sum((value - mean1) ** 2 for value in x1) / (n1 - 1)
    var2 = sum((value - mean2) ** 2 for value in x2) / (n2 - 1)
    difference = mean1 - mean2
    term1, term2 = var1 / n1, var2 / n2
    standard_error = math.sqrt(term1 + term2)
    degrees_freedom = (term1 + term2) ** 2 / (
        term1**2 / (n1 - 1) + term2**2 / (n2 - 1)
    )
    statistic = difference / standard_error
    beta_x = degrees_freedom / (degrees_freedom + statistic * statistic)
    p_value = regularized_beta(beta_x, degrees_freedom / 2.0, 0.5)
    alpha = 1.0 - conflevel
    critical = student_t_quantile(1.0 - alpha / 2.0, degrees_freedom)
    margin = critical * standard_error
    return mean1, math.sqrt(var1), mean2, math.sqrt(var2), difference, statistic, degrees_freedom, p_value, difference - margin, difference + margin


def main() -> int:
    args = parse_args()
    try:
        columns1, rows1 = read_csv(args.opt1)
        columns2, rows2 = read_csv(args.opt2)
        common_columns = [column for column in columns1 if column in columns2]
        if not common_columns:
            raise ValueError("Nenhuma coluna em comum encontrada entre os arquivos informados.")

        # List the simulation's six published KPIs first, then any additional
        # shared numeric columns, matching the R script's generic behavior.
        ordered_columns = [c for c in SIMULATION_KPIS if c in common_columns]
        ordered_columns.extend(c for c in common_columns if c not in SIMULATION_KPIS)

        alpha = 1.0 - args.conflevel
        print("=" * 80)
        print("RELATÓRIO DE COMPARAÇÃO DE ALTERNATIVAS (TESTE t-STUDENT PARA DIFERENÇA DE MÉDIAS)")
        print("=" * 80)
        print(f"Alternativa 1 (--opt1): {args.opt1} (n = {len(rows1)})")
        print(f"Alternativa 2 (--opt2): {args.opt2} (n = {len(rows2)})")
        print(f"Nível de confiança    : {args.conflevel * 100:.2f}% (alfa = {alpha:.4f})")
        print("-" * 80)
        print()

        for column in ordered_columns:
            x1 = finite_numeric_column(rows1, column)
            x2 = finite_numeric_column(rows2, column)
            print(f"Variável: {column}")
            if len(x1) < 2 or len(x2) < 2:
                print("  Amostra insuficiente (n < 2) para execução do teste t.\n")
                continue

            mean1 = sum(x1) / len(x1)
            mean2 = sum(x2) / len(x2)
            sd1 = math.sqrt(sum((v - mean1) ** 2 for v in x1) / (len(x1) - 1))
            sd2 = math.sqrt(sum((v - mean2) ** 2 for v in x2) / (len(x2) - 1))
            difference = mean1 - mean2
            print(f"  Média Opt1 : {mean1:12.4f} (DP = {sd1:10.4f})")
            print(f"  Média Opt2 : {mean2:12.4f} (DP = {sd2:10.4f})")
            print(f"  Diferença  : {difference:12.4f} (Opt1 - Opt2)")

            if sd1 == 0.0 and sd2 == 0.0:
                print("  Variância nula em ambas as amostras; teste t não aplicável.\n")
                continue

            result = welch_test(x1, x2, args.conflevel)
            _, _, _, _, _, statistic, degrees_freedom, p_value, ci_low, ci_high = result
            significance = "SIM (rejeita H0)" if p_value < alpha else "NÃO (não rejeita H0)"
            print(
                f"  Estatística t : {statistic:10.4f} | gl = {degrees_freedom:8.2f} "
                f"| p-valor = {p_value:.6f}"
            )
            print(f"  IC {args.conflevel * 100:.1f}%      : [{ci_low:12.4f}, {ci_high:12.4f}]")
            print(f"  Significativo : {significance}\n")
        print("=" * 80)
        return 0
    except (OSError, ValueError, ArithmeticError, ZeroDivisionError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
