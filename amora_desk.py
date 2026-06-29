"""
amora_desk.py — Modelo DESK da Sorveteria Amora & Mel
Disciplina: Simulação de Sistemas Logísticos — Prof. João Flávio (UFMG)

Implementa o DCA aprovado em 4 cenários de PICO:
  C1: DU  — 1 cozinheiro  (cenário de stress)
  C2: DU  — 2 cozinheiros (configuração atual)
  C3: FDS — 1 cozinheiro  (cenário de stress extremo)
  C4: FDS — 3 cozinheiros (configuração atual FDS)

Referência de pico (taxas reais derivadas de 60.117 transações):
  DU  (14h): PDV = 20,9 cl/h | iFood = 2,0 ped/h
  FDS (15h): PDV = 26,5 cl/h | iFood = 4,5 ped/h

Unidade de tempo: MINUTOS
Distribuições: conforme PASSO 3 (ajuste com teste K-S, Aula 6)
"""
import os
import random
import math
import matplotlib
matplotlib.use("Agg")   # renderiza sem janela (salva em PNG)
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

from desk.core.simulation_model import SimulationModel
from desk.core.entity import EventLogger
from desk.blocks.create_block import CreateBlock
from desk.blocks.process_block import ProcessBlock
from desk.blocks.decide_block import DecideBlock
from desk.blocks.dispose_block import DisposeBlock
from desk.analytics.plotting import SimulationPlotter
from desk.analytics.reporting import SimulationReporter
from desk.config.simulation_config import SimulationConfig
from desk.validation.stability import StabilityAnalyzer

PASTA = os.path.dirname(os.path.abspath(__file__))

# =====================================================================
# CONSTANTES DO MODELO
# =====================================================================
DURACAO = 480      # min — 8 horas de operação em pico
WARMUP  = 30       # min — descarte do transiente (M1)
N_MESAS    = 20
N_CAIXA    = 1
N_SELF     = 4     # capacidade do balcão self-service
N_FREEZER  = 1
PACIENCIA_LOJA  = 25.0   # min — reneging na cozinha
PACIENCIA_IFOOD = 60.0

# Mix de clientes PDV (dados reais D2)
P_SELF = 0.50
P_COZ  = 0.40
P_POTE = 0.10

# Mix de categorias da cozinha (amostras — PASSO 3)
P_SIMPLES   = 0.38
P_MEDIO     = 0.40
P_ELABORADO = 0.22
T_MEDIO_PREPARO = 3.41   # min — média ponderada para estimativa de reneging


# =====================================================================
# DISTRIBUIÇÕES DE TEMPO (PASSO 3 — Aula 6)
# =====================================================================
def t_self_service():
    return random.triangular(0.333, 3.0, 1.5)      # Triangular(20s, 1.5min, 3min)

def t_freezer():
    return random.triangular(0.333, 3.0, 1.5)

def t_caixa_self():
    return max(0.05, random.gauss(0.65, 0.13))     # Normal truncada [n=15, KS p=0.997]

def t_caixa_coz():
    return max(0.05, random.gauss(1.21, 0.15))     # Normal truncada [n=12, KS p=1.000]

def t_caixa_pote():
    return max(0.05, random.gauss(1.61, 0.29))     # Normal truncada [n=3]

def t_preparo():
    cat = random.choices(["simples", "medio", "elaborado"],
                         weights=[P_SIMPLES, P_MEDIO, P_ELABORADO])[0]
    if cat == "simples":
        return max(0.1, random.gauss(1.54, 0.55))  # Normal truncada [n=38, KS p=0.96]
    if cat == "medio":
        return max(0.1, random.gauss(3.56, 0.56))  # Normal truncada [n=40, KS p=0.88]
    return random.gammavariate(65.6, 0.0968)        # Gamma           [n=22, KS p=0.97]

def t_mesa():
    return max(1.0, random.gauss(12.84, 3.76))     # Normal          [n=29, KS p=1.000]


