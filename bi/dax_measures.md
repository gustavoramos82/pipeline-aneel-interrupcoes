# Medidas DAX e Modelo Power BI — Interrupções ANEEL (2025–2026)

## 1. Fontes (Parquets em `data\gold\`)

Crie o parâmetro `pGoldPath` (ex.: `C:\...\pipeline-aneel-interrupcoes\data\gold`) e carregue cada arquivo em modo **Import**, sem transformações pesadas no Power Query:

- `f_interrupcoes.parquet`
- `f_conjunto_universo_mes.parquet`
- `d_calendario.parquet` (marcar como **Tabela de datas** usando `data`)
- `d_distribuidora.parquet`
- `d_conjunto_eletrico.parquet`
- `d_causa_interrupcao.parquet`
- `mart_qualidade_ingestao.parquet` (independente, usada na aba de Auditoria)

## 2. Relacionamentos (`1:*`, filtro cruzado em direção única)

Desative a autodetecção de relacionamentos e crie exatamente:

- `d_calendario[data_sk]` (1) -> (*) `f_interrupcoes[data_mes_sk]`
- `d_calendario[data_sk]` (1) -> (*) `f_conjunto_universo_mes[data_mes_sk]`
- `d_distribuidora[cnpj_distribuidora]` (1) -> (*) `f_interrupcoes[cnpj_distribuidora]`
- `d_distribuidora[cnpj_distribuidora]` (1) -> (*) `f_conjunto_universo_mes[cnpj_distribuidora]`
- `d_conjunto_eletrico[sk_conjunto]` (1) -> (*) `f_interrupcoes[sk_conjunto]`
- `d_conjunto_eletrico[sk_conjunto]` (1) -> (*) `f_conjunto_universo_mes[sk_conjunto]`
- `d_causa_interrupcao[sk_causa]` (1) -> (*) `f_interrupcoes[sk_causa]`

**Regra crítica:** nunca ligue `f_interrupcoes` diretamente a `f_conjunto_universo_mes`.
Aplique filtro global de relatório `d_calendario[fl_competencia_completa] = TRUE()` para excluir `2026-11` (apenas 622 linhas) e `2026-12` (vazio) dos indicadores principais.

## 3. Medidas DAX (tabela `_Medidas`)

```dax
CHI (h) =
SUM(f_interrupcoes[chi_horas])

Interrupcoes =
SUM(f_interrupcoes[qtd_interrupcoes])

UCs Atingidas =
SUM(f_interrupcoes[qtd_ucs_afetadas])

Duracao Total (h) =
SUM(f_interrupcoes[duracao_horas_soma])

-- Denominador mensal separado da fato de eventos (evita fan-out)
UCs Base (Media Mensal) =
AVERAGEX(
    FILTER(
        VALUES(d_calendario[ano_mes_ref]),
        NOT ISBLANK(CALCULATE(SUM(f_conjunto_universo_mes[qtd_ucs_ativas_conjunto])))
    ),
    CALCULATE(SUM(f_conjunto_universo_mes[qtd_ucs_ativas_conjunto]))
)

-- DEC/FEC Bruto: desconsidera eventos < 3 min, sem aplicar expurgos regulatórios
DEC Bruto (h) =
DIVIDE(
    CALCULATE([CHI (h)], f_interrupcoes[fl_curta_duracao] = FALSE()),
    [UCs Base (Media Mensal)]
)

FEC Bruto (x) =
DIVIDE(
    CALCULATE([UCs Atingidas], f_interrupcoes[fl_curta_duracao] = FALSE()),
    [UCs Base (Media Mensal)]
)

-- Soma mês a mês para acumulado anual/período
DEC Bruto Acumulado (h) =
SUMX(
    VALUES(d_calendario[ano_mes_ref]),
    [DEC Bruto (h)]
)

FEC Bruto Acumulado (x) =
SUMX(
    VALUES(d_calendario[ano_mes_ref]),
    [FEC Bruto (x)]
)

-- Exclusivo de 2026 (em 2025 fl_expurgada = NULL até mapear IdeMotivoInterrupcao)
DEC Sem Expurgo 2026 (h) =
DIVIDE(
    CALCULATE(
        [CHI (h)],
        f_interrupcoes[fl_curta_duracao] = FALSE(),
        f_interrupcoes[fl_expurgada] = FALSE()
    ),
    CALCULATE(
        [UCs Base (Media Mensal)],
        f_conjunto_universo_mes[ano_mes_ref] >= "2026-01"
    )
)

FEC Sem Expurgo 2026 (x) =
DIVIDE(
    CALCULATE(
        [UCs Atingidas],
        f_interrupcoes[fl_curta_duracao] = FALSE(),
        f_interrupcoes[fl_expurgada] = FALSE()
    ),
    CALCULATE(
        [UCs Base (Media Mensal)],
        f_conjunto_universo_mes[ano_mes_ref] >= "2026-01"
    )
)

% CHI Nao Programada =
DIVIDE(
    CALCULATE([CHI (h)], d_causa_interrupcao[dsc_tipo_interrupcao] = "Não Programada"),
    [CHI (h)]
)

% CHI Expurgado (2026) =
VAR Chi2026 = CALCULATE([CHI (h)], f_interrupcoes[schema_version] = "layout_b_2026_plus")
VAR ChiExp = CALCULATE([CHI (h)], f_interrupcoes[fl_expurgada] = TRUE())
RETURN
DIVIDE(ChiExp, Chi2026)
```

## 4. Estrutura sugerida de páginas

1. **Executivo:** filtros por Distribuidora, UF/Região, Ano/Mês e Tipo; cartões de `DEC Bruto Acumulado (h)`, `FEC Bruto Acumulado (x)`, `CHI (h)`, `% CHI Nao Programada` e evolução mensal.
2. **Ranking & Distribuidoras:** comparativo entre as 51–52 distribuidoras (DEC/FEC bruto vs. volume de UCs atendidas e % não programada).
3. **Pareto & Causas:** conjuntos elétricos críticos, fatos geradores, localização urbana/rural (2026) e motivos de expurgo (2026, com `DEC Bruto` vs. `DEC Sem Expurgo 2026`).
4. **Qualidade & Auditoria:** tabela direta de `mart_qualidade_ingestao` (`qtd_duplicatas_removidas`, `qtd_datas_futuras`, `qtd_datas_nulas`, `pct_curta_duracao`) e nota metodológica sobre diferença entre cálculo bruto e indicadores oficiais do PRODIST Módulo 8.