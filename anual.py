"""
anual.py - Simulacao de um ANO (365 dias) da Sorveteria Amora & Mel.

Cada dia e uma simulacao independente de 720 min (10h-22h), comecando vazia,
com o tipo do dia (util/fim de semana) dado pelo calendario. As metricas sao
agregadas SEPARADAMENTE por tipo de dia e reportadas com media +- IC 95%.

Rode:  python anual.py
"""
import config as cfg
import modelo
from metricas import intervalo_confianca, ROTULOS


def simular_ano(dias=None, semente_base=2000, mostrar_progresso=True):
    dias = dias or cfg.DIAS_ANO
    res = {"DU": {k: [] for k in ROTULOS}, "FDS": {k: [] for k in ROTULOS}}
    contagem = {"DU": 0, "FDS": 0}
    for i in range(dias):
        tipo = cfg.tipo_do_dia(i)
        met = modelo.simular_dia(tipo, semente=semente_base + i, verbose=False)
        r = met.resumo()
        for k in ROTULOS:
            res[tipo][k].append(r[k])
        contagem[tipo] += 1
        if mostrar_progresso and (i + 1) % 50 == 0:
            print(f"  ... {i + 1}/{dias} dias simulados")
    return res, contagem


def imprimir(res, contagem):
    total = sum(contagem.values())
    print(f"\n=== Simulacao anual: {total} dias "
          f"({contagem['DU']} uteis + {contagem['FDS']} fins de semana) ===")
    for tipo in ("DU", "FDS"):
        print(f"\n--- {tipo} ({contagem[tipo]} dias) ---")
        print(f"{'Metrica':34s} {'Media':>10s} {'IC 95% (+/-)':>14s}")
        print("-" * 62)
        for k, rot in ROTULOS.items():
            m, h = intervalo_confianca(res[tipo][k])
            print(f"{rot:34s} {m:10.3f} {h:14.3f}")
    # leitura anual de desistencias (clientes perdidos no ano)
    print("\n--- Leitura anual ---")
    for tipo in ("DU", "FDS"):
        atend = sum(res[tipo]["atendidos"])
        print(f"  {tipo}: {atend:,.0f} clientes atendidos no ano "
              f"(media {atend / max(1, contagem[tipo]):.0f}/dia)")


def main():
    print(f"Simulando {cfg.DIAS_ANO} dias (pode levar alguns segundos)...")
    res, cont = simular_ano()
    imprimir(res, cont)


if __name__ == "__main__":
    main()