# =====================================================================
# CENÁRIOS DE PICO
# =====================================================================
CENARIOS = {
    "DU_1coz": {
        "label":      "DU — 1 Cozinheiro (stress)",
        "tipo":       "DU",
        "n_coz":      1,
        "taxa_pdv":   20.9,   # cl/h — pico 14h DU alta
        "taxa_ifood": 2.0,
    },
    "DU_2coz": {
        "label":      "DU — 2 Cozinheiros (atual)",
        "tipo":       "DU",
        "n_coz":      2,
        "taxa_pdv":   20.9,
        "taxa_ifood": 2.0,
    },
    "FDS_1coz": {
        "label":      "FDS — 1 Cozinheiro (stress extremo)",
        "tipo":       "FDS",
        "n_coz":      1,
        "taxa_pdv":   26.5,   # cl/h — pico 15h FDS alta
        "taxa_ifood": 4.5,
    },
    "FDS_3coz": {
        "label":      "FDS — 3 Cozinheiros (atual)",
        "tipo":       "FDS",
        "n_coz":      3,
        "taxa_pdv":   26.5,
        "taxa_ifood": 4.5,
    },
}


# =====================================================================
# BUILD MODEL — constrói o DCA completo para um cenário
# =====================================================================
def build_model(n_cozinheiros, taxa_pdv_hora, taxa_ifood_hora,
                final_simulation_time=None, event_logger=None, verbose=True,
                entity_filter=None, resource_filter=None,
                event_type_filter=None, time_range=None):
    """
    Parâmetros:
        n_cozinheiros  : número de cozinheiros no turno (1, 2 ou 3)
        taxa_pdv_hora  : chegadas PDV por hora (ex: 20.9 para DU pico 14h)
        taxa_ifood_hora: pedidos iFood por hora (ex: 2.0 para DU pico)
    """
    model = SimulationModel(
        verbose=verbose,
        entity_filter=entity_filter,
        resource_filter=resource_filter,
        event_type_filter=event_type_filter,
        time_range=time_range
    )

    # Inter-arrival times (min)
    ia_pdv   = 60.0 / taxa_pdv_hora
    ia_ifood = 60.0 / taxa_ifood_hora

    # ------------------------------------------------------------------
    # RECURSOS
    # ------------------------------------------------------------------
    balcao_res  = model.add_resource("balcao_self", N_SELF,         "fifo")
    freezer_res = model.add_resource("freezer",     N_FREEZER,      "fifo")
    caixa_res   = model.add_resource("caixa",       N_CAIXA,        "priority")
    cozinha_res = model.add_resource("cozinha",     n_cozinheiros,  "priority")
    mesas_res   = model.add_resource("mesas",       N_MESAS,        "fifo")

    # ------------------------------------------------------------------
    # CHEGADAS
    # ------------------------------------------------------------------
    chegada_pdv = CreateBlock(
        "Chegada_PDV", model.env,
        inter_arrival_time=lambda: random.expovariate(1.0 / ia_pdv),
        entity_prefix="PDV",
        max_arrivals=None,
        first_creation=0.0,
        event_logger=event_logger
    )

    chegada_ifood = CreateBlock(
        "Chegada_iFood", model.env,
        inter_arrival_time=lambda: random.expovariate(1.0 / ia_ifood),
        entity_prefix="iFood",
        max_arrivals=None,
        first_creation=0.0,
        event_logger=event_logger
    )

    # ------------------------------------------------------------------
    # DECISÃO: tipo de cliente PDV (self 50% | cozinha 40% | pote 10%)
    # ------------------------------------------------------------------
    decide_tipo = DecideBlock(
        "Decide_Tipo", model.env,
        decision_type="condition",
        event_logger=event_logger
    )

    # ------------------------------------------------------------------
    # ATIVIDADES — DCA Fluxo 1: Self-service
    # ------------------------------------------------------------------
    balcao_block = ProcessBlock(
        "Balcao_SelfService", model.env,
        resource=balcao_res,
        delay_time=t_self_service,
        resource_units=1,
        event_logger=event_logger
    )
    balcao_block.set_resource_name("balcao_self")

    caixa_self_block = ProcessBlock(
        "Caixa_Self", model.env,
        resource=caixa_res,
        delay_time=t_caixa_self,
        resource_units=1,
        event_logger=event_logger
    )
    caixa_self_block.set_resource_name("caixa")

    # ------------------------------------------------------------------
    # ATIVIDADES — DCA Fluxo 2: Pote para levar
    # ------------------------------------------------------------------
    freezer_block = ProcessBlock(
        "Freezer", model.env,
        resource=freezer_res,
        delay_time=t_freezer,
        resource_units=1,
        event_logger=event_logger
    )
    freezer_block.set_resource_name("freezer")

    caixa_pote_block = ProcessBlock(
        "Caixa_Pote", model.env,
        resource=caixa_res,
        delay_time=t_caixa_pote,
        resource_units=1,
        event_logger=event_logger
    )
    caixa_pote_block.set_resource_name("caixa")

    # ------------------------------------------------------------------
    # ATIVIDADES — DCA Fluxo 3: Item de cozinha (loja)
    # ------------------------------------------------------------------
    caixa_coz_block = ProcessBlock(
        "Caixa_Cozinha", model.env,
        resource=caixa_res,
        delay_time=t_caixa_coz,
        resource_units=1,
        event_logger=event_logger
    )
    caixa_coz_block.set_resource_name("caixa")

    cozinha_loja_block = ProcessBlock(
        "Cozinha_Loja", model.env,
        resource=cozinha_res,
        delay_time=t_preparo,
        resource_units=1,
        event_logger=event_logger
    )
    cozinha_loja_block.set_resource_name("cozinha")

    # ------------------------------------------------------------------
    # ATIVIDADES — DCA Fluxo 4: iFood (delivery)
    # ------------------------------------------------------------------
    cozinha_ifood_block = ProcessBlock(
        "Cozinha_iFood", model.env,
        resource=cozinha_res,
        delay_time=t_preparo,
        resource_units=1,
        event_logger=event_logger
    )
    cozinha_ifood_block.set_resource_name("cozinha")

    # ------------------------------------------------------------------
    # CONSUMO NA MESA (compartilhado pelos fluxos 1 e 3)
    # ------------------------------------------------------------------
    mesa_block = ProcessBlock(
        "Consumo_Mesa", model.env,
        resource=mesas_res,
        delay_time=t_mesa,
        resource_units=1,
        event_logger=event_logger
    )
    mesa_block.set_resource_name("mesas")

    # ------------------------------------------------------------------
    # DECISÕES de desvio (balking e reneging)
    # ------------------------------------------------------------------
    decide_mesa_self = DecideBlock(
        "Decide_Mesa_Self", model.env,
        decision_type="condition",
        event_logger=event_logger
    )

    decide_reneging = DecideBlock(
        "Decide_Reneging", model.env,
        decision_type="condition",
        event_logger=event_logger
    )

    decide_mesa_coz = DecideBlock(
        "Decide_Mesa_Coz", model.env,
        decision_type="condition",
        event_logger=event_logger
    )

    # ------------------------------------------------------------------
    # SAÍDA
    # ------------------------------------------------------------------
    saida = DisposeBlock("Saida", model.env, event_logger=event_logger)

    # ------------------------------------------------------------------
    # REGISTRO de todos os blocos
    # ------------------------------------------------------------------
    for bloco in [chegada_pdv, chegada_ifood, decide_tipo,
                  balcao_block, caixa_self_block,
                  freezer_block, caixa_pote_block,
                  caixa_coz_block, cozinha_loja_block, cozinha_ifood_block,
                  mesa_block,
                  decide_mesa_self, decide_reneging, decide_mesa_coz,
                  saida]:
        model.add_block(bloco)

    # ==================================================================
    # CONEXÕES (implementam o DCA)
    # ==================================================================

    # --- PDV → decide tipo ---
    chegada_pdv.connect_to(decide_tipo)

    def rota_self(e):
        e.priority = 1; e.tipo_cliente = "self"
        return random.random() < P_SELF

    def rota_coz(e):
        e.priority = 1; e.tipo_cliente = "cozinha"
        return random.random() < (P_COZ / (1 - P_SELF))

    def rota_pote(e):
        e.priority = 1; e.tipo_cliente = "pote"
        return True   # catch-all (10%)

    decide_tipo.add_route("SelfService", balcao_block,    condition=rota_self)
    decide_tipo.add_route("Cozinha",     caixa_coz_block, condition=rota_coz)
    decide_tipo.add_route("Pote",        freezer_block,   condition=rota_pote)

    # --- Fluxo 1: self-service ---
    balcao_block.connect_to(caixa_self_block)
    caixa_self_block.connect_to(decide_mesa_self)

    def tem_mesa_self(e):
        try:
            return len(mesas_res._resource.users) < N_MESAS
        except Exception:
            return True

    def balking_self(e):
        return True   # catch-all: sem mesa → vai embora

    decide_mesa_self.add_route("TemMesa_Self", mesa_block, condition=tem_mesa_self)
    decide_mesa_self.add_route("Balking_Self", saida,      condition=balking_self)

    # --- Fluxo 2: pote para levar ---
    freezer_block.connect_to(caixa_pote_block)
    caixa_pote_block.connect_to(saida)

    # --- Fluxo 3: item de cozinha (loja) ---
    # Pagamento → reneging check → cozinha → busca mesa → consumo
    caixa_coz_block.connect_to(decide_reneging)

    def desiste_cozinha(e):
        """Reneging: cliente desiste se espera estimada > paciência."""
        try:
            n_fila     = len(cozinha_res._resource.queue)
            n_serv     = cozinha_res.capacity
            est_espera = (n_fila / max(1, n_serv)) * T_MEDIO_PREPARO
            return est_espera > PACIENCIA_LOJA
        except Exception:
            return False

    def entra_cozinha(e):
        return True   # catch-all: fica na fila

    decide_reneging.add_route("Reneging",    saida,              condition=desiste_cozinha)
    decide_reneging.add_route("EntraCoz",    cozinha_loja_block, condition=entra_cozinha)

    cozinha_loja_block.connect_to(decide_mesa_coz)

    def tem_mesa_coz(e):
        try:
            return len(mesas_res._resource.users) < N_MESAS
        except Exception:
            return True

    def balking_coz(e):
        return True

    decide_mesa_coz.add_route("TemMesa_Coz", mesa_block, condition=tem_mesa_coz)
    decide_mesa_coz.add_route("Balking_Coz", saida,      condition=balking_coz)

    mesa_block.connect_to(saida)

    # --- Fluxo 4: iFood (delivery) ---
    chegada_ifood.connect_to(cozinha_ifood_block)
    cozinha_ifood_block.connect_to(saida)

    return model


