#!/usr/bin/env Rscript

parse_args <- function(args) {
  res <- list(opt1 = NULL, opt2 = NULL, conflevel = 0.95)
  i <- 1
  while (i <= length(args)) {
    flag <- args[i]
    if (flag == "--opt1" && i < length(args)) {
      res$opt1 <- args[i + 1]
      i <- i + 2
    } else if (flag == "--opt2" && i < length(args)) {
      res$opt2 <- args[i + 1]
      i <- i + 2
    } else if (flag == "--conflevel" && i < length(args)) {
      res$conflevel <- as.numeric(args[i + 1])
      i <- i + 2
    } else {
      stop(paste("Argumento inválido ou incompleto:", flag))
    }
  }
  if (is.null(res$opt1) || is.null(res$opt2)) {
    stop("Uso: Rscript mine-stats.py --opt1 <arq1.csv> --opt2 <arq2.csv> --conflevel <nivel>")
  }
  if (is.na(res$conflevel) || res$conflevel <= 0 || res$conflevel >= 1) {
    stop("--conflevel deve estar no intervalo (0, 1), por exemplo 0.95.")
  }
  return(res)
}

opts <- parse_args(commandArgs(trailingOnly = TRUE))

df1 <- read.csv(opts$opt1, stringsAsFactors = FALSE)
df2 <- read.csv(opts$opt2, stringsAsFactors = FALSE)

cols <- intersect(names(df1), names(df2))
if (length(cols) == 0) {
  stop("Nenhuma coluna em comum encontrada entre os arquivos informados.")
}

alpha <- 1.0 - opts$conflevel

cat("================================================================================\n")
cat("RELATÓRIO DE COMPARAÇÃO DE ALTERNATIVAS (TESTE t-STUDENT PARA DIFERENÇA DE MÉDIAS)\n")
cat("================================================================================\n")
cat(sprintf("Alternativa 1 (--opt1): %s (n = %d)\n", opts$opt1, nrow(df1)))
cat(sprintf("Alternativa 2 (--opt2): %s (n = %d)\n", opts$opt2, nrow(df2)))
cat(sprintf("Nível de confiança    : %.2f%% (alfa = %.4f)\n", opts$conflevel * 100, alpha))
cat("--------------------------------------------------------------------------------\n\n")

for (col in cols) {
  x1 <- as.numeric(df1[[col]])
  x2 <- as.numeric(df2[[col]])
  x1 <- x1[is.finite(x1)]
  x2 <- x2[is.finite(x2)]

  cat(sprintf("Variável: %s\n", col))
  if (length(x1) < 2 || length(x2) < 2) {
    cat("  Amostra insuficiente (n < 2) para execução do teste t.\n\n")
    next
  }

  m1 <- mean(x1)
  s1 <- sd(x1)
  m2 <- mean(x2)
  s2 <- sd(x2)
  diff_mean <- m1 - m2

  cat(sprintf("  Média Opt1 : %12.4f (DP = %10.4f)\n", m1, s1))
  cat(sprintf("  Média Opt2 : %12.4f (DP = %10.4f)\n", m2, s2))
  cat(sprintf("  Diferença  : %12.4f (Opt1 - Opt2)\n", diff_mean))

  if (s1 == 0 && s2 == 0) {
    cat("  Variância nula em ambas as amostras; teste t não aplicável.\n\n")
    next
  }

  tt <- t.test(x1, x2, conf.level = opts$conflevel)
  sig <- ifelse(tt$p.value < alpha, "SIM (rejeita H0)", "NÃO (não rejeita H0)")

  cat(sprintf("  Estatística t : %10.4f | gl = %8.2f | p-valor = %.6f\n",
              as.numeric(tt$statistic), as.numeric(tt$parameter), tt$p.value))
  cat(sprintf("  IC %.1f%%      : [%12.4f, %12.4f]\n",
              opts$conflevel * 100, tt$conf.int[1], tt$conf.int[2]))
  cat(sprintf("  Significativo : %s\n\n", sig))
}

cat("================================================================================\n")
