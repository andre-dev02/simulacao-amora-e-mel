"""
warmup.py - Determinacao grafica do warm-up (M1).

Roda varias replicas gravando a serie temporal do numero de clientes no
sistema, faz a media entre replicas em cada instante (metodo de Welch) e
plota a media acumulada ao longo do tempo. O warm-up e o ponto a partir do
qual a curva estabiliza. Gera o arquivo  warmup_<dia>.png  (se tiver matplotlib).

Rode:  python warmup.py          (dia util, padrao)
       python warmup.py FDS      (fim de semana)
"""
import sys
import statistics
import config as cfg
import modelo


def coletar_series(dia="DU", n=20, semente_base=3000):
    cfg.GRAVAR_SERIE = True
    series = []
    for i in range(n):
        met = modelo.simular_dia(dia, semente=semente_base + i, verbose=False)
        series.append(met.serie_tempo)
    cfg.GRAVAR_SERIE = False
    L = min(len(s) for s in series)
    media = [statistics.mean(s[t] for s in series) for t in range(L)]
    return media


def media_acumulada(serie):
    acum, soma = [], 0.0
    for i, v in enumerate(serie):
        soma += v
        acum.append(soma / (i + 1))
    return acum


def main(dia="DU", n=20):
    dt = cfg.DT_AMOSTRAGEM
    media = coletar_series(dia, n)
    acum = media_acumulada(media)
    tempos = [(i + 1) * dt for i in range(len(media))]

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(9, 4.5))
        ax.plot(tempos, media, lw=0.8, alpha=0.45, label="media entre replicas")
        ax.plot(tempos, acum, lw=2.2, color="C3", label="media acumulada")
        ax.axvline(cfg.WARMUP, color="gray", ls="--",
                   label=f"warm-up sugerido = {cfg.WARMUP} min")
        ax.set_xlabel("tempo de simulacao (min)")
        ax.set_ylabel("n. de clientes no sistema")
        ax.set_title(f"Determinacao do warm-up (M1) - {dia}, {n} replicas")
        ax.legend()
        fig.tight_layout()
        nome = f"warmup_{dia}.png"
        fig.savefig(nome, dpi=120)
        print(f"Grafico salvo: {nome}")
    except ImportError:
        print("matplotlib nao instalado - mostrando a media acumulada em texto:")
        passo = max(1, len(acum) // 24)
        for i in range(0, len(acum), passo):
            print(f"  t={tempos[i]:6.1f} min   media_acum={acum[i]:.2f}")
        print("\n(Instale matplotlib para o grafico:  pip install matplotlib)")


if __name__ == "__main__":
    dia = sys.argv[1] if len(sys.argv) > 1 else "DU"
    main(dia)
