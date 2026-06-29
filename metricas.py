"""
metricas.py - Coleta de metricas de saida e ferramentas estatisticas.

Duas partes:
  1) classe Metricas: acumula observacoes de UM dia (respeitando o warm-up)
     e produz um resumo (esperas, ocupacoes, taxas de desistencia, throughput).
  2) funcoes de estatistica para as REPLICAS: media +- IC 95% (t-Student) e
     o numero de replicas necessario para erro relativo de 5% (M2).
"""
import math
from statistics import mean, stdev


# =====================================================================
# 1) Metricas de um dia
# =====================================================================
class Metricas:
    def __init__(self, warmup=0.0):
        self.warmup = warmup
        self.espera_caixa = []      # min de espera na fila do caixa
        self.espera_cozinha = []    # min de espera ate iniciar o preparo
        self.tempo_sistema = []     # min totais no sistema (chegada -> saida)
        self.chegadas = 0
        self.atendidos = 0
        self.balking = 0
        self.reneging = 0
        self.servidos_hora = {h: 0 for h in range(10, 22)}
        self.chegadas_hora = {h: 0 for h in range(10, 22)}
        self.serie_tempo = []       # n. no sistema amostrado (analise de warm-up)
        # ocupacao: area sob a curva (Integral de ocupados.dt) / capacidade.dt
        self.area = {"caixa": 0.0, "cozinha": 0.0, "mesas": 0.0,
                     "self": 0.0, "freezer": 0.0}
        self.cap_time = {k: 0.0 for k in self.area}

    # ---- registros (todos respeitam o warm-up pelo tempo t) ----
    def esp_caixa(self, t, w):
        if t >= self.warmup:
            self.espera_caixa.append(w)

    def esp_cozinha(self, t, w):
        if t >= self.warmup:
            self.espera_cozinha.append(w)

    def no_sistema(self, t, w):
        if t >= self.warmup:
            self.tempo_sistema.append(w)

    def reg_balking(self, t):
        if t >= self.warmup:
            self.balking += 1

    def reg_reneging(self, t):
        if t >= self.warmup:
            self.reneging += 1

    def reg_atendido(self, t, hora):
        if t >= self.warmup:
            self.atendidos += 1
            if hora in self.servidos_hora:
                self.servidos_hora[hora] += 1

    # ---- resumo do dia ----
    def resumo(self):
        def m(x):
            return sum(x) / len(x) if x else 0.0
        ocup = {}
        for k in self.area:
            ocup[k] = (self.area[k] / self.cap_time[k]) if self.cap_time[k] > 0 else 0.0
        total = self.atendidos + self.balking + self.reneging
        return {
            "espera_caixa": m(self.espera_caixa),
            "espera_cozinha": m(self.espera_cozinha),
            "tempo_sistema": m(self.tempo_sistema),
            "ocup_caixa": ocup["caixa"],
            "ocup_cozinha": ocup["cozinha"],
            "ocup_mesas": ocup["mesas"],
            "ocup_self": ocup["self"],
            "ocup_freezer": ocup["freezer"],
            "taxa_balking": (self.balking / total) if total > 0 else 0.0,
            "taxa_reneging": (self.reneging / total) if total > 0 else 0.0,
            "atendidos": float(self.atendidos),
        }


# Rotulos legiveis das metricas (para tabelas e relatorios)
ROTULOS = {
    "espera_caixa":   "Espera media no caixa (min)",
    "espera_cozinha": "Espera media na cozinha (min)",
    "tempo_sistema":  "Tempo medio no sistema (min)",
    "ocup_caixa":     "Ocupacao do caixa",
    "ocup_cozinha":   "Ocupacao da cozinha",
    "ocup_mesas":     "Ocupacao das mesas",
    "ocup_self":      "Ocupacao do self-service",
    "ocup_freezer":   "Ocupacao do freezer",
    "taxa_balking":   "Taxa de desistencia (sem mesa)",
    "taxa_reneging":  "Taxa de desistencia (cozinha)",
    "atendidos":      "Clientes atendidos / dia",
}


# =====================================================================
# 2) Estatistica das replicas (IC 95% e numero de replicas - M2/M5)
# =====================================================================
# Tabela t-Student (bicaudal, 95%) por graus de liberdade
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
        8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160,
        14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093,
        20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060,
        26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042, 40: 2.021,
        60: 2.000, 120: 1.980}

def t_critico(df):
    """Valor t-Student (95% bicaudal) para df graus de liberdade."""
    if df <= 0:
        return float("nan")
    if df in _T95:
        return _T95[df]
    if df > 120:
        return 1.96
    # aproxima pelo maior df tabelado <= df
    for k in sorted(_T95, reverse=True):
        if k <= df:
            return _T95[k]
    return _T95[1]

def intervalo_confianca(valores):
    """Retorna (media, meia-largura do IC 95%)."""
    n = len(valores)
    if n < 2:
        return (mean(valores) if valores else 0.0, 0.0)
    m = mean(valores)
    s = stdev(valores)
    h = t_critico(n - 1) * s / math.sqrt(n)
    return (m, h)

def replicas_necessarias(valores, erro_rel=0.05):
    """
    M2: numero minimo de replicas para erro relativo 'erro_rel' (IC 95%).
    Metodo iterativo: n = (t_{n-1} * s / (erro_rel * media))^2
    """
    n0 = len(valores)
    if n0 < 2:
        return n0
    m = mean(valores)
    s = stdev(valores)
    if m == 0:
        return n0
    n = n0
    for _ in range(100):
        t = t_critico(n - 1)
        n_novo = math.ceil((t * s / (erro_rel * abs(m))) ** 2)
        if n_novo <= n:
            return n
        n = n_novo
    return n
