"""Executa as duas configurações e compara os resultados."""
import json
from pathlib import Path
import subprocess
import sys

pasta = Path(__file__).resolve().parent
(pasta / "brutos").mkdir(exist_ok=True)
arquivos = []
for nome in ["fixa", "dinamica"]:
    config = json.loads((pasta / (nome + ".json")).read_text())
    arquivos.append(config["output"])
    comando = [sys.executable, "mine-sim.py"]
    if config.pop("dinamic"):
        comando.append("--dinamic")
    for chave, valor in config.items():
        comando.extend(["--" + chave, str(valor)])
    print("Simulando", nome, flush=True)
    subprocess.run(comando, cwd=pasta, check=True)

subprocess.run([sys.executable, "mine-stats.py", "--opt1", arquivos[0],
                "--opt2", arquivos[1], "--conflevel", "0.95"], cwd=pasta, check=True)
