"""
amora_desk_replicas.py — Réplicas estatísticas do modelo DESK
Sorveteria Amora & Mel — Disciplina Simulação de Sistemas Logísticos (UFMG)

POR QUE ESTE ARQUIVO EXISTE, EM VEZ DE EDITAR amora_desk.py:
  amora_desk.py roda CADA cenário 1 única vez (seed=42, sem IC).
  Este arquivo roda CADA cenário N_REPLICACOES vezes (sementes diferentes)
  e calcula média + IC 95% (t de Student) — mesma lógica usada no modelo
  SimPy (replicacoes.py).

COMO FUNCIONA — sem duplicar o DCA:
  Este arquivo IMPORTA a função build_model() diretamente de amora_desk.py.
  Isso garante que está rodando exatamente o mesmo modelo (mesmas
  atividades, recursos, distribuições) — sem risco de os dois arquivos
  divergirem ao longo do tempo se você editar um e esquecer o outro.

amora_desk.py permanece 100% intocado. Para rodar, basta:
  python3 amora_desk_replicas.py

REQUISITO: este arquivo precisa estar na MESMA PASTA que amora_desk.py
(~/Desktop/sls/amora_e_mel_5/), porque ele importa de lá.
"""
import os
import csv
import numpy as np
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from desk.core.entity import EventLogger

from amora_desk import (
    build_model, CENARIOS, DURACAO, WARMUP,
    calc_utilizacao, N_CAIXA, N_MESAS, PASTA,
)

# =====================================================================
# CONFIGURAÇÃO — os únicos números que você provavelmente vai mexer
# =====================================================================
N_REPLICACOES = 80          # ← era 30 (rodado 1x) no amora_desk.py original
CONFIANCA     = 0.95
SEMENTE_BASE  = 42

# WARM-UP: por padrão, mesmo valor de amora_desk.py (30 min).
# Para testar SEM warm-up (sorveteria é sistema terminante — abre vazia
# todo dia, então o "início vazio" pode ser realidade, não viés),
# troque a linha abaixo para: WARM_UP_USADO = 0
WARM_UP_USADO = WARMUP


# =====================================================================
# IC 95% — mesma fórmula usada no modelo SimPy (t de Student)
# =====================================================================
def ic(dados, nivel=CONFIANCA):
    dados = [d for d in dados if d is not None and d == d]
    n = len(dados)
    if n == 0:
        return 0.0, 0.0, 0.0
    media = float(np.mean(dados))
    if n < 2 or float(np.std(dados, ddof=1)) == 0:
        return media, media, media
    lo, hi = stats.t.interval(nivel, df=n - 1, loc=media, scale=stats.sem(dados))
    return media, float(lo), float(hi)


# =====================================================================
# 1 RÉPLICA — roda o modelo e extrai as métricas do event log
# =====================================================================
def rodar_uma_replica(params, seed, tmp_csv):
    event_logger = EventLogger()
    model = build_model(
        n_cozinheiros=params["n_coz"],
        taxa_pdv_hora=params["taxa_pdv"],
        taxa_ifood_hora=params["taxa_ifood"],
        final_simulation_time=DURACAO,
        event_logger=event_logger,
        verbose=False,
    )
    model.run_simulation(
        validate_resources=False,   # evita repetir os mesmos warnings 320x no terminal
        until=DURACAO,
        seed=seed,
        warm_up_period=WARM_UP_USADO,
    )

    df = event_logger.export_to_csv(tmp_csv)

    periodo = DURACAO - WARM_UP_USADO
    df_arr  = df[(df["activity"] == "Arrival")   & (df["timestamp"] >= WARM_UP_USADO)]
    df_dis  = df[(df["activity"] == "Discharge") & (df["timestamp"] >= WARM_UP_USADO)].copy()
    st_all  = df_dis["system_time"].dropna()

    n_total    = len(df_arr)
    throughput = (n_total / periodo) if periodo > 0 else 0.0
    st_mean    = float(st_all.mean()) if len(st_all) > 0 else 0.0

    return {
        "throughput":   throughput,
        "st_mean":      st_mean,
        "wip":          throughput * st_mean,
        # NOTA: igual ao amora_desk.py original, a utilização é calculada
        # sobre a duração TOTAL (DURACAO), não apenas o período pós warm-up.
        "util_caixa":   calc_utilizacao(df, "caixa",   DURACAO, capacidade=N_CAIXA),
        "util_cozinha": calc_utilizacao(df, "cozinha", DURACAO, capacidade=params["n_coz"]),
        "util_mesas":   calc_utilizacao(df, "mesas",   DURACAO, capacidade=N_MESAS),
    }