# =====================================================================
# UTILIZAÇÃO REAL (calculada a partir do event log — mesma lógica
# do oficina.py)
# =====================================================================
def calc_utilizacao(df, recurso, duracao_total):
    df_r = df[df["resource"] == recurso].copy()
    starts    = df_r[df_r["lifecycle"] == "start"   ].sort_values("timestamp")["timestamp"].values
    completes = df_r[df_r["lifecycle"] == "complete" ].sort_values("timestamp")["timestamp"].values
    n = min(len(starts), len(completes))
    if n == 0:
        return 0.0
    return (completes[:n] - starts[:n]).sum() / duracao_total


# =====================================================================
# RODA UM CENÁRIO E GERA SEUS GRÁFICOS
# =====================================================================
def rodar_cenario(chave, params, seed=42):
    print(f"\n{'='*60}")
    print(f"  CENÁRIO: {params['label']}")
    print(f"{'='*60}")

    event_logger = EventLogger()

    config = SimulationConfig(
        duration       = DURACAO,
        warm_up_period = WARMUP,
        seed           = seed,
        check_stability=True
    )
    config.validate()

    model = build_model(
        n_cozinheiros   = params["n_coz"],
        taxa_pdv_hora   = params["taxa_pdv"],
        taxa_ifood_hora = params["taxa_ifood"],
        final_simulation_time=config.duration,
        event_logger    = event_logger,
        verbose         = False
    )

    print("  Verificando estabilidade...")
    analyzer = StabilityAnalyzer(model)
    model.stability_result = analyzer.check_system_stability()

    print("  Rodando simulação...")
    model.run_simulation(
        validate_resources=True,
        until=config.duration,
        seed=config.seed,
        warm_up_period=config.warm_up_period
    )

    # Event log
    log_path = os.path.join(PASTA, f"log_{chave}.csv")
    df = event_logger.export_to_csv(log_path)

    periodo = config.duration - WARMUP
    df_arr  = df[(df["activity"] == "Arrival") & (df["timestamp"] >= WARMUP)]
    df_dis  = df[(df["activity"] == "Discharge") & (df["timestamp"] >= WARMUP)].copy()
    st_all  = df_dis["system_time"].dropna()

    n_total    = len(df_arr)
    throughput = n_total / periodo if periodo > 0 else 0
    wip        = throughput * st_all.mean() if len(st_all) > 0 else 0

    util_caixa   = calc_utilizacao(df, "caixa",       config.duration)
    util_cozinha = calc_utilizacao(df, "cozinha",      config.duration)
    util_mesas   = calc_utilizacao(df, "mesas",        config.duration)

    print(f"\n  Throughput        : {throughput:.3f} cl/min")
    print(f"  Tempo no sistema  : {st_all.mean():.2f} min (média)")
    print(f"  WIP (Little)      : {wip:.1f} entidades")
    print(f"  Utilização caixa  : {util_caixa:.1%}")
    print(f"  Utilização cozinha: {util_cozinha:.1%}")
    print(f"  Utilização mesas  : {util_mesas:.1%}")

    # ---- Relatório DESK ----
    reporter = SimulationReporter(model)
    reporter.print_results()

    # ---- Gráficos DESK ----
    plotter = SimulationPlotter(model)

    def salva(nome, fn):
        caminho = os.path.join(PASTA, nome)
        try:
            fn()
            plt.gcf().savefig(caminho, dpi=150, bbox_inches="tight")
            plt.close()
            print(f"  Salvo: {caminho}")
        except Exception as ex:
            plt.close()
            print(f"  [aviso] gráfico {nome}: {ex}")

    salva(f"01_{chave}_cozinha_warmup.png",
          lambda: plotter.plot_resource_use_over_time(
              show_warm_up=True, resource="cozinha", moving_average_window=10))

    salva(f"02_{chave}_caixa_warmup.png",
          lambda: plotter.plot_resource_use_over_time(
              show_warm_up=True, resource="caixa", moving_average_window=10))

    salva(f"03_{chave}_mesas_warmup.png",
          lambda: plotter.plot_resource_use_over_time(
              show_warm_up=True, resource="mesas", moving_average_window=10))

    salva(f"04_{chave}_wip.png",
          lambda: plotter.plot_wip_over_time())

    salva(f"05_{chave}_recursos_resumo.png",
          lambda: plotter.plot_resources_utilization())

    # ---- Histograma do tempo no sistema ----
    if len(st_all) > 0:
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
        fig.suptitle(f"Tempo no Sistema — {params['label']}", fontsize=13)
        axes[0].hist(st_all, bins=30, color="steelblue", edgecolor="white", alpha=0.85)
        axes[0].axvline(st_all.mean(),   color="red",   ls="--",
                        label=f"Média: {st_all.mean():.1f} min")
        axes[0].axvline(st_all.median(), color="green", ls="--",
                        label=f"Mediana: {st_all.median():.1f} min")
        axes[0].set_xlabel("Tempo no sistema (min)")
        axes[0].set_ylabel("Frequência")
        axes[0].set_title("Distribuição")
        axes[0].legend(fontsize=9)
        axes[1].boxplot(st_all)
        axes[1].set_ylabel("Tempo no sistema (min)")
        axes[1].set_title("Box Plot")
        plt.tight_layout()
        caminho_hist = os.path.join(PASTA, f"06_{chave}_system_time.png")
        plt.savefig(caminho_hist, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"  Salvo: {caminho_hist}")

    return {
        "label":        params["label"],
        "n_coz":        params["n_coz"],
        "tipo":         params["tipo"],
        "throughput":   throughput,
        "st_mean":      st_all.mean() if len(st_all) > 0 else 0,
        "util_caixa":   util_caixa,
        "util_cozinha": util_cozinha,
        "util_mesas":   util_mesas,
        "wip":          wip,
    }


