"""Atualiza as células In [2] e In [3] do README do perfil com os dados públicos do dia.

Uso (pelo workflow perfil.yml):
    python dados/atualizar.py <snapshot.json> README.md

O snapshot vem do `git-koi collect` (só a coleta: o desenho do koi não é mais usado).
Só o trecho entre os marcadores DADOS:INICIO e DADOS:FIM é reescrito. Antes de gravar,
o script confere que nada das versões antigas do perfil voltou ao README; se voltou, aborta
e o workflow não faz commit.
"""
import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

INICIO = "<!-- DADOS:INICIO (gerado todo dia pelo workflow perfil.yml; não editar à mão) -->"
FIM = "<!-- DADOS:FIM (dados públicos coletados com github.com/yalongwastaken/git-koi, licença MIT) -->"
PADRAO = re.compile(r"<!-- DADOS:INICIO.*?<!-- DADOS:FIM[^>]*-->", re.S)

# Trechos das versões antigas do perfil que não podem reaparecer.
PROIBIDOS = [
    "Um koi que cresce",
    "koi/",
    "pacman/",
    "KOI:INICIO",
    "Estudante de Ciência da Computação",
]


def medidas(snap: dict) -> dict:
    repos = [r for r in snap["repositories"]
             if r["visibility"] == "public" and not r["is_fork"] and r.get("primary_language")]
    linguas = Counter(r["primary_language"] for r in repos)
    dias = {date.fromisoformat(d["date"]): d["contribution_count"]
            for d in snap["contribution_history"]["days"]}
    ultimo = max(dias)
    semanas: dict[date, int] = {}
    for dia, n in dias.items():
        seg = dia - timedelta(days=dia.weekday())
        semanas[seg] = semanas.get(seg, 0) + (1 if n > 0 else 0)
    s = ultimo - timedelta(days=ultimo.weekday())
    if semanas.get(s, 0) == 0:  # semana em curso ainda sem atividade não quebra a sequência
        s -= timedelta(days=7)
    seq = 0
    while semanas.get(s, 0) > 0:
        seq += 1
        s -= timedelta(days=7)
    ativos_ano = sum(1 for d, n in dias.items() if d > ultimo - timedelta(days=365) and n > 0)
    return {"linguas": linguas, "total": sum(dias.values()), "seq": seq, "ativos_ano": ativos_ano}


def bloco(m: dict) -> str:
    linguas = m["linguas"].most_common()
    larg = max([len("linguagem")] + [len(l) for l, _ in linguas]) + 4
    ling = "\n".join(f"{l:<{larg}}{n:>2}" for l, n in linguas)
    ativ = [("contribuicoes_total", str(m["total"])),
            ("semanas_seguidas", str(m["seq"])),
            ("dias_ativos_12m", str(m["ativos_ano"]))]
    la = max(len(k) for k, _ in ativ) + 4
    lv = max(len(v) for _, v in ativ)
    atividade = "\n".join(f"{k:<{la}}{v:>{lv}}" for k, v in ativ)
    return (
        f"{INICIO}\n"
        "```python\nIn [2]: repos.linguagem.value_counts()\n```\n"
        f"```\nOut[2]:\nlinguagem\n{ling}\nName: count, dtype: int64\n```\n"
        "```python\nIn [3]: atividade\n```\n"
        f"```\nOut[3]:\n{atividade}\ndtype: int64\n```\n"
        f"{FIM}"
    )


def conferir(texto: str) -> list[str]:
    """Devolve os trechos antigos encontrados (lista vazia = README limpo)."""
    return [p for p in PROIBIDOS if p in texto]


def main() -> int:
    snap_path, readme_path = sys.argv[1:3]
    readme = Path(readme_path)
    t = readme.read_text()
    if not PADRAO.search(t):
        sys.exit("README sem os marcadores DADOS:INICIO/DADOS:FIM: nada foi alterado.")
    novo = PADRAO.sub(lambda _: bloco(medidas(json.loads(Path(snap_path).read_text()))), t)
    achados = conferir(novo)
    if achados:
        sys.exit(f"Conteúdo antigo no README ({', '.join(achados)}): nada foi alterado.")
    readme.write_text(novo)
    print("células In [2] e In [3] atualizadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
