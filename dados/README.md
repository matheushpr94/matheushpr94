# Aurora

O gerador transforma o calendário do GitHub em uma animação da Chapada dos Veadeiros. Ao pôr do sol, cada quadrado representa um dia. As cores indicam 0, 1–4, 5–14, 15–37, 38–85 ou 86 ou mais contribuições. As semanas começam no domingo.

Quando anoitece, os dias ativos se agrupam por mês e formam uma constelação. A altura de cada estrela representa o total mensal. O maior total positivo recebe destaque em dourado. A soma e as datas do cabeçalho vêm dos dias fornecidos, inclusive os sem atividade. O primeiro e o último mês podem ser parciais.

## Execução

Use Python 3.11 ou superior com as versões do Pillow e do NumPy fixadas em [requirements-aurora.txt](requirements-aurora.txt). As fontes DejaVu Sans Bold e DejaVu Sans Mono dão o acabamento da versão Ubuntu. Se faltarem, o gerador usa a fonte incluída no Pillow.

Na raiz do repositório, com os dois pacotes disponíveis em uma pasta local de wheels, todo o processo pode rodar sem rede.

```sh
python -m pip install --no-index --find-links ./wheels -r dados/requirements-aurora.txt
python dados/aurora.py calendario.json
```

O comando grava `perfil/aurora.webp` (968 × 366, 144 quadros em 12 s, repetição contínua) e `perfil/aurora.jpg` (1200 × 454, constelação para quem prefere movimento reduzido). Para experimentar em outra pasta, use `--saida previa`. Para ler da entrada padrão, use `-` no lugar do arquivo.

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

O [workflow Perfil](../.github/workflows/perfil.yml) está agendado para 00h20 UTC (21h20 em Brasília). Ele consulta o calendário público dos últimos 12 meses via GraphQL, guarda o JSON em uma pasta temporária e executa o gerador em um ambiente Python isolado. O gerador não usa token, não consulta o GitHub e não altera o README.

Quando há mudanças, o workflow publica o WebP e o JPG junto com as estatísticas e os calendários em SVG. Para antecipar uma atualização, use [Actions → Perfil → Run workflow](https://github.com/matheushpr94/matheushpr94/actions/workflows/perfil.yml) na branch `main`.

Para testar, execute `python -m unittest discover -s dados -v`.
