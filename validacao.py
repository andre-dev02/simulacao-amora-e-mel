"""
validacao.py - Validacao do modelo (M3).

Compara o throughput simulado (clientes/hora) com os dados reais por faixa
horaria (D1). Roda N replicas, tira a media de chegadas por hora e compara
com a demanda real esperada (PDV + iFood) via teste qui-quadrado.

Rode:  python validacao.py
"""
import config as cfg
import modelo
from statistics import mean


# valor critico qui-quadrado (alpha=0.05) por graus de liberdade
_QUI2_05 = {6: 12.592, 7: 14.067, 8: 15.507, 9: 16.919, 10: 18.307,
            11: 19.675, 12: 21.026, 13: 22.362}


def coletar_chegadas(dia="DU", n=30, semente_base=4000):
    horas = list(range(10, 22))
    acum = {h: [] for h in horas}
    for i in range(n):
        met = modelo.simular_dia(dia, semente=semente_base + i, verbose=False)
        for h in horas:
            acum[h].append(met.chegadas_hora[h])
    return {h: mean(acum[h]) for h in horas}


def demanda_real(dia="DU"):
    horas = list(range(10, 22))
    return {h: cfg.taxa_pdv(h) + cfg.taxa_ifood(h) for h in horas}
    # taxa em clientes/hora = nº esperado de chegadas naquela hora


def main(n=30):
    for dia in ("DU", "FDS"):
        cfg.DIA = dia
        sim = coletar_chegadas(dia, n)
        real = demanda_real(dia)
        horas = list(range(10, 22))

        print(f"\n=== Validacao (M3) - dia {dia} | media de {n} replicas ===")
        print(f"{'Hora':>5s} {'Real (esp.)':>12s} {'Simulado':>10s} {'(O-E)^2/E':>12s}")
        print("-" * 42)
        qui2 = 0.0
        for h in horas:
            esperado = real[h]
            observado = sim[h]
            termo = (observado - esperado) ** 2 / esperado if esperado > 0 else 0.0
            qui2 += termo
            print(f"{h:4d}h {esperado:12.1f} {observado:10.1f} {termo:12.3f}")

        df = len(horas) - 1
        critico = _QUI2_05.get(df, 19.675)
        veredito = "ADERENTE (nao rejeita H0)" if qui2 < critico else "NAO aderente"
        print("-" * 42)
        print(f"  Qui-quadrado = {qui2:.2f}  |  critico(df={df}, 5%) = {critico:.2f}")
        print(f"  Resultado: {veredito}")
        print("  H0: o throughput simulado reproduz a demanda real por hora.")


if __name__ == "__main__":
    main()