# =====================================================================
# GRÁFICO DE COMPARAÇÃO DOS 4 CENÁRIOS (para a apresentação)
# =====================================================================
def grafico_comparacao(resultados):
    chaves = list(resultados.keys())
    labels = [resultados[k]["label"] for k in chaves]
    cores  = ["#e74c3c", "#2ecc71", "#e67e22", "#3498db"]

    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    fig.suptitle("Comparação de Cenários de Pico — Sorveteria Amora & Mel\n"
                 f"Duração: {DURACAO} min | Warm-up: {WARMUP} min | "
                 "Distribuições calibradas (Aula 6)",
                 fontsize=12, fontweight="bold")

    def bar(ax, vals, titulo, ylabel, fmt="{:.0%}", ymax=None):
        bars = ax.bar(range(len(chaves)), vals, color=cores, edgecolor="white",
                      alpha=0.88, width=0.55)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.005,
                    fmt.format(v) if "%" in fmt else f"{v:.1f}",
                    ha="center", va="bottom", fontsize=9, fontweight="bold")
        ax.set_xticks(range(len(chaves)))
        ax.set_xticklabels([l.replace(" (", "\n(") for l in labels], fontsize=8)
        ax.set_title(titulo, fontsize=10, fontweight="bold")
        ax.set_ylabel(ylabel, fontsize=9)
        if ymax: ax.set_ylim(0, ymax)
        ax.yaxis.set_major_formatter(
            plt.FuncFormatter(lambda x, _: fmt.format(x)) if "%" in fmt
            else plt.FuncFormatter(lambda x, _: f"{x:.1f}"))
        ax.grid(axis="y", alpha=0.35, linestyle="--")
        ax.spines[["top", "right"]].set_visible(False)

    bar(axes[0, 0],
        [resultados[k]["util_cozinha"] for k in chaves],
        "Ocupação da Cozinha", "Ocupação (%)", fmt="{:.1%}", ymax=1.1)

    bar(axes[0, 1],
        [resultados[k]["util_caixa"] for k in chaves],
        "Ocupação do Caixa", "Ocupação (%)", fmt="{:.1%}", ymax=0.8)

    bar(axes[1, 0],
        [resultados[k]["st_mean"] for k in chaves],
        "Tempo Médio no Sistema", "Minutos", fmt="{:.1f}")

    bar(axes[1, 1],
        [resultados[k]["throughput"] * 60 for k in chaves],
        "Throughput", "Clientes / hora", fmt="{:.1f}")

    plt.tight_layout()
    caminho = os.path.join(PASTA, "00_COMPARACAO_CENARIOS.png")
    plt.savefig(caminho, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"\n  Comparação salva: {caminho}")