# =====================================================================
# N RÉPLICAS de um cenário — média + IC 95%
# =====================================================================
def rodar_replicas_cenario(chave, params, n=N_REPLICACOES):
    print(f"\n{'='*62}")
    print(f"  {n} RÉPLICAS — {params['label']}")
    print(f"{'='*62}")

    tmp_csv = os.path.join(PASTA, "_tmp_replica_evento.csv")
    metricas = {"throughput": [], "st_mean": [], "wip": [],
                "util_caixa": [], "util_cozinha": [], "util_mesas": []}

    for i in range(n):
        seed = SEMENTE_BASE + i * 17
        r = rodar_uma_replica(params, seed, tmp_csv)
        for k in metricas:
            metricas[k].append(r[k])
        if (i + 1) % 10 == 0:
            print(f"    {i+1}/{n} réplicas concluídas...")

    if os.path.exists(tmp_csv):
        os.remove(tmp_csv)

    resumo = {"label": params["label"], "n": n}
    for k, vals in metricas.items():
        resumo[k] = ic(vals)

    pct = int(CONFIANCA * 100)
    print(f"\n  Resultado ({n} réplicas, IC {pct}%):")
    print(f"    Throughput        : {resumo['throughput'][0]*60:.2f} cl/h   "
          f"IC: [{resumo['throughput'][1]*60:.2f}, {resumo['throughput'][2]*60:.2f}]")
    print(f"    Tempo no sistema  : {resumo['st_mean'][0]:.2f} min   "
          f"IC: [{resumo['st_mean'][1]:.2f}, {resumo['st_mean'][2]:.2f}]")
    print(f"    Utilização caixa  : {resumo['util_caixa'][0]:.1%}   "
          f"IC: [{resumo['util_caixa'][1]:.1%}, {resumo['util_caixa'][2]:.1%}]")
    print(f"    Utilização cozinha: {resumo['util_cozinha'][0]:.1%}   "
          f"IC: [{resumo['util_cozinha'][1]:.1%}, {resumo['util_cozinha'][2]:.1%}]")
    print(f"    Utilização mesas  : {resumo['util_mesas'][0]:.1%}   "
          f"IC: [{resumo['util_mesas'][1]:.1%}, {resumo['util_mesas'][2]:.1%}]")

    return resumo, metricas


# =====================================================================
# GRÁFICO DE COMPARAÇÃO — agora COM barras de erro (IC 95%)
# =====================================================================
def grafico_comparacao_replicas(resultados):
    chaves = list(resultados.keys())
    labels = [resultados[k]["label"] for k in chaves]
    cores  = ["#e74c3c", "#2ecc71", "#e67e22", "#3498db"]

    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    fig.suptitle(f"Comparação de Cenários — {N_REPLICACOES} réplicas por cenário (IC 95%)\n"
                 f"Sorveteria Amora & Mel — Modelo DESK", fontsize=12, fontweight="bold")

    def bar(ax, vals_ic, titulo, ylabel, pct=False):
        medias = [v[0] for v in vals_ic]
        los    = [max(0, v[0] - v[1]) for v in vals_ic]
        his    = [max(0, v[2] - v[0]) for v in vals_ic]
        bars = ax.bar(range(len(chaves)), medias, color=cores, edgecolor="white",
                       alpha=0.88, width=0.55, yerr=[los, his], capsize=5,
                       error_kw={"linewidth": 1.2})
        for b, v in zip(bars, medias):
            txt = f"{v:.1%}" if pct else f"{v:.1f}"
            ax.text(b.get_x() + b.get_width()/2, b.get_height(), txt,
                     ha="center", va="bottom", fontsize=9, fontweight="bold")
        ax.set_xticks(range(len(chaves)))
        ax.set_xticklabels([l.replace(" (", "\n(") for l in labels], fontsize=8)
        ax.set_title(titulo, fontsize=10, fontweight="bold")
        ax.set_ylabel(ylabel, fontsize=9)
        ax.grid(axis="y", alpha=0.35, linestyle="--")
        ax.spines[["top", "right"]].set_visible(False)

    bar(axes[0, 0], [resultados[k]["util_cozinha"] for k in chaves],
        "Ocupação da Cozinha", "Ocupação", pct=True)
    bar(axes[0, 1], [resultados[k]["util_caixa"] for k in chaves],
        "Ocupação do Caixa", "Ocupação", pct=True)
    bar(axes[1, 0], [resultados[k]["st_mean"] for k in chaves],
        "Tempo Médio no Sistema", "Minutos")

    thp_h = [tuple(v * 60 for v in resultados[k]["throughput"]) for k in chaves]
    bar(axes[1, 1], thp_h, "Throughput", "Clientes / hora")

    plt.tight_layout()
    caminho = os.path.join(PASTA, f"00_COMPARACAO_{N_REPLICACOES}replicas.png")
    plt.savefig(caminho, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"\n  Gráfico de comparação salvo: {caminho}")


