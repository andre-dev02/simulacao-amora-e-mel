"""
main.py - Sorveteria Amora & Mel

Comandos:
  python main.py info                        parametros e distribuicoes usados
  python main.py dia [DU|FDS] [alta|baixa] [seed]  1 dia com todos os eventos
  python main.py replicas [DU|FDS]           IC 95% por combinacao
  python main.py anual                       365 dias com IC
  python main.py decenal                     10 anos com relatorio completo
  python main.py decenal_cenarios            10 anos: Atual vs Reduzido
  python main.py cenarios [DU|FDS|ambos]     comparacao de cenarios
  python main.py warmup [DU|FDS]             grafico de warm-up (M1)
  python main.py validacao                   validacao vs dados reais (M3)
"""
import sys

def menu(): print(__doc__)

def main():
    if len(sys.argv) < 2: menu(); return
    cmd  = sys.argv[1].lower()
    args = sys.argv[2:]

    if cmd == "info":
        import info; info.main()

    elif cmd == "dia":
        import config as cfg, modelo
        cfg.DIA       = args[0].upper() if len(args) > 0 else "DU"
        cfg.TEMPORADA = args[1].lower() if len(args) > 1 else "alta"
        cfg.SEED      = int(args[2])    if len(args) > 2 else 1
        cfg.VERBOSE   = True
        print(f"\n=== {cfg.DIA} | {cfg.TEMPORADA} | seed={cfg.SEED} "
              f"| warm-up={cfg.WARMUP} min ===\n")
        modelo.main()

    elif cmd == "replicas":
        import config as cfg, replicacoes
        dias = [args[0].upper()] if args else ["DU","FDS"]
        for d in dias:
            for t in ["alta","baixa"]:
                res = replicacoes.rodar_replicas(d, t, cfg.N_REPLICAS)
                replicacoes.imprimir(d, t, res)

    elif cmd == "anual":
        import anual; anual.main()

    elif cmd == "decenal":
        import decenal; decenal.main()

    elif cmd == "decenal_cenarios":
        import decenal_cenarios; decenal_cenarios.main()

    elif cmd == "cenarios":
        import cenarios
        cenarios.main(alvo=args[0] if args else "ambos")

    elif cmd == "warmup":
        import warmup
        warmup.main(args[0].upper() if args else "DU")

    elif cmd == "validacao":
        import validacao; validacao.main()

    else:
        print(f"Comando desconhecido: '{cmd}'\n"); menu()

if __name__ == "__main__": main()