# =====================================================================
# WRAPPER para replicações (estrutura compatível com DESK)
# =====================================================================
def simulation_wrapper_du1(seed=None, until=None, warm_up_period=None):
    p = CENARIOS["DU_1coz"]
    m = build_model(p["n_coz"], p["taxa_pdv"], p["taxa_ifood"],
                    until, EventLogger(), verbose=False)
    m.run_simulation(validate_resources=False, until=until or DURACAO,
                     seed=seed, warm_up_period=warm_up_period or WARMUP)
    return m

def simulation_wrapper_du2(seed=None, until=None, warm_up_period=None):
    p = CENARIOS["DU_2coz"]
    m = build_model(p["n_coz"], p["taxa_pdv"], p["taxa_ifood"],
                    until, EventLogger(), verbose=False)
    m.run_simulation(validate_resources=False, until=until or DURACAO,
                     seed=seed, warm_up_period=warm_up_period or WARMUP)
    return m

def simulation_wrapper_fds1(seed=None, until=None, warm_up_period=None):
    p = CENARIOS["FDS_1coz"]
    m = build_model(p["n_coz"], p["taxa_pdv"], p["taxa_ifood"],
                    until, EventLogger(), verbose=False)
    m.run_simulation(validate_resources=False, until=until or DURACAO,
                     seed=seed, warm_up_period=warm_up_period or WARMUP)
    return m

