"""
replicacoes.py - N replicas com IC 95% por combinacao tipo x temporada (M2/M5).
Rode:  python main.py replicas [DU|FDS]
"""
import config as cfg
import modelo
from metricas import intervalo_confianca, replicas_necessarias, ROTULOS

def rodar_replicas(dia="DU", temporada="alta", n=None, base=1000):
    n=n or cfg.N_REPLICAS
    res={k:[] for k in ROTULOS}
    for i in range(n):
        r=modelo.simular_dia(dia,temporada,semente=base+i,verbose=False).resumo()
        for k in ROTULOS: res[k].append(r[k])
    return res

def imprimir(dia, temporada, res):
    n=len(next(iter(res.values())))
    print(f"\n=== Replicas: {dia} | {temporada} ({n} dias) ===")
    print(f"{'Metrica':34s} {'Media':>10s} {'IC 95% (+/-)':>14s}")
    print("-"*62)
    for k,rot in ROTULOS.items():
        m,h=intervalo_confianca(res[k])
        print(f"{rot:34s} {m:10.3f} {h:14.3f}")
    n_nec=replicas_necessarias(res["espera_cozinha"],cfg.ERRO_RELATIVO)
    print(f"  M2: replicas p/ erro 5% em espera_cozinha: {n_nec}")

def main():
    for dia in ("DU","FDS"):
        for temp in ("alta","baixa"):
            res=rodar_replicas(dia,temp,cfg.N_REPLICAS)
            imprimir(dia,temp,res)

if __name__=="__main__": main()
