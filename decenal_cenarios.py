"""
decenal_cenarios.py - Comparacao decenal: Atual vs Reduzido (M4 decenal).

Cenario ATUAL    : DU 1-2 cozinheiros / FDS 1-3 cozinheiros (escala real)
Cenario REDUZIDO : DU sempre 1        / FDS maximo 2  (COZ_EXTRA = -1)

Rode:  python main.py decenal_cenarios
"""
from datetime import date, timedelta
import config as cfg
import modelo
from metricas import intervalo_confianca

CENARIOS = {
    "Atual    (DU:1-2 / FDS:1-3)": {"COZ_EXTRA":  0},
    "Reduzido (DU:1   / FDS:1-2)": {"COZ_EXTRA": -1},
}

METRICAS = {
    "espera_caixa":   "Espera caixa (min)",
    "espera_cozinha": "Espera cozinha (min)",
    "ocup_caixa":     "Ocup. caixa",
    "ocup_cozinha":   "Ocup. cozinha",
    "ocup_mesas":     "Ocup. mesas",
    "taxa_balking":   "Desistencia s/ mesa",
    "taxa_reneging":  "Desistencia cozinha",
    "atendidos":      "Atendidos/dia",
}


def gerar_calendario(anos, inicio_str):
    inicio = date.fromisoformat(inicio_str)
    fim = date(inicio.year + anos, inicio.month, inicio.day)
    cal, d = [], inicio
    while d < fim:
        tipo = "FDS" if d.weekday() >= 5 else "DU"
        temp = cfg.mes_para_temporada(d.month)
        cal.append({"data": d, "tipo": tipo, "temporada": temp,
                    "ano": d.year - inicio.year + 1})
        d += timedelta(days=1)
    return cal


def rodar(nome_cenario, overrides, cal, base):
    salvo = {k: getattr(cfg, k) for k in overrides}
    for k, v in overrides.items(): setattr(cfg, k, v)

    resultados = []
    for i, info in enumerate(cal):
        met = modelo.simular_dia(
            info["tipo"], info["temporada"],
            semente=base + i, verbose=False
        )
        r = met.resumo(); r.update(info)
        resultados.append(r)

    for k, v in salvo.items(): setattr(cfg, k, v)
    return resultados


def agrupar(resultados):
    """Retorna {(tipo,temp): {metrica: [valores]}}"""
    grupos = {}
    combos = [("DU","alta"),("DU","baixa"),("FDS","alta"),("FDS","baixa")]
    for c in combos:
        sub = [r for r in resultados if r["tipo"]==c[0] and r["temporada"]==c[1]]
        grupos[c] = {k: [r[k] for r in sub] for k in METRICAS}
    return grupos


def imprimir(cal, res_todos):
    anos = cfg.ANOS
    print(f"\n{'='*80}")
    print(f"COMPARACAO DECENAL DE CENARIOS — {anos} anos | {len(cal)} dias")
    print(f"Warm-up: {cfg.WARMUP} min por dia | Sazonalidade empirica real")
    print(f"{'='*80}")

    combos = [("DU","alta"),("DU","baixa"),("FDS","alta"),("FDS","baixa")]
    nomes  = list(CENARIOS.keys())

    for combo in combos:
        tipo, temp = combo
        print(f"\n{'─'*80}")
        print(f"  {tipo} | {temp.upper()} "
              f"(n={len([r for r in res_todos[nomes[0]] if r['tipo']==tipo and r['temporada']==temp])} dias)")
        print(f"{'─'*80}")
        print(f"{'Metrica':25s}", end="")
        for nome in nomes:
            print(f"  {nome}", end="")
        print()
        print("-"*80)

        grps = {n: agrupar(res_todos[n])[combo] for n in nomes}
        for k, rot in METRICAS.items():
            print(f"  {rot:23s}", end="")
            for nome in nomes:
                m, h = intervalo_confianca(grps[nome][k])
                if k.startswith("ocup") or k.startswith("taxa"):
                    print(f"  {m*100:6.2f}% ± {h*100:.2f}%", end="")
                else:
                    print(f"  {m:7.3f} ± {h:.3f} ", end="")
            print()

    # Resumo de saturacao
    print(f"\n{'─'*80}")
    print("  SATURACAO (dias com desistencias > 0)")
    print(f"{'─'*80}")
    for nome in nomes:
        res = res_todos[nome]
        d_r = sum(1 for r in res if r["taxa_reneging"] > 0)
        d_b = sum(1 for r in res if r["taxa_balking"]  > 0)
        at  = sum(r["atendidos"] for r in res)
        print(f"  {nome}")
        print(f"    Total atendidos 10 anos : {at:,.0f}")
        print(f"    Dias com reneging       : {d_r}")
        print(f"    Dias com balking        : {d_b}")

    # Pico do cenario reduzido
    nome_red = nomes[1]
    print(f"\n{'─'*80}")
    print(f"  PICO DO CENARIO REDUZIDO — 10 piores dias (espera cozinha)")
    print(f"{'─'*80}")
    print(f"  {'Data':>12} {'Tipo':>5} {'Temp':>6} "
          f"{'Esp.Coz(min)':>13} {'Ocup.Coz':>10} {'Reneging':>10}")
    top = sorted(res_todos[nome_red], key=lambda r: r["espera_cozinha"], reverse=True)[:10]
    for r in top:
        print(f"  {str(r['data']):>12} {r['tipo']:>5} {r['temporada']:>6} "
              f"{r['espera_cozinha']:>13.3f} {r['ocup_cozinha']:>9.1%} "
              f"{r['taxa_reneging']:>9.1%}")


def main():
    anos = cfg.ANOS
    cal  = gerar_calendario(anos, cfg.DATA_INICIO)
    print(f"Rodando {len(CENARIOS)} cenarios x {len(cal)} dias cada...")
    res_todos = {}
    for i, (nome, ov) in enumerate(CENARIOS.items()):
        print(f"  [{i+1}/{len(CENARIOS)}] {nome}...")
        res_todos[nome] = rodar(nome, ov, cal, base=7000)
    imprimir(cal, res_todos)


if __name__ == "__main__":
    main()
