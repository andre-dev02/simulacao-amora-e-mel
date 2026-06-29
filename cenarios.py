"""
cenarios.py - Comparacao de cenarios com sazonalidade (M4).

Cada cenario roda N replicas por combinacao (tipo_dia x temporada).
Rode:  python main.py cenarios [DU|FDS|ambos]
"""
import config as cfg
import modelo
from metricas import intervalo_confianca

METRICAS = {
    "espera_caixa":   "Espera caixa (min)",
    "espera_cozinha": "Espera cozinha (min)",
    "ocup_caixa":     "Ocup. caixa",
    "ocup_cozinha":   "Ocup. cozinha",
    "taxa_balking":   "Desist. s/ mesa",
    "taxa_reneging":  "Desist. cozinha",
    "atendidos":      "Atendidos/dia",
}
CENARIOS = {
    "Atual":          {"N_CAIXA":1,"COZ_EXTRA": 0},
    "-1 cozinheiro":  {"N_CAIXA":1,"COZ_EXTRA":-1},
    "+1 cozinheiro":  {"N_CAIXA":1,"COZ_EXTRA": 1},
    "2 caixas":       {"N_CAIXA":2,"COZ_EXTRA": 0},
    "2cx -1coz":      {"N_CAIXA":2,"COZ_EXTRA":-1},
}

def _aplica(ov):
    s={k:getattr(cfg,k) for k in ov}; [setattr(cfg,k,v) for k,v in ov.items()]; return s
def _restaura(s): [setattr(cfg,k,v) for k,v in s.items()]

def rodar(dia, temporada, ov, n, base=5000):
    s=_aplica(ov)
    vals={k:[] for k in METRICAS}
    for i in range(n):
        r=modelo.simular_dia(dia,temporada,semente=base+i,verbose=False).resumo()
        for k in METRICAS: vals[k].append(r[k])
    _restaura(s)
    return {k:intervalo_confianca(vals[k]) for k in METRICAS}

def main(n=None, alvo="ambos"):
    n=n or cfg.N_REPLICAS
    combos={"DU":[("DU","alta"),("DU","baixa")],
            "FDS":[("FDS","alta"),("FDS","baixa")],
            "AMBOS":[("DU","alta"),("DU","baixa"),("FDS","alta"),("FDS","baixa")]}
    pares=combos.get(alvo.upper(), combos["AMBOS"])
    W=18
    for (tipo,temp) in pares:
        print(f"\n{'='*(22+W*len(CENARIOS))}")
        print(f"CENARIOS | {tipo} | {temp.upper()} | {n} replicas | media ± IC95%")
        print(f"{'='*(22+W*len(CENARIOS))}")
        print(f"{'Metrica':22s}"+"".join(f"{k:>{W}s}" for k in CENARIOS))
        print("-"*(22+W*len(CENARIOS)))
        res={nome:rodar(tipo,temp,ov,n) for nome,ov in CENARIOS.items()}
        for k,rot in METRICAS.items():
            linha=f"{rot:22s}"
            for nome in CENARIOS:
                m,h=res[nome][k]
                if k.startswith("ocup") or k.startswith("taxa"):
                    linha+=f"{f'{m*100:.1f}±{h*100:.1f}%':>{W}s}"
                else:
                    linha+=f"{f'{m:.2f}±{h:.2f}':>{W}s}"
            print(linha)
        tem_sat=any(res[n]["taxa_reneging"][0]>0 or res[n]["taxa_balking"][0]>0 for n in res)
        print(f"\n  {'ATENCAO: saturacao detectada' if tem_sat else 'Nenhuma desistencia nesta combinacao.'}")

if __name__=="__main__":
    main()
