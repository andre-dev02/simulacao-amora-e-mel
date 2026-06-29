# Sorveteria Amora & Mel — Simulação de Eventos Discretos (SimPy)

Trabalho de **Simulação de Sistemas Logísticos** (UFMG) — Prof. João Flávio.

**Pergunta de pesquisa:** a alocação atual de funcionários (caixa e cozinheiros)
é adequada para o atendimento e a eficiência operacional da unidade principal?

O sistema simula a operação da sorveteria (10h–22h) ao longo de um **ano inteiro
(365 dias)**, com dias úteis e fins de semana, e produz métricas com intervalo
de confiança de 95%.

---

## Estrutura

```
amora_e_mel_2/
├── main.py            <- ponto de entrada (menu de comandos)
├── config.py          <- TODOS os parâmetros (cenários, distribuições, etc.)
├── modelo.py          <- modelo SimPy do DCA + coleta de métricas
├── metricas.py        <- métricas do dia + estatística (IC 95%, nº de réplicas)
├── replicacoes.py     <- N réplicas com IC 95% (M2/M5)
├── anual.py           <- simulação de 365 dias (M5)
├── warmup.py          <- determinação gráfica do warm-up (M1)
├── validacao.py       <- validação vs dados reais por hora (M3)
├── cenarios.py        <- comparação de cenários (M4)
├── requirements.txt
├── run.sh
└── dados_entrada/
    └── Sistemas_logi_sticos.xlsx   (suas amostragens — referência)
```

---

## Instalação (primeira vez)

```bash
pip install -r requirements.txt
# ou, manualmente:
pip install simpy matplotlib
```

(`matplotlib` é opcional — só para o gráfico de warm-up.)

---

## Como rodar

Todos os comandos saem do `main.py`:

| Comando | O que faz |
|---|---|
| `python main.py dia`       | Simula 1 dia mostrando os eventos (verbose) |
| `python main.py replicas`  | N réplicas com IC 95% + nº de réplicas (M2/M5) |
| `python main.py anual`     | **Simulação dos 365 dias** com IC 95% (M5) |
| `python main.py warmup`    | Gráfico do warm-up `warmup_DU.png` (M1) |
| `python main.py validacao` | Validação contra os dados reais por hora (M3) |
| `python main.py cenarios`  | Compara atual × +1 caixa × +1 cozinheiro (M4) |

No Mac/Linux use `python3` se necessário, ou `bash run.sh anual`.

**Exemplos:**
```bash
python main.py anual          # roda o ano inteiro (~4 s)
python main.py cenarios       # responde a pergunta de pesquisa
python main.py warmup FDS     # warm-up do fim de semana
```

---

## Onde mexer (config.py)

```python
DIA = "DU"            # "DU" (dia útil) ou "FDS" (fim de semana)
WARMUP = 30           # minutos descartados (transiente)
N_REPLICAS = 30       # réplicas por cenário
DIAS_ANO = 365        # dias da simulação anual

N_CAIXA = 1           # nº de caixas (Cenário A)
COZ_EXTRA = 0         # cozinheiros adicionais (para cenários)
N_MESAS = 20
PACIENCIA_LOJA = 25   # min de espera na cozinha (loja)
PACIENCIA_IFOOD = 60  # min (iFood)
```

As distribuições (PASSO 3) e as taxas de chegada por hora (D1) também estão
no `config.py`, todas comentadas.

---

## O que o modelo implementa (DCA aprovado)

- **4 fluxos:** self-service (50%), pote (10%), cozinha (40%), iFood
- **Fork-join** no fluxo 3: pedido vai à cozinha em paralelo à busca de mesa
- **Balking** (sem mesa) e **reneging** (espera na cozinha: 25 min loja / 60 min iFood)
- **Despacho 2 loja : 1 delivery** na cozinha
- **Escala horária de cozinheiros** (1–3 conforme a hora e o dia)
- **Paradas** da cozinha (limpeza, reposição, organização)
- **Chegadas Poisson não-estacionárias** (taxa muda a cada hora, dos dados reais)

---

## Próximos passos sugeridos

- Cenário B (totem): preencher os tempos no `config.py` com o benchmark da
  desenvolvedora e ligar `USAR_TOTEM = True`
- Incluir custo operacional diário (dados de C7 já estão na planilha)
- Refinar a frequência de paradas da cozinha (`MEDIA_ENTRE_PARADAS`)

---
**André** — Simulação de Sistemas Logísticos, UFMG · Junho 2026