def simulation_wrapper_fds3(seed=None, until=None, warm_up_period=None):
    p = CENARIOS["FDS_3coz"]
    m = build_model(p["n_coz"], p["taxa_pdv"], p["taxa_ifood"],
                    until, EventLogger(), verbose=False)
    m.run_simulation(validate_resources=False, until=until or DURACAO,
                     seed=seed, warm_up_period=warm_up_period or WARMUP)
    return m


# =====================================================================
# MAIN
# =====================================================================
def main():
    print("=" * 60)
    print("  SORVETERIA AMORA & MEL — ANÁLISE DE CENÁRIOS DE PICO")
    print("  Plataforma DESK — Prof. João Flávio (UFMG)")
    print(f"  Duração: {DURACAO} min | Warm-up: {WARMUP} min")
    print("=" * 60)

    resultados = {}
    for chave, params in CENARIOS.items():
        resultados[chave] = rodar_cenario(chave, params, seed=42)

    # Gráfico de comparação (para a apresentação)
    grafico_comparacao(resultados)

    # Tabela resumo no terminal
    print(f"\n{'='*75}")
    print("  RESUMO FINAL")
    print(f"{'='*75}")
    print(f"  {'Cenário':35s} {'Ocup.Coz':>10s} {'Ocup.Cx':>9s} "
          f"{'ST médio':>10s} {'THP/h':>8s}")
    print("-" * 75)
    for chave, r in resultados.items():
        print(f"  {r['label']:35s} {r['util_cozinha']:>9.1%} {r['util_caixa']:>8.1%} "
              f"{r['st_mean']:>9.1f} min {r['throughput']*60:>6.1f}")
    print("=" * 75)
    print(f"\nTodos os gráficos foram salvos em:\n  {PASTA}")
    print("\nArquivos gerados por cenário:")
    print("  01_<cenario>_cozinha_warmup.png  — Warm-up e ocupação da cozinha (M1)")
    print("  02_<cenario>_caixa_warmup.png    — Warm-up e ocupação do caixa")
    print("  03_<cenario>_mesas_warmup.png    — Warm-up e ocupação das mesas")
    print("  04_<cenario>_wip.png             — WIP ao longo do tempo")
    print("  05_<cenario>_recursos_resumo.png — Resumo de utilização dos recursos")
    print("  06_<cenario>_system_time.png     — Histograma: tempo no sistema")
    print("  00_COMPARACAO_CENARIOS.png       — Comparação dos 4 cenários")


if __name__ == "__main__":
    main()
