# Matheus Rosa

```python
In [1]: matheus.describe()
```
```
Out[1]:
foco     Produtos com IA · Agentes · RAG · Evals · ML
agora    Residência em IA · UnB/Eldorado
dtype: object
```

<!-- KOI:INICIO (gerado todo dia pelo workflow koi.yml; não editar à mão) -->
```python
In [2]: repos.linguagem.value_counts()
```
```
Out[2]:
linguagem
Python               4
JavaScript           2
Kotlin               1
TypeScript           1
Jupyter Notebook     1
Name: count, dtype: int64
```
```python
In [3]: atividade
```
```
Out[3]:
contribuicoes_total    9103
semanas_seguidas         42
dias_ativos_12m         257
dtype: int64
```
<!-- KOI:FIM (dados públicos coletados com github.com/yalongwastaken/git-koi, licença MIT) -->

```python
In [4]: atividade.plot()
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pacman/pacman-escuro.svg">
  <img src="pacman/pacman.svg" alt="Pac-Man percorrendo o calendário de contribuições do último ano">
</picture>
<!-- Pac-Man gerado com a biblioteca github.com/abozanona/pacman-contribution-graph -->

```python
In [5]: projetos
```

| Projeto | Resumo |
|---|---|
| [**erp-agent-guardrails**](https://github.com/matheushpr94/erp-agent-guardrails) | Agente de LLM que opera um ERP financeiro e só grava algo depois da confirmação do cliente. Servidor MCP em TypeScript, testes que precisam reprovar código sabotado e evals pass^k. Em produção para um cliente |
| [**vacation-rental-finance-agent**](https://github.com/matheushpr94/vacation-rental-finance-agent) | Agente financeiro de um imóvel de temporada: dedup e categorização com golden sets, LLM com saída validada, saldos e anomalias expostos por MCP. Em produção |
| [**relatorio-de-confianca-credito**](https://github.com/matheushpr94/relatorio-de-confianca-credito) | Avaliação de um modelo de crédito antes de ir para produção: custo e limiar, calibração, subgrupos com intervalo de confiança e abstenção, num relatório gerado por script |
| [**dj-vs-knn-spotify**](https://github.com/matheushpr94/dj-vs-knn-spotify) | Um kNN sobre features de áudio comparado com a regra de mixagem de um DJ: 79,6% das sugestões seriam recusadas. Análise reprodutível, com piso em cada resultado |

**Stack:** Python (pandas, scikit-learn), TypeScript/Node, MCP, LLMs, SQL/Postgres, uv.

[LinkedIn](https://www.linkedin.com/in/matheus-rosa-bbb818432/) · Brasília, DF
