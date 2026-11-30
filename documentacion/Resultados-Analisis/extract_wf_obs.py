"""Extrae las observaciones de los agentes de un journal de workflow a un .md legible.

Uso: python -I extract_wf_obs.py <journal.jsonl> <salida.md>
No interpreta el contenido: solo lo vuelca en UTF-8.
"""
import json
import sys


def main() -> int:
    src, out = sys.argv[1], sys.argv[2]
    bloques = []
    with open(src, encoding="utf-8") as fh:
        for line in fh:
            o = json.loads(line)
            if o.get("type") != "result":
                continue
            r = o.get("result") or {}
            bloques.append(
                f"## Agente {o.get('agentId', '?')}\n\n"
                f"**Fuente:** {r.get('source', '(sin fuente)')}\n\n"
                f"**Observaciones:**\n\n{r.get('observations', '(sin observaciones)')}\n\n"
                f"**Entradas:** {len(r.get('entries') or [])}\n"
            )
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n---\n\n".join(bloques))
    print(f"{len(bloques)} agentes -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
