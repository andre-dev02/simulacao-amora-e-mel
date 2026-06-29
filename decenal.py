"""
decenal.py - Simulacao de 10 anos da Sorveteria Amora & Mel.

Cada dia e uma simulacao independente (terminante) de 720 min.
O calendario usa datas reais a partir de DATA_INICIO, com sazonalidade
empirica (alta=set-mar, baixa=abr-ago) derivada de 60.117 transacoes.

Metricas reportadas:
  - Por ano (10 linhas): media dos dias daquele ano
  - Por combinacao (4 linhas): DU/FDS x alta/baixa com IC 95%
  - Pico decenal: os 10 dias com maior espera na cozinha
  - Resumo de abandono anual (balking + reneging acumulados)

Rode:  python main.py decenal
"""
from datetime import date, timedelta
import config as cfg
import modelo
from metricas import intervalo_confianca, ROTULOS


# ----------------------------------------------------------------
def gerar_calendario(anos=None, inicio_str=None):
    anos = anos or cfg.ANOS
    inicio_str = inicio_str or cfg.DATA_INICIO
    inicio = date.fromisoformat(inicio_str)
    fim    = date(inicio.year + anos, inicio.month, inicio.day)
    cal = []
    d = inicio
    while d < fim:
        tipo = "FDS" if d.weekday() >= 5 else "DU"
        temp = cfg.mes_para_temporada(d.month)
        cal.append({"data": d, "tipo": tipo, "temporada": temp,
                    "ano": d.year - inicio.year + 1,
                    "mes": d.month})
        d += timedelta(days=1)
    return cal


def simular_ano(anos=None, semente_base=7000, mostrar_progresso=True):
    cal = gerar_calendario(anos)
    total = len(cal)
    resultados = []   # lista de dicts: {data, tipo, temporada, ano, mes, **metricas}

    for i, info in enumerate(cal):
        met = modelo.simular_dia(
            dia=info["tipo"],
            temporada=info["temporada"],
            semente=semente_base + i,
            verbose=False
        )
        r = met.resumo()
        r.update(info)
        resultados.append(r)

        if mostrar_progresso and (i+1) % 365 == 0:
            ano_n = (i+1) // 365
            print(f"  Ano {ano_n}/{anos} concluido ({i+1}/{total} dias)")

    return resultados


# ----------------------------------------------------------------
def _ci(lst):
    if not lst: return (0.0, 0.0)
    return intervalo_confianca(lst)


