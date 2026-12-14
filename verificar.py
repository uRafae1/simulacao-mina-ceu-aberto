"""Confere as saídas e reconstrói a primeira replicação de cada política."""
import csv
import io
import json
import math
import runpy
from pathlib import Path

sim = runpy.run_path("mine-sim.py")
sementes = set()
for nome in ["fixa", "dinamica"]:
    cfg = json.loads(Path(nome + ".json").read_text())
    with open(cfg["output"], newline="") as arq:
        linhas = list(csv.DictReader(arq))
    assert len(linhas) == cfg["replication"]
    for i, linha in enumerate(linhas):
        r = {k: float(v) for k, v in linha.items()}
        assert all(math.isfinite(v) and v >= 0 for v in r.values())
        assert r["REPLICATION"] == i + 1 and r["SEED"] == cfg["seed"] + i
        assert r["SEED"] not in sementes
        sementes.add(r["SEED"])
        assert r["ORE_PRODUCTION"] + r["WASTE_PRODUCTION"] == r["TOTAL_TONNES"]
        for k in ["ORE_PRODUCTION", "WASTE_PRODUCTION"]:
            assert r[k] % cfg["payload"] == 0
        assert math.isclose(r["WASTE_ORE_RATIO"], r["WASTE_PRODUCTION"] / r["ORE_PRODUCTION"])
        assert math.isclose(r["IDLE_TIME"] + r["AVERAGE_PHYSICAL_UTILIZATION"], 100)
    log = io.StringIO()
    log.write(sim["MineSimulation"].TRACE_HEADER)
    mina = sim["MineSimulation"](sim["parse_mine_input"](cfg["input"]),
        cfg["wasteoreratio"], cfg["horizon"], cfg["payload"], cfg["seed"],
        trace_file=log, dynamic_allocation=cfg["dinamic"])
    for k, v in mina.run().items():
        assert math.isclose(v, float(linhas[0][k]))
    log.seek(0)
    tempo = 0
    rotas = {}
    descargas = {"MINERIO": 0, "ESTERIL": 0}
    pendentes = {}
    iniciais = set()
    for evento in csv.DictReader(log, delimiter="\t"):
        agora = float(evento["CLOCK_MIN"])
        assert tempo <= agora <= cfg["horizon"] * 60
        tempo = agora
        cam = evento["TRUCK"]
        tipo = evento["EVENT"]
        if tipo in ("FIM_ALOCACAO", "REDESPACHO"):
            assert evento["NEXT_EVENT"] == "FIM_MOV_VAZIO"
            if cam not in iniciais:
                assert tipo == "FIM_ALOCACAO" and agora == 0
                iniciais.add(cam)
            else:
                assert pendentes.pop(cam) == (tipo, agora)
        if evento["EVENT"] == "FIM_BASCULAMENTO":
            assert cam not in pendentes
            if agora >= cfg["horizon"] * 60 - 15:
                assert evento["NEXT_EVENT"] == "PARADA_FIM_TURNO"
            else:
                proximo = "FIM_ALOCACAO" if cfg["dinamic"] else "REDESPACHO"
                assert evento["NEXT_EVENT"] == proximo
                pendentes[cam] = (proximo, agora)
            descargas[evento["MATERIAL"]] += cfg["payload"]
            rotas.setdefault(evento["TRUCK"], set()).add((evento["MACHINE"], evento["DEST"]))
        if evento["EVENT"] == "REDESPACHO":
            assert agora < cfg["horizon"] * 60 - 15
    assert len(iniciais) == mina.cfg.num_cam and not pendentes
    assert descargas["MINERIO"] == mina.ore_tonnes
    assert descargas["ESTERIL"] == mina.waste_tonnes
    assert len(rotas) == mina.cfg.num_cam
    mudaram = sum(len(x) > 1 for x in rotas.values())
    assert bool(mudaram) == cfg["dinamic"]
    print(nome, len(linhas), "replicações verificadas. Mudanças de rota na primeira:", mudaram, "caminhões")
