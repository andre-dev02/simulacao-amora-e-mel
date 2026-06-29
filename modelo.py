"""
modelo.py - Modelo SimPy da Sorveteria Amora & Mel (DCA completo).
Uso como biblioteca:  met = modelo.simular_dia("DU","alta", semente=42)
"""
import simpy, random
import config as cfg
from metricas import Metricas

def hora_atual(env): return 10 + int(env.now // 60)
def log(env, msg):
    if cfg.VERBOSE: print(f"{env.now:7.2f} min ({hora_atual(env):02d}h)  {msg}")

class Pedido:
    def __init__(self, env, nome, tipo, categoria, paciencia):
        self.nome=nome; self.tipo=tipo; self.categoria=categoria
        self.paciencia=paciencia; self.entrada=env.now
        self.pronto=env.event(); self.em_preparo=False; self.abandonado=False

class Cozinha:
    def __init__(self, env, met):
        self.env=env; self.met=met
        self.ativos=cfg.cozinheiros_na_hora(hora_atual(env))
        self.ocupados=0; self.fila_loja=[]; self.fila_delivery=[]
        self.ciclo=0; self.sinal=env.event(); self.reneging=0
        env.process(self.gestor_turno())
        env.process(self.despachante())
        if cfg.MODELAR_PARADAS: env.process(self.gerador_paradas())

    def livres(self): return self.ativos - self.ocupados
    def acorda(self):
        a=self.sinal; self.sinal=self.env.event()
        if not a.triggered: a.succeed()

    def adiciona(self, pedido):
        (self.fila_loja if pedido.tipo=="loja" else self.fila_delivery).append(pedido)
        log(self.env, f"{pedido.nome}: fila cozinha ({pedido.tipo})")
        self.env.process(self.vigia_reneging(pedido)); self.acorda()

    def vigia_reneging(self, pedido):
        yield self.env.timeout(pedido.paciencia)
        if not pedido.em_preparo and not pedido.abandonado:
            pedido.abandonado=True
            f=self.fila_loja if pedido.tipo=="loja" else self.fila_delivery
            if pedido in f: f.remove(pedido)
            self.reneging+=1; self.met.reg_reneging(self.env.now)
            if not pedido.pronto.triggered: pedido.pronto.succeed("abandonou")
            log(self.env, f"{pedido.nome}: DESISTE cozinha")

    def ha_pedido(self):
        return any(not p.abandonado for p in self.fila_loja) or \
               any(not p.abandonado for p in self.fila_delivery)

    def proximo(self):
        loja  = [p for p in self.fila_loja     if not p.abandonado]
        deliv = [p for p in self.fila_delivery if not p.abandonado]
        if loja and deliv:
            if self.ciclo < cfg.RAZAO_LOJA: self.ciclo+=1; return loja[0]
            self.ciclo=0; return deliv[0]
        if loja:  return loja[0]
        if deliv: self.ciclo=0; return deliv[0]
        return None

    def despachante(self):
        while True:
            while not (self.livres()>0 and self.ha_pedido()): yield self.sinal
            p=self.proximo()
            if p is None: continue
            p.em_preparo=True
            f=self.fila_loja if p.tipo=="loja" else self.fila_delivery
            if p in f: f.remove(p)
            self.ocupados+=1; self.env.process(self.preparar(p))

    def preparar(self, p):
        self.met.esp_cozinha(self.env.now, self.env.now - p.entrada)
        log(self.env, f"{p.nome}: INICIA preparo ({p.categoria})")
        yield self.env.timeout(cfg.tempo_preparo(p.categoria))
        self.ocupados-=1
        if not p.pronto.triggered: p.pronto.succeed("pronto")
        log(self.env, f"{p.nome}: preparo PRONTO"); self.acorda()

    def gestor_turno(self):
        while True:
            self.ativos=cfg.cozinheiros_na_hora(hora_atual(self.env)); self.acorda()
            prox=(int(self.env.now//60)+1)*60
            yield self.env.timeout(max(0.0001, prox-self.env.now))

    def gerador_paradas(self):
        while True:
            yield self.env.timeout(random.expovariate(1.0/cfg.MEDIA_ENTRE_PARADAS))
            if self.livres()>0: self.env.process(self.fazer_pausa())

    def fazer_pausa(self):
        tipo=cfg.sorteia_parada(); self.ocupados+=1
        log(self.env, f"Cozinheiro PAUSA ({tipo})")
        yield self.env.timeout(cfg.tempo_parada(tipo))
        self.ocupados-=1
        log(self.env, f"Cozinheiro VOLTA ({tipo})"); self.acorda()

class Sorveteria:
    def __init__(self, env, met):
        self.env=env; self.met=met
        self.caixa       =simpy.Resource(env, cfg.N_CAIXA)
        self.mesas       =simpy.Resource(env, cfg.N_MESAS)
        self.self_service=simpy.Resource(env, cfg.N_SELF)
        self.freezer     =simpy.Resource(env, cfg.N_FREEZER)
        self.cozinha     =Cozinha(env, met)
        self.chegadas    =0
        env.process(self.monitor())

    def tem_mesa_livre(self): return self.mesas.count < self.mesas.capacity

    def monitor(self):
        dt=cfg.DT_AMOSTRAGEM
        while True:
            yield self.env.timeout(dt)
            if cfg.GRAVAR_SERIE:
                proxy=(self.caixa.count+self.self_service.count+self.freezer.count
                       +self.mesas.count+self.cozinha.ocupados
                       +len(self.cozinha.fila_loja)+len(self.cozinha.fila_delivery))
                self.met.serie_tempo.append(proxy)
            if self.env.now < self.met.warmup: continue
            self.met.area["caixa"]   +=self.caixa.count*dt
            self.met.area["mesas"]   +=self.mesas.count*dt
            self.met.area["self"]    +=self.self_service.count*dt
            self.met.area["freezer"] +=self.freezer.count*dt
            self.met.area["cozinha"] +=self.cozinha.ocupados*dt
            self.met.cap_time["caixa"]   +=self.caixa.capacity*dt
            self.met.cap_time["mesas"]   +=self.mesas.capacity*dt
            self.met.cap_time["self"]    +=self.self_service.capacity*dt
            self.met.cap_time["freezer"] +=self.freezer.capacity*dt
            self.met.cap_time["cozinha"] +=self.cozinha.ativos*dt

# --- Fluxos ---
def cliente_self(env, nome, loja):
    chegada=env.now
    log(env,f"{nome}: chega (self)")
    with loja.self_service.request() as r:
        yield r; yield env.timeout(cfg.tempo("self_service"))
    t0=env.now
    with loja.caixa.request() as r:
        yield r; loja.met.esp_caixa(env.now,env.now-t0)
        yield env.timeout(cfg.tempo("caixa_self"))
    if loja.tem_mesa_livre():
        m=loja.mesas.request(); yield m
        yield env.timeout(cfg.tempo("mesa"))
        loja.mesas.release(m)
        loja.met.reg_atendido(env.now,hora_atual(env))
        loja.met.no_sistema(env.now,env.now-chegada)
        log(env,f"{nome}: come e sai")
    else:
        loja.met.reg_balking(env.now); log(env,f"{nome}: balking (sem mesa)")

def cliente_pote(env, nome, loja):
    chegada=env.now
    log(env,f"{nome}: chega (pote)")
    with loja.freezer.request() as r:
        yield r; yield env.timeout(cfg.tempo("freezer"))
    t0=env.now
    with loja.caixa.request() as r:
        yield r; loja.met.esp_caixa(env.now,env.now-t0)
        yield env.timeout(cfg.tempo("caixa_para"))
    loja.met.reg_atendido(env.now,hora_atual(env))
    loja.met.no_sistema(env.now,env.now-chegada)
    log(env,f"{nome}: leva pote")

def cliente_cozinha(env, nome, loja):
    chegada=env.now
    log(env,f"{nome}: chega (cozinha)")
    t0=env.now
    with loja.caixa.request() as r:
        yield r; loja.met.esp_caixa(env.now,env.now-t0)
        yield env.timeout(cfg.tempo("caixa_cozinha"))
    pedido=Pedido(env,nome,"loja",cfg.sorteia_categoria(),cfg.PACIENCIA_LOJA)
    loja.cozinha.adiciona(pedido)
    if loja.tem_mesa_livre():
        m=loja.mesas.request(); yield m
        status=yield pedido.pronto
        if status=="pronto":
            yield env.timeout(cfg.tempo("mesa"))
            loja.met.reg_atendido(env.now,hora_atual(env))
            loja.met.no_sistema(env.now,env.now-chegada)
            log(env,f"{nome}: come e sai")
        else:
            log(env,f"{nome}: sai (pedido expirou)")
        loja.mesas.release(m)
    else:
        loja.met.reg_balking(env.now); log(env,f"{nome}: balking")

def pedido_ifood(env, nome, loja):
    chegada=env.now
    log(env,f"{nome}: iFood entra")
    pedido=Pedido(env,nome,"delivery",cfg.sorteia_categoria(),cfg.PACIENCIA_IFOOD)
    loja.cozinha.adiciona(pedido)
    status=yield pedido.pronto
    if status=="pronto":
        yield env.timeout(cfg.tempo("retirada"))
        loja.met.reg_atendido(env.now,hora_atual(env))
        loja.met.no_sistema(env.now,env.now-chegada)
        log(env,f"{nome}: motoboy retira")
    else:
        log(env,f"{nome}: iFood cancelado")

def chegadas_pdv(env, loja):
    n=0
    while True:
        taxa=cfg.taxa_pdv(hora_atual(env))
        if taxa<=0: yield env.timeout(5); continue
        yield env.timeout(random.expovariate(taxa/60.0))
        if env.now>=cfg.DURACAO: break
        n+=1; loja.chegadas+=1; loja.met.chegadas+=1
        loja.met.chegadas_hora[hora_atual(env)]+=1
        tipo=random.choices(["self","cozinha","pote"],
                            weights=[cfg.P_SELF,cfg.P_COZINHA,cfg.P_POTE])[0]
        nome=f"PDV{n:04d}-{tipo}"
        if tipo=="self":    env.process(cliente_self(env,nome,loja))
        elif tipo=="cozinha": env.process(cliente_cozinha(env,nome,loja))
        else:               env.process(cliente_pote(env,nome,loja))

def chegadas_ifood(env, loja):
    n=0
    while True:
        taxa=cfg.taxa_ifood(hora_atual(env))
        if taxa<=0: yield env.timeout(5); continue
        yield env.timeout(random.expovariate(taxa/60.0))
        if env.now>=cfg.DURACAO: break
        n+=1; loja.chegadas+=1; loja.met.chegadas+=1
        loja.met.chegadas_hora[hora_atual(env)]+=1
        env.process(pedido_ifood(env,f"iFood{n:04d}",loja))

def simular_dia(dia="DU", temporada="alta", semente=None, verbose=False):
    cfg.DIA=dia; cfg.TEMPORADA=temporada; cfg.VERBOSE=verbose
    if semente is not None: random.seed(semente)
    env=simpy.Environment()
    met=Metricas(warmup=cfg.WARMUP)
    loja=Sorveteria(env,met)
    env.process(chegadas_pdv(env,loja))
    env.process(chegadas_ifood(env,loja))
    env.run(until=cfg.DURACAO)
    return met

def main():
    cfg.VERBOSE=True
    met=simular_dia(cfg.DIA, cfg.TEMPORADA, semente=cfg.SEED, verbose=True)
    r=met.resumo()
    print(f"\n--- Resumo ({cfg.DIA} | {cfg.TEMPORADA}) ---")
    print(f"  Atendidos: {int(r['atendidos'])} | "
          f"espera caixa: {r['espera_caixa']:.2f} min | "
          f"espera cozinha: {r['espera_cozinha']:.2f} min")
    print(f"  Ocup -> caixa {r['ocup_caixa']:.0%} | "
          f"cozinha {r['ocup_cozinha']:.0%} | mesas {r['ocup_mesas']:.0%}")
    print(f"  Desistencias -> sem mesa {r['taxa_balking']:.1%} | "
          f"cozinha {r['taxa_reneging']:.1%}")

if __name__=="__main__":
    main()
