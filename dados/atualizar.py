"""Atualiza as estatísticas diárias em um comentário do README do perfil.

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

INICIO = "<!-- DADOS:INICIO"
FIM = "DADOS:FIM -->"
PADRAO = re.compile(r"<!-- DADOS:INICIO.*?DADOS:FIM[^>]*-->", re.S)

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
    """Mantém o histórico sem recriar as células visíveis 2 e 3."""
    linguas = ", ".join(f"{nome} {n}" for nome, n in m["linguas"].most_common())
    return (
        f"{INICIO}\n"
        f"Linguagens por repositório público · {linguas}\n"
        f"Contribuições no histórico {m['total']} · Semanas seguidas {m['seq']} · "
        f"Dias ativos em 12 meses {m['ativos_ano']}\n"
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
    print("estatísticas do perfil atualizadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
