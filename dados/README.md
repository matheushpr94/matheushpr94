# Aurora

O gerador lê um calendário local do GitHub e desenha uma coluna por dia. A altura e a cor seguem a contagem de contribuições em escala logarítmica, em relação ao dia de maior atividade. O título soma as contagens e usa a primeira e a última data do arquivo, inclusive dias com zero contribuições.

## Execução

Use Python 3.10 ou superior com a versão do Pillow fixada em [requirements-aurora.txt](requirements-aurora.txt). As fontes DejaVu Sans Bold e DejaVu Sans Mono dão o acabamento da versão Ubuntu. Se faltarem, o gerador usa a fonte incluída no Pillow.

Na raiz do repositório, com o pacote do Pillow disponível em uma pasta local de wheels, todo o processo pode rodar sem rede.

```sh
python -m pip install --no-index --find-links ./wheels -r dados/requirements-aurora.txt
python dados/aurora.py calendario.json
```

O comando grava `perfil/aurora.webp` (968 × 366, 72 quadros em 4,8 s, repetição contínua) e `perfil/aurora.jpg` (1200 × 454, relevo completo). Para experimentar em outra pasta, use `--saida previa`. Para ler da entrada padrão, use `-` no lugar do arquivo.

## Entrada

Aceita o objeto `contributionCalendar` isolado, um objeto com essa chave ou a resposta GraphQL completa em `data.user.contributionsCollection.contributionCalendar` ou `data.viewer.contributionsCollection.contributionCalendar`.

```json
{
  "totalContributions": 7,
  "weeks": [
    {
      "contributionDays": [
        {"date": "2026-01-01", "contributionCount": 0},
        {"date": "2026-01-02", "contributionCount": 7}
      ]
    }
  ]
}
```

Inclua os dias sem atividade para preservar todo o período. Datas repetidas, contagens negativas e divergências entre a soma dos dias e o campo opcional `totalContributions` interrompem a execução antes da geração.

## Atualização diária

A coleta do JSON e a publicação ficam fora do gerador. Para renovar a Aurora diariamente, a automação precisa fornecer o calendário atualizado, executar o comando e incluir os dois arquivos de `perfil/` no commit. O gerador não usa token, não consulta o GitHub e não altera o README.

Para testar, execute `python -m unittest discover -s dados -v`.