def imprimir_relatorio(resultados, anos=None):
    anos = anos or cfg.ANOS
    print(f"\n{'='*72}")
    print(f"SIMULACAO DECENAL — {anos} ANOS | {len(resultados)} dias")
    print(f"{'='*72}")

    # --- 1. Por ano ---
    print(f"\n{'─'*72}")
    print("1. RESUMO ANUAL")
    print(f"{'─'*72}")
    print(f"{'Ano':>5} {'Dias':>5} {'Atend/dia':>10} "
          f"{'Esp.Cx(min)':>12} {'Esp.Coz(min)':>13} "
          f"{'Ocup.Cx':>9} {'Balking':>8} {'Reneging':>9}")
    print("-"*72)
    for ano in range(1, anos+1):
        sub = [r for r in resultados if r["ano"]==ano]
        at  = [r["atendidos"]      for r in sub]
        ec  = [r["espera_caixa"]   for r in sub]
        ecz = [r["espera_cozinha"] for r in sub]
        oc  = [r["ocup_caixa"]     for r in sub]
        bl  = [r["taxa_balking"]   for r in sub]
        rn  = [r["taxa_reneging"]  for r in sub]
        m_at,_  = _ci(at);  m_ec,_  = _ci(ec)
        m_ecz,_ = _ci(ecz); m_oc,_ = _ci(oc)
        m_bl,_  = _ci(bl);  m_rn,_ = _ci(rn)
        print(f"{ano:>5} {len(sub):>5} {m_at:>10.1f} "
              f"{m_ec:>12.3f} {m_ecz:>13.3f} "
              f"{m_oc:>8.1%} {m_bl:>7.1%} {m_rn:>8.1%}")

    # --- 2. Por combinacao tipo x temporada (IC 95%) ---
    print(f"\n{'─'*72}")
    print("2. POR COMBINACAO (media ± IC 95%)")
    print(f"{'─'*72}")
    combos = [("DU","alta"),("DU","baixa"),("FDS","alta"),("FDS","baixa")]
    metricas_sel = ["espera_caixa","espera_cozinha","ocup_caixa",
                    "ocup_cozinha","ocup_mesas","taxa_balking",
                    "taxa_reneging","atendidos"]
    for met_k in metricas_sel:
        rot = ROTULOS[met_k]
        print(f"\n  {rot}")
        for (tipo, temp) in combos:
            sub = [r[met_k] for r in resultados
                   if r["tipo"]==tipo and r["temporada"]==temp]
            m, h = _ci(sub)
            pct = "%" if met_k.startswith("ocup") or met_k.startswith("taxa") else ""
            if pct:
                print(f"    {tipo} {temp:5s}: {m*100:6.2f}% ± {h*100:.2f}%  (n={len(sub)})")
            else:
                print(f"    {tipo} {temp:5s}: {m:7.3f} ± {h:.3f}  (n={len(sub)})")

    # --- 3. Pico decenal: 10 dias com maior espera na cozinha ---
    print(f"\n{'─'*72}")
    print("3. PICO DECENAL — 10 dias com maior espera na cozinha")
    print(f"{'─'*72}")
    print(f"{'Data':>12} {'Tipo':>5} {'Temp':>6} "
          f"{'Esp.Coz(min)':>13} {'Atend':>7} {'Balking':>8} {'Reneging':>9}")
    top10 = sorted(resultados, key=lambda r: r["espera_cozinha"], reverse=True)[:10]
    for r in top10:
        print(f"  {str(r['data']):>10} {r['tipo']:>5} {r['temporada']:>6} "
              f"{r['espera_cozinha']:>13.3f} {int(r['atendidos']):>7} "
              f"{r['taxa_balking']:>7.1%} {r['taxa_reneging']:>8.1%}")

    # --- 4. Abandono acumulado ---
    print(f"\n{'─'*72}")
    print("4. ABANDONO ACUMULADO (clientes perdidos no decenio)")
    print(f"{'─'*72}")
    total_at = sum(r["atendidos"] for r in resultados)
    # estima abandonos pelo total de clientes e taxas
    # taxa_balking e taxa_reneging ja sao fracoes do total
    dias_total = len(resultados)
    print(f"  Total de dias simulados   : {dias_total:,}")
    print(f"  Total clientes atendidos  : {total_at:,.0f}")
    dias_com_reneging = sum(1 for r in resultados if r["taxa_reneging"]>0)
    dias_com_balking  = sum(1 for r in resultados if r["taxa_balking"]>0)
    print(f"  Dias com reneging > 0     : {dias_com_reneging}")
    print(f"  Dias com balking > 0      : {dias_com_balking}")
    if dias_com_reneging==0 and dias_com_balking==0:
        print("  => Sistema NUNCA saturou em 10 anos com a configuracao atual.")
    else:
        print("  => Ha dias com saturacao — verificar cenarios de reforco.")


# ----------------------------------------------------------------
def main(anos=None, mostrar_progresso=True):
    anos = anos or cfg.ANOS
    print(f"Iniciando simulacao decenal: {anos} anos...")
    print(f"  Sazonalidade: alta=set-mar (+21% DU / +14% FDS PDV) | baixa=abr-ago")
    print(f"  Configuracao: {cfg.N_CAIXA} caixa(s), escala horaria de cozinheiros")
    res = simular_ano(anos=anos, mostrar_progresso=mostrar_progresso)
    imprimir_relatorio(res, anos)
    return res


if __name__ == "__main__":
    main()
