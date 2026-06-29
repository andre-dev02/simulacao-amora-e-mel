"""
config.py - Parametros do modelo Sorveteria Amora & Mel.

Arquivo de referencia para ajustes. Tempos em MINUTOS.
Taxas de chegada derivadas de 60.117 transacoes reais (jul/2025-mai/2026).
Sazonalidade empirica: alta = set-mar | baixa = abr-ago
"""
import random

# ===== Execucao =====
DIA       = "DU"     # "DU" ou "FDS" — definido por simular_dia()
TEMPORADA = "alta"   # "alta" ou "baixa" — definido por simular_dia()
DURACAO   = 720      # minutos (10h-22h)
SEED      = 1
VERBOSE   = False

# ===== Analise estatistica =====
WARMUP        = 30    # min de transiente descartados (M1)
N_REPLICAS    = 80    # replicas para IC 
ERRO_RELATIVO = 0.05  # erro relativo alvo (M2)
DT_AMOSTRAGEM = 0.5   # intervalo de amostragem de ocupacao (min)
GRAVAR_SERIE  = False # liga a serie temporal para analise de warm-up

# ===== Simulacao decenal =====
ANOS        = 10
DATA_INICIO = "2026-01-01"  # segunda-feira

# ===== Mix de clientes =====
P_SELF, P_COZINHA, P_POTE       = 0.50, 0.40, 0.10
P_SIMPLES, P_MEDIO, P_ELABORADO = 0.38, 0.40, 0.22

# ===== Recursos =====
N_CAIXA   = 1
N_MESAS   = 20
N_SELF    = 4
N_FREEZER = 1
COZ_EXTRA = 0   # ajuste de cenario: +1/-1 cozinheiros sobre a escala base

# ===== Escala de cozinheiros por hora =====
COZ_DU  = {10:1,11:1,12:2,13:2,14:2,15:2,16:2,17:2,18:2,19:2,20:1,21:1}
COZ_FDS = {10:1,11:1,12:2,13:3,14:3,15:3,16:3,17:3,18:2,19:2,20:1,21:1}

def cozinheiros_na_hora(h):
    t = COZ_DU if DIA == "DU" else COZ_FDS
    return max(1, t.get(h, 1) + COZ_EXTRA)

# ===== Taxas de chegada reais por hora — PDV (clientes/hora) =====
PDV_ALTA_DU  = {10:1.8,11:4.8,12:16.2,13:21.7,14:20.9,15:21.0,
                16:20.6,17:19.2,18:14.3,19:8.4, 20:5.0, 21:2.5}
PDV_ALTA_FDS = {10:3.6,11:11.6,12:17.1,13:25.5,14:27.1,15:26.5,
                16:27.9,17:27.2,18:18.5,19:10.4,20:8.4, 21:5.3}
PDV_BAIXA_DU = {10:1.5,11:4.2,12:15.3,13:20.0,14:19.3,15:18.3,
                16:17.2,17:14.6,18:8.5, 19:5.2, 20:3.4, 21:2.2}
PDV_BAIXA_FDS= {10:2.8,11:10.1,12:14.2,13:22.6,14:27.6,15:26.8,
                16:25.5,17:23.6,18:13.7,19:7.6, 20:5.5, 21:3.5}

# ===== Taxas de chegada reais por hora — iFood (pedidos/hora) =====
IFOOD_ALTA_DU  = {10:0.1,11:0.4,12:0.9,13:1.5,14:2.0,15:2.5,
                  16:2.1,17:1.5,18:1.3,19:1.4,20:1.2,21:0.6}
IFOOD_ALTA_FDS = {10:0.2,11:0.4,12:1.2,13:2.2,14:3.6,15:4.5,
                  16:4.8,17:4.5,18:3.2,19:2.2,20:2.0,21:0.8}
IFOOD_BAIXA_DU = {10:0.2,11:0.3,12:0.4,13:1.1,14:1.4,15:1.8,
                  16:1.6,17:1.1,18:0.9,19:0.9,20:0.8,21:0.4}
IFOOD_BAIXA_FDS= {10:0.2,11:0.4,12:0.9,13:1.8,14:3.6,15:3.7,
                  16:3.4,17:2.4,18:2.1,19:1.9,20:1.3,21:0.8}

_PDV   = {("alta","DU"):PDV_ALTA_DU,  ("alta","FDS"):PDV_ALTA_FDS,
          ("baixa","DU"):PDV_BAIXA_DU,("baixa","FDS"):PDV_BAIXA_FDS}
_IFOOD = {("alta","DU"):IFOOD_ALTA_DU, ("alta","FDS"):IFOOD_ALTA_FDS,
          ("baixa","DU"):IFOOD_BAIXA_DU,("baixa","FDS"):IFOOD_BAIXA_FDS}

def taxa_pdv(h):
    return _PDV.get((TEMPORADA, DIA), {}).get(h, 0.0)

def taxa_ifood(h):
    return _IFOOD.get((TEMPORADA, DIA), {}).get(h, 0.0)

def mes_para_temporada(mes):
    return "alta" if mes in [1,2,3,9,10,11,12] else "baixa"

# ===== Paciencia (reneging) =====
PACIENCIA_LOJA  = 25
PACIENCIA_IFOOD = 60

# ===== Despacho cozinha: 2 loja : 1 delivery =====
RAZAO_LOJA     = 2
RAZAO_DELIVERY = 1

# ===== Paradas da cozinha =====
MODELAR_PARADAS     = True
MEDIA_ENTRE_PARADAS = 14.0
PARADAS      = ["Limpeza","Reposicao","Organizacao","Outro"]
PESO_PARADAS = [25, 17, 6, 2]

# ===== Cenario B: Totem (placeholder) =====
USAR_TOTEM        = False
N_TOTEM           = 1
FATOR_TEMPO_TOTEM = 1.20

# ===================================================================
# Distribuicoes de tempo (PASSO 3 — min)
# ===================================================================
def _normal_pos(mu, sd):
    return max(0.05, random.gauss(mu, sd))

def tempo(tipo):
    if tipo == "caixa_self":    return _normal_pos(0.65, 0.13)
    if tipo == "caixa_cozinha": return _normal_pos(1.21, 0.15)
    if tipo == "caixa_para":    return _normal_pos(1.61, 0.29)
    if tipo == "self_service":  return random.triangular(0.333, 3.0, 1.5)
    if tipo == "freezer":       return random.triangular(0.333, 3.0, 1.5)
    if tipo == "mesa":          return _normal_pos(12.84, 3.76)
    if tipo == "retirada":      return random.triangular(0.5, 2.0, 1.0)
    return 0.0

def tempo_preparo(cat):
    if cat == "simples":   return _normal_pos(1.54, 0.55)
    if cat == "medio":     return _normal_pos(3.56, 0.56)
    if cat == "elaborado": return random.gammavariate(65.6, 0.0968)
    return _normal_pos(3.0, 0.5)

def tempo_parada(tipo):
    if tipo == "Limpeza":   return random.lognormvariate(1.115, 0.494)
    if tipo == "Reposicao": return random.gammavariate(7.69, 0.505)
    if tipo == "Organizacao": return random.triangular(8.0, 20.0, 9.5)
    return random.triangular(2.0, 3.0, 2.5)

def sorteia_categoria():
    return random.choices(["simples","medio","elaborado"],
                          weights=[P_SIMPLES,P_MEDIO,P_ELABORADO])[0]

def sorteia_parada():
    return random.choices(PARADAS, weights=PESO_PARADAS)[0]