# =====================================================================
# CSV com TODAS as réplicas brutas (transparência / apêndice do artigo)
# =====================================================================
def salvar_csv_bruto(todos_dados, caminho):
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cenario", "replica", "throughput_cl_h", "st_mean_min",
                    "wip", "util_caixa", "util_cozinha", "util_mesas"])
        for chave, metricas in todos_dados.items():
            n = len(metricas["throughput"])
            for i in range(n):
                w.writerow([
                    chave, i + 1,
                    round(metricas["throughput"][i] * 60, 4),
                    round(metricas["st_mean"][i], 4),
                    round(metricas["wip"][i], 4),
                    round(metricas["util_caixa"][i], 4),
                    round(metricas["util_cozinha"][i], 4),
                    round(metricas["util_mesas"][i], 4),
                ])
    print(f"  CSV bruto (todas as réplicas) salvo: {caminho}")


# =====================================================================
# MAIN
# =====================================================================
def main():
    print("=" * 62)
    print(f"  SORVETERIA AMORA & MEL — {N_REPLICACOES} RÉPLICAS POR CENÁRIO")
    print(f"  Modelo DESK — Prof. João Flávio (UFMG)")
    print(f"  Duração: {DURACAO} min | Warm-up: {WARM_UP_USADO} min")
    print("=" * 62)

    resultados   = {}
    dados_brutos = {}
    for chave, params in CENARIOS.items():
        resumo, brutos = rodar_replicas_cenario(chave, params, n=N_REPLICACOES)
        resultados[chave]   = resumo
        dados_brutos[chave] = brutos

    grafico_comparacao_replicas(resultados)
    salvar_csv_bruto(dados_brutos, os.path.join(PASTA, f"raw_{N_REPLICACOES}replicas.csv"))

    print(f"\n{'='*92}")
    print(f"  RESUMO FINAL — {N_REPLICACOES} réplicas, IC 95%")
    print(f"{'='*92}")
    print(f"  {'Cenário':35s} {'Ocup.Coz':>20s} {'Ocup.Cx':>20s} "
          f"{'ST médio (min)':>20s}")
    print("-" * 92)
    for chave, r in resultados.items():
        coz = f"{r['util_cozinha'][0]:.1%} [{r['util_cozinha'][1]:.1%},{r['util_cozinha'][2]:.1%}]"
        cx  = f"{r['util_caixa'][0]:.1%} [{r['util_caixa'][1]:.1%},{r['util_caixa'][2]:.1%}]"
        st  = f"{r['st_mean'][0]:.1f} [{r['st_mean'][1]:.1f},{r['st_mean'][2]:.1f}]"
        print(f"  {r['label']:35s} {coz:>20s} {cx:>20s} {st:>20s}")
    print("=" * 92)
    print(f"\nArquivos gerados em: {PASTA}")
    print(f"  00_COMPARACAO_{N_REPLICACOES}replicas.png  — gráfico com IC 95%")
    print(f"  raw_{N_REPLICACOES}replicas.csv            — todas as réplicas, linha a linha")


if __name__ == "__main__":
    main()
