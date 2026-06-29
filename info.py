"""
info.py - Parametros e distribuicoes usados no modelo.
Rode:  python main.py info
"""
import config as cfg

def main():
    print("""
╔══════════════════════════════════════════════════════════════════╗
║         PARAMETROS DO MODELO — Sorveteria Amora & Mel           ║
╚══════════════════════════════════════════════════════════════════╝

── CONTROLE DA SIMULACAO ─────────────────────────────────────────""")
    print(f"  Duracao do dia          : {cfg.DURACAO} min (10h–22h)")
    print(f"  Warm-up descartado (M1) : {cfg.WARMUP} min")
    print(f"  Replicas por cenario    : {cfg.N_REPLICAS}")
    print(f"  Erro relativo alvo (M2) : {cfg.ERRO_RELATIVO:.0%}")
    print(f"  Anos (decenal)          : {cfg.ANOS}")
    print(f"  Data de inicio          : {cfg.DATA_INICIO}")

    print("""
── RECURSOS ──────────────────────────────────────────────────────""")
    print(f"  Caixas (Cenario A)      : {cfg.N_CAIXA}")
    print(f"  Mesas                   : {cfg.N_MESAS}")
    print(f"  Balcao self-service     : {cfg.N_SELF} lugares")
    print(f"  Freezer (potes)         : {cfg.N_FREEZER} lugar")
    print(f"  COZ_EXTRA (cenario)     : {cfg.COZ_EXTRA:+d}")

    print("""
── ESCALA DE COZINHEIROS POR HORA ────────────────────────────────""")
    print(f"  {'Hora':>5s}", end="")
    for h in range(10, 22): print(f"  {h}h", end="")
    print()
    print(f"  {'DU':>5s}", end="")
    for h in range(10, 22): print(f"  {cfg.COZ_DU.get(h,1):2d}", end="")
    print()
    print(f"  {'FDS':>5s}", end="")
    for h in range(10, 22): print(f"  {cfg.COZ_FDS.get(h,1):2d}", end="")
    print()

    print("""
── MIX DE CLIENTES (fonte: dados reais) ──────────────────────────""")
    print(f"  Self-service            : {cfg.P_SELF:.0%}")
    print(f"  Item de cozinha         : {cfg.P_COZINHA:.0%}")
    print(f"  Pote para levar         : {cfg.P_POTE:.0%}")
    print(f"  Mix cozinha: simples={cfg.P_SIMPLES:.0%}  medio={cfg.P_MEDIO:.0%}  elaborado={cfg.P_ELABORADO:.0%}")

    print("""
── DISTRIBUICOES DE TEMPO (PASSO 3 — Aula 6) ─────────────────────""")
    print("  Caixa – self-service    : Normal truncada N(0.65, 0.13) min  [n=15, KS p=0.997]")
    print("  Caixa – item cozinha    : Normal truncada N(1.21, 0.15) min  [n=12, KS p=1.000]")
    print("  Caixa – pote para levar : Normal truncada N(1.61, 0.29) min  [n=3, mantido]")
    print("  Self-service (balcao)   : Triangular(min=0.33, moda=1.5, max=3.0) min")
    print("  Freezer (potes)         : Triangular(min=0.33, moda=1.5, max=3.0) min")
    print("  Cozinha – simples       : Normal truncada N(1.54, 0.55) min  [n=38, KS p=0.96]")
    print("  Cozinha – medio         : Normal truncada N(3.56, 0.56) min  [n=40, KS p=0.88]")
    print("  Cozinha – elaborado     : Gamma(k=65.6, theta=0.097) min     [n=22, KS p=0.97]")
    print("  Tempo de mesa (consumo) : Normal N(12.84, 3.76) min          [n=29, KS p=1.000]")
    print("  Parada – Limpeza        : Lognormal(mu=1.115, sigma=0.494)   [n=25, KS p=0.087]")
    print("  Parada – Reposicao      : Gamma(k=7.69, theta=0.505)         [n=17, KS p=0.228]")
    print("  Parada – Organizacao    : Triangular(8, 9.5, 20) min         [n=6, mantido]")
    print(f"  Intervalo entre paradas : Exponencial(media={cfg.MEDIA_ENTRE_PARADAS} min)")

    print("""
── POLITICAS DE ATENDIMENTO ──────────────────────────────────────""")
    print(f"  Despacho cozinha        : {cfg.RAZAO_LOJA} loja : {cfg.RAZAO_DELIVERY} delivery (FIFO se fila vazia)")
    print(f"  Reneging – loja         : {cfg.PACIENCIA_LOJA} min de espera na cozinha")
    print(f"  Reneging – iFood        : {cfg.PACIENCIA_IFOOD} min")
    print(f"  Balking                 : imediato se 0 mesas livres")

    print("""
── SAZONALIDADE (fonte: 60.117 transacoes jul/2025–mai/2026) ─────""")
    print("  Alta temporada          : setembro a marco  (meses 9-12 e 1-3)")
    print("  Baixa temporada         : abril a agosto    (meses 4-8)")
    print("  Fator PDV DU            : alta = +21% vs baixa")
    print("  Fator PDV FDS           : alta = +14% vs baixa")
    print("  Fator iFood DU          : alta = +44% vs baixa")
    print("  Fator iFood FDS         : alta = +32% vs baixa")
    print()

if __name__ == "__main__":
    main()
