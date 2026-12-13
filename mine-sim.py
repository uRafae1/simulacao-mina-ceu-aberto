#!/usr/bin/env python3
import argparse
import csv
import math
import os
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, TextIO, Tuple

import numpy as np
import simpy


@dataclass
class MineConfig:
    num_maq: int
    num_cam: int
    local_carga: List[int]
    local_descarga: List[int]
    local_origem: List[int]
    load_names: Dict[int, str]
    load_material: Dict[int, str]
    dump_names: Dict[int, str]
    dump_material: Dict[int, str]
    origin_names: Dict[int, str]
    ore_loads: List[int]
    waste_loads: List[int]
    ore_dumps: List[int]
    waste_dumps: List[int]
    loader_allocations: List[Tuple[int, int]]
    truck_allocations: List[Tuple[int, int]]
    mov_vazio: Dict[Tuple[int, int], Tuple[float, float]]
    mov_cheio: Dict[Tuple[int, int], Tuple[float, float]]
    carga: Dict[int, Tuple[float, float]]
    manobra_carga: Dict[int, Tuple[float, float]]
    basculamento: Dict[int, Tuple[float, float]]
    manobra_basc: Dict[int, Tuple[float, float]]


def _normalize_material(token: str) -> Optional[str]:
    up = token.strip().upper()
    if up in ("MINERIO", "MINÉRIO", "ORE", "M"):
        return "MINERIO"
    if up in ("ESTERIL", "ESTÉRIL", "WASTE", "E"):
        return "ESTERIL"
    return None


def parse_mine_input(filepath: str) -> MineConfig:
    num_maq = 0
    num_cam = 0
    local_carga: List[int] = []
    local_descarga: List[int] = []
    local_origem: List[int] = []

    load_names: Dict[int, str] = {}
    load_material: Dict[int, str] = {}
    dump_names: Dict[int, str] = {}
    dump_material: Dict[int, str] = {}
    origin_names: Dict[int, str] = {}

    loader_allocations: List[Tuple[int, int]] = []
    truck_allocations: List[Tuple[int, int]] = []

    mov_vazio: Dict[Tuple[int, int], Tuple[float, float]] = {}
    mov_cheio: Dict[Tuple[int, int], Tuple[float, float]] = {}
    carga: Dict[int, Tuple[float, float]] = {}
    manobra_carga: Dict[int, Tuple[float, float]] = {}
    basculamento: Dict[int, Tuple[float, float]] = {}
    manobra_basc: Dict[int, Tuple[float, float]] = {}

    with open(filepath, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            tag = parts[0].upper()

            if tag == "NUMMAQ":
                num_maq = int(parts[1])
            elif tag == "NUMCAM":
                num_cam = int(parts[1])
            elif tag == "LOCAL.CARGA":
                node = int(parts[1])
                if node not in local_carga:
                    local_carga.append(node)
                if len(parts) >= 4:
                    load_names[node] = parts[2]
                    mat = _normalize_material(parts[3])
                    if mat is not None:
                        load_material[node] = mat
                elif len(parts) == 3:
                    mat = _normalize_material(parts[2])
                    if mat is not None:
                        load_material[node] = mat
                        load_names[node] = f"CARGA_{node}"
                    else:
                        load_names[node] = parts[2]
                else:
                    load_names.setdefault(node, f"CARGA_{node}")
            elif tag == "LOCAL.DESCARGA":
                node = int(parts[1])
                if node not in local_descarga:
                    local_descarga.append(node)
                if len(parts) >= 4:
                    dump_names[node] = parts[2]
                    mat = _normalize_material(parts[3])
                    if mat is not None:
                        dump_material[node] = mat
                elif len(parts) == 3:
                    mat = _normalize_material(parts[2])
                    if mat is not None:
                        dump_material[node] = mat
                        dump_names[node] = f"DESCARGA_{node}"
                    else:
                        dump_names[node] = parts[2]
                else:
                    dump_names.setdefault(node, f"DESCARGA_{node}")
            elif tag == "LOCAL.ORIGEM":
                node = int(parts[1])
                if node not in local_origem:
                    local_origem.append(node)
                if len(parts) >= 3:
                    origin_names[node] = parts[2]
            elif tag in ("ALOCACAO.CARGA", "ALOCACAO"):
                loader_allocations.append((int(parts[1]), int(parts[2])))
            elif tag == "ALOCACAO.CAMINHAO":
                truck_allocations.append((int(parts[1]), int(parts[2])))
            elif tag == "MOV.VAZIO":
                mov_vazio[(int(parts[1]), int(parts[2]))] = (
                    float(parts[3]),
                    float(parts[4]),
                )
            elif tag == "MOV.CHEIO":
                mov_cheio[(int(parts[1]), int(parts[2]))] = (
                    float(parts[3]),
                    float(parts[4]),
                )
            elif tag == "CARGA":
                carga[int(parts[1])] = (float(parts[2]), float(parts[3]))
            elif tag == "MANOBRA.CARGA":
                manobra_carga[int(parts[1])] = (float(parts[2]), float(parts[3]))
            elif tag == "BASCULAMENTO":
                basculamento[int(parts[1])] = (float(parts[2]), float(parts[3]))
            elif tag == "MANOBRA.BASC":
                manobra_basc[int(parts[1])] = (float(parts[2]), float(parts[3]))

    if any(d not in dump_material for d in local_descarga):
        crusher_candidates = {166, 167, 168, 170, 171}
        for d in local_descarga:
            if d not in dump_material:
                dump_material[d] = "MINERIO" if d in crusher_candidates else "ESTERIL"

    ore_dumps = [d for d in local_descarga if dump_material.get(d) == "MINERIO"]
    waste_dumps = [d for d in local_descarga if dump_material.get(d) == "ESTERIL"]
    if not ore_dumps and local_descarga:
        first_d = local_descarga[0]
        dump_material[first_d] = "MINERIO"
        ore_dumps = [first_d]
        waste_dumps = [d for d in local_descarga if d != first_d]
    if not waste_dumps and len(local_descarga) > 1:
        last_d = ore_dumps.pop()
        dump_material[last_d] = "ESTERIL"
        waste_dumps = [last_d]

    ore_dump_set = set(ore_dumps)
    waste_dump_set = set(waste_dumps)
    for c in local_carga:
        load_names.setdefault(c, f"CARGA_{c}")
        if c not in load_material:
            dsts = [d for (src, d) in mov_cheio if src == c]
            n_ore = sum(1 for d in dsts if d in ore_dump_set)
            n_waste = sum(1 for d in dsts if d in waste_dump_set)
            if n_ore > n_waste:
                load_material[c] = "MINERIO"
            elif n_waste > n_ore:
                load_material[c] = "ESTERIL"
            elif n_ore > 0:
                load_material[c] = "MINERIO"
            else:
                load_material[c] = "ESTERIL"

    for d in local_descarga:
        dump_names.setdefault(d, f"DESCARGA_{d}")

    for o in local_origem:
        if o not in origin_names:
            if o in dump_names:
                origin_names[o] = dump_names[o]
            elif o == 3:
                origin_names[o] = "PATIO"
            else:
                origin_names[o] = f"ORIGEM_{o}"

    if not loader_allocations:
        scored: List[Tuple[int, int, int]] = []
        for idx, loc in enumerate(local_carga):
            if loc not in carga:
                continue
            in_arcs = sum(1 for (_, c) in mov_vazio if c == loc)
            out_arcs = sum(1 for (c, _) in mov_cheio if c == loc)
            scored.append((-(in_arcs + out_arcs), idx, loc))
        scored.sort()
        chosen = [loc for _, _, loc in scored[:num_maq]]
        if not chosen:
            chosen = local_carga[:num_maq]
        while len(chosen) < num_maq and chosen:
            chosen.append(chosen[len(chosen) % len(chosen)])
        loader_allocations = [(i + 1, loc) for i, loc in enumerate(chosen)]

    if not truck_allocations:
        origins = local_origem if local_origem else [3]
        truck_allocations = [
            (i + 1, origins[i % len(origins)]) for i in range(num_cam)
        ]

    ore_loads = [c for c in local_carga if load_material.get(c) == "MINERIO"]
    waste_loads = [c for c in local_carga if load_material.get(c) == "ESTERIL"]

    return MineConfig(
        num_maq=num_maq,
        num_cam=num_cam,
        local_carga=local_carga,
        local_descarga=local_descarga,
        local_origem=local_origem,
        load_names=load_names,
        load_material=load_material,
        dump_names=dump_names,
        dump_material=dump_material,
        origin_names=origin_names,
        ore_loads=ore_loads,
        waste_loads=waste_loads,
        ore_dumps=ore_dumps,
        waste_dumps=waste_dumps,
        loader_allocations=loader_allocations,
        truck_allocations=truck_allocations,
        mov_vazio=mov_vazio,
        mov_cheio=mov_cheio,
        carga=carga,
        manobra_carga=manobra_carga,
        basculamento=basculamento,
        manobra_basc=manobra_basc,
    )


def write_mine_start_dot(config: MineConfig, dot_path: str) -> None:
    def _esc(text: str) -> str:
        return text.replace('"', '\\"')

    loaders_at_loc: Dict[int, List[int]] = {}
    for maq_id, load_loc in config.loader_allocations:
        loaders_at_loc.setdefault(load_loc, []).append(maq_id)

    trucks_at_origin: Dict[int, List[int]] = {}
    for truck_id, orig_loc in config.truck_allocations:
        trucks_at_origin.setdefault(orig_loc, []).append(truck_id)

    active_load_nodes: List[int] = list(
        dict.fromkeys(loc for _, loc in config.loader_allocations)
    )
    active_load_set: Set[int] = set(active_load_nodes)

    cheio_edges: List[Tuple[int, int, str, float, float]] = []
    active_dump_set: Set[int] = set()
    for load_loc in active_load_nodes:
        l_mat = config.load_material.get(load_loc, "ESTERIL")
        for (src, dst), (mean_t, std_t) in sorted(config.mov_cheio.items()):
            if src == load_loc and config.dump_material.get(dst) == l_mat:
                cheio_edges.append((src, dst, l_mat, mean_t, std_t))
                active_dump_set.add(dst)

    possible_origins: List[int] = list(
        dict.fromkeys(list(trucks_at_origin.keys()) + sorted(active_dump_set))
    )
    possible_origin_set: Set[int] = set(possible_origins)

    vazio_edges: List[Tuple[int, int, float, float]] = []
    for (orig, dst_load), (mean_t, std_t) in sorted(config.mov_vazio.items()):
        if orig in possible_origin_set and dst_load in active_load_set:
            vazio_edges.append((orig, dst_load, mean_t, std_t))

    with open(dot_path, "w", encoding="utf-8") as f:
        f.write("digraph MineStart {\n")
        f.write("  rankdir=LR;\n")
        f.write("  splines=true;\n")
        f.write("  nodesep=0.45;\n")
        f.write("  ranksep=1.10;\n")
        f.write('  fontname="Helvetica";\n')
        f.write('  node [fontname="Helvetica", fontsize=10];\n')
        f.write('  edge [fontname="Helvetica", fontsize=9];\n\n')

        f.write("  // Nos de origem inicial (sem basculamento)\n")
        for orig in possible_origins:
            if orig in active_dump_set:
                continue
            oname = config.origin_names.get(orig, f"ORIGEM_{orig}")
            t_list = trucks_at_origin.get(orig, [])
            t_label = ", ".join(f"CAM_{t}" for t in t_list) if t_list else "nenhum"
            label = f"ORIGEM {orig} ({oname})\\nCaminhoes ({len(t_list)}): {t_label}"
            f.write(
                f'  node_{orig} [label="{_esc(label)}", shape=ellipse, '
                f'style="filled", fillcolor="#EFEFEF", color="#555555", penwidth=1.5];\n'
            )

        f.write("\n  // Nos de carga com maquinas alocadas (ALOCACAO.CARGA)\n")
        for load_loc in active_load_nodes:
            lname = config.load_names.get(load_loc, f"CARGA_{load_loc}")
            lmat = config.load_material.get(load_loc, "ESTERIL")
            maqs = loaders_at_loc.get(load_loc, [])
            maq_str = ", ".join(f"MAQ_{m}" for m in maqs)
            c_mean, c_std = config.carga.get(load_loc, (0.0, 0.0))
            fill = "#D6EAF8" if lmat == "MINERIO" else "#FDEBD0"
            border = "#1F618D" if lmat == "MINERIO" else "#B9770E"
            label = (
                f"[{maq_str}]\\n"
                f"CARGA {load_loc} ({lname})\\n"
                f"Material: {lmat}\\n"
                f"Tempo carga: {c_mean:.2f} ± {c_std:.2f} min"
            )
            f.write(
                f'  node_{load_loc} [label="{_esc(label)}", shape=box, '
                f'style="rounded,filled,bold", fillcolor="{fill}", color="{border}", penwidth=2.0];\n'
            )

        f.write("\n  // Nos de descarga (e eventuais origens iniciais de caminhoes)\n")
        for dump_loc in sorted(active_dump_set):
            dname = config.dump_names.get(dump_loc, f"DESCARGA_{dump_loc}")
            dmat = config.dump_material.get(dump_loc, "ESTERIL")
            b_mean, b_std = config.basculamento.get(dump_loc, (0.0, 0.0))
            t_list = trucks_at_origin.get(dump_loc, [])
            fill = "#EBF5FB" if dmat == "MINERIO" else "#FEF5E7"
            border = "#2874A6" if dmat == "MINERIO" else "#CA6F1E"
            shape = "doubleoctagon" if t_list else "octagon"
            extra_trucks = (
                f"\\nCaminhoes iniciais ({len(t_list)}): "
                + ", ".join(f"CAM_{t}" for t in t_list)
                if t_list
                else ""
            )
            label = (
                f"DESCARGA {dump_loc} ({dname})\\n"
                f"Material: {dmat}\\n"
                f"Basc.: {b_mean:.2f} ± {b_std:.2f} min"
                f"{extra_trucks}"
            )
            f.write(
                f'  node_{dump_loc} [label="{_esc(label)}", shape={shape}, '
                f'style="filled", fillcolor="{fill}", color="{border}", penwidth=1.5];\n'
            )

        f.write("\n  // Movimentacoes possiveis: vazio (MOV.VAZIO)\n")
        for orig, dst_load, mean_t, std_t in vazio_edges:
            elabel = f"Vazio: {mean_t:.2f} ± {std_t:.2f} min"
            f.write(
                f'  node_{orig} -> node_{dst_load} [label="{_esc(elabel)}", '
                f'style=dashed, color="#666666", fontcolor="#444444"];\n'
            )

        f.write("\n  // Movimentacoes possiveis: cheio (MOV.CHEIO)\n")
        for src_load, dst_dump, lmat, mean_t, std_t in cheio_edges:
            ecolor = "#1F618D" if lmat == "MINERIO" else "#B9770E"
            elabel = f"Cheio ({lmat}): {mean_t:.2f} ± {std_t:.2f} min"
            f.write(
                f'  node_{src_load} -> node_{dst_dump} [label="{_esc(elabel)}", '
                f'style=solid, penwidth=1.4, color="{ecolor}", fontcolor="{ecolor}"];\n'
            )

        f.write("}\n")


class MineSimulation:
    TRACE_HEADER = (
        "REP\tCLOCK_MIN\tEVENT\tTRUCK\tMACHINE\tLOAD_LOC\tORIGIN\tDEST\t"
        "MATERIAL\tNEXT_EVENT\tDURATION_MIN\tNEXT_CLOCK_MIN\tWAIT_MIN\t"
        "Q_LOAD_MAQ\tQ_LOAD_TOT\tQ_DUMP_LOC\tQ_DUMP_TOT\tORE_SLOTS_LOC\t"
        "ORE_PRODUCTION\tWASTE_PRODUCTION\tWASTE_ORE_RATIO\tDETAILS\n"
    )

    def __init__(
        self,
        config: MineConfig,
        waste_ore_ratio: float,
        horizon_hours: float,
        payload: float,
        seed: int,
        ore_slots: int = 1,
        trace_file: Optional[TextIO] = None,
        rep_id: int = 1,
        dynamic_allocation: bool = False,
    ) -> None:
        self.cfg = config
        self.waste_ore_ratio = max(0.0, waste_ore_ratio)
        self.horizon_min = horizon_hours * 60.0
        self.payload = payload
        self.rng = np.random.default_rng(seed)
        self.env = simpy.Environment()
        self.trace_file = trace_file
        self.rep_id = rep_id
        self.dynamic_allocation = dynamic_allocation

        self.loader_ids: List[int] = [m_id for m_id, _ in self.cfg.loader_allocations]
        self.loader_locations: List[int] = [loc for _, loc in self.cfg.loader_allocations]
        self.loader_materials: List[str] = [
            self.cfg.load_material.get(loc, "ESTERIL") for loc in self.loader_locations
        ]
        self.num_loaders: int = len(self.loader_ids)

        self.ore_loader_indices: List[int] = [
            i for i, mat in enumerate(self.loader_materials) if mat == "MINERIO"
        ]
        self.waste_loader_indices: List[int] = [
            i for i, mat in enumerate(self.loader_materials) if mat == "ESTERIL"
        ]

        self.loader_busy: List[bool] = [False] * self.num_loaders
        self.loader_queues: List[deque] = [deque() for _ in range(self.num_loaders)]
        self.loader_idle_start: List[float] = [0.0] * self.num_loaders
        self.loader_total_idle: List[float] = [0.0] * self.num_loaders

        self.ore_slots_per_dump: int = ore_slots
        self.ore_slots: Dict[int, int] = {
            d: ore_slots for d in self.cfg.ore_dumps
        }
        self.dump_queues: Dict[int, deque] = {
            d: deque() for d in self.cfg.ore_dumps
        }

        self.ore_tonnes: float = 0.0
        self.waste_tonnes: float = 0.0
        self.dispatched_ore_mass: float = 0.0
        self.dispatched_waste_mass: float = 0.0

        self.load_arrivals: int = 0
        self.total_wait_load_min: float = 0.0
        self.dump_arrivals: int = 0
        self.total_wait_dump_min: float = 0.0

        self.truck_origin: Dict[int, int] = {}
        self.truck_last_load: Dict[int, Tuple[int, int]] = {}
        # Trucks retain these commitments while traveling to a loader/dump.
        self.truck_reservations: Dict[int, Tuple[int, int]] = {}
        self.loader_reservations: List[Set[int]] = [set() for _ in range(self.num_loaders)]
        self.dump_reservations: Dict[int, Set[int]] = {
            d: set() for d in self.cfg.ore_dumps
        }
        self.fixed_allocations: Dict[int, Tuple[int, int, bool]] = {}

        self.fallback_mv = self._compute_fallback(self.cfg.mov_vazio)
        self.fallback_mch = self._compute_fallback(self.cfg.mov_cheio)
        self.fallback_carga = self._compute_fallback(self.cfg.carga)
        self.fallback_man_carga = self._compute_fallback(self.cfg.manobra_carga)
        self.fallback_basc = self._compute_fallback(self.cfg.basculamento)
        self.fallback_man_basc = self._compute_fallback(self.cfg.manobra_basc)

    def _fmt_load(self, load_loc: Optional[int]) -> str:
        if load_loc is None:
            return "-"
        name = self.cfg.load_names.get(load_loc)
        return f"{load_loc}({name})" if name else str(load_loc)

    def _fmt_dump(self, dump_loc: Optional[int]) -> str:
        if dump_loc is None:
            return "-"
        name = self.cfg.dump_names.get(dump_loc)
        return f"{dump_loc}({name})" if name else str(dump_loc)

    def _fmt_origin(self, orig_loc: Optional[int]) -> str:
        if orig_loc is None:
            return "-"
        name = (
            self.cfg.origin_names.get(orig_loc)
            or self.cfg.dump_names.get(orig_loc)
            or self.cfg.load_names.get(orig_loc)
        )
        return f"{orig_loc}({name})" if name else str(orig_loc)

    def _trace(
        self,
        event: str,
        truck_id: Optional[int] = None,
        m_idx: Optional[int] = None,
        load_loc: Optional[int] = None,
        origin: Optional[int] = None,
        dest: Optional[int] = None,
        is_waste: Optional[bool] = None,
        next_event: str = "-",
        duration: Optional[float] = None,
        wait_min: Optional[float] = None,
        details: str = "",
    ) -> None:
        if self.trace_file is None:
            return
        now = self.env.now
        truck_str = f"CAM_{truck_id}" if truck_id is not None else "-"
        maq_str = f"MAQ_{self.loader_ids[m_idx]}" if m_idx is not None else "-"
        load_str = self._fmt_load(load_loc)
        orig_str = self._fmt_origin(origin)
        dest_str = self._fmt_dump(dest)
        if is_waste is None:
            mat_str = "-"
        else:
            mat_str = "ESTERIL" if is_waste else "MINERIO"
        dur_str = f"{duration:.4f}" if duration is not None else "-"
        next_clk_str = f"{now + duration:.4f}" if duration is not None else "-"
        wait_str = f"{wait_min:.4f}" if wait_min is not None else "-"
        q_maq_str = str(len(self.loader_queues[m_idx])) if m_idx is not None else "-"
        q_tot = sum(len(q) for q in self.loader_queues)
        if dest is not None and dest in self.dump_queues:
            q_dump_loc_str = str(len(self.dump_queues[dest]))
            ore_slots_loc_str = str(self.ore_slots[dest])
        else:
            q_dump_loc_str = "-"
            ore_slots_loc_str = "-"
        q_dump_tot = sum(len(q) for q in self.dump_queues.values())
        rem_str = (
            f"{self.waste_tonnes / self.ore_tonnes:.4f}"
            if self.ore_tonnes > 0.0
            else "NaN"
        )

        self.trace_file.write(
            f"{self.rep_id}\t{now:.4f}\t{event}\t{truck_str}\t{maq_str}\t"
            f"{load_str}\t{orig_str}\t{dest_str}\t{mat_str}\t{next_event}\t"
            f"{dur_str}\t{next_clk_str}\t{wait_str}\t{q_maq_str}\t{q_tot}\t"
            f"{q_dump_loc_str}\t{q_dump_tot}\t{ore_slots_loc_str}\t"
            f"{self.ore_tonnes:.2f}\t{self.waste_tonnes:.2f}\t{rem_str}\t"
            f"{details}\n"
        )

    @staticmethod
    def _compute_fallback(table: Dict) -> Tuple[float, float]:
        if not table:
            return (0.0, 0.0)
        vals = list(table.values())
        mean_avg = float(np.mean([v[0] for v in vals]))
        std_avg = float(np.mean([v[1] for v in vals]))
        return (mean_avg, std_avg)

    def _sample_normal(self, params: Tuple[float, float]) -> float:
        mean, std = params
        if mean <= 0.0 and std <= 0.0:
            return 0.0
        val = float(self.rng.normal(mean, std))
        return max(0.0, val)

    def _get_mv_time(self, orig: int, dest_carga: int) -> float:
        params = self.cfg.mov_vazio.get((orig, dest_carga))
        if params is None:
            same_dest = [
                v for (o, c), v in self.cfg.mov_vazio.items() if c == dest_carga and o != 3
            ]
            if same_dest:
                params = (
                    float(np.mean([v[0] for v in same_dest])),
                    float(np.mean([v[1] for v in same_dest])),
                )
            else:
                params = self.fallback_mv
        return self._sample_normal(params)

    def _get_mch_time(self, orig_carga: int, dest_desc: int) -> float:
        params = self.cfg.mov_cheio.get((orig_carga, dest_desc))
        if params is None:
            same_pair_type = [
                v for (c, d), v in self.cfg.mov_cheio.items() if c == orig_carga
            ]
            if same_pair_type:
                params = (
                    float(np.mean([v[0] for v in same_pair_type])),
                    float(np.mean([v[1] for v in same_pair_type])),
                )
            else:
                params = self.fallback_mch
        return self._sample_normal(params)

    def _get_carga_time(self, carga_loc: int) -> float:
        return self._sample_normal(self.cfg.carga.get(carga_loc, self.fallback_carga))

    def _get_manobra_carga_time(self, carga_loc: int) -> float:
        return self._sample_normal(
            self.cfg.manobra_carga.get(carga_loc, self.fallback_man_carga)
        )

    def _get_basc_time(self, desc_loc: int) -> float:
        return self._sample_normal(
            self.cfg.basculamento.get(desc_loc, self.fallback_basc)
        )

    def _get_manobra_basc_time(self, desc_loc: int) -> float:
        return self._sample_normal(
            self.cfg.manobra_basc.get(desc_loc, self.fallback_man_basc)
        )

    def _decide_next_dispatch(self, current_origin: int) -> Tuple[int, int, bool]:
        has_ore_loaders = bool(self.ore_loader_indices) and bool(self.cfg.ore_dumps)
        has_waste_loaders = bool(self.waste_loader_indices) and bool(self.cfg.waste_dumps)

        if not has_waste_loaders or self.waste_ore_ratio <= 0.0:
            want_waste = False
        elif not has_ore_loaders:
            want_waste = True
        else:
            p_waste = self.waste_ore_ratio / (1.0 + self.waste_ore_ratio)
            if self.dispatched_ore_mass == 0.0 and self.dispatched_waste_mass == 0.0:
                want_waste = bool(self.rng.random() < p_waste)
            else:
                target_waste_mass = self.waste_ore_ratio * self.dispatched_ore_mass
                if self.dispatched_waste_mass < target_waste_mass:
                    want_waste = True
                elif self.dispatched_waste_mass > target_waste_mass:
                    want_waste = False
                else:
                    want_waste = bool(self.rng.random() < p_waste)

        candidate_machines = (
            self.waste_loader_indices if want_waste else self.ore_loader_indices
        )
        if not candidate_machines:
            candidate_machines = list(range(self.num_loaders))

        alternatives = self._valid_alternatives(candidate_machines)
        if self.dynamic_allocation:
            best_machine, best_dump = min(
                alternatives,
                key=lambda pair: self._estimate_mtsct(current_origin, *pair),
            )
        else:
            best_machine, best_dump = min(
                alternatives,
                key=lambda pair: (
                    sum(1 for m, _, _ in self.fixed_allocations.values() if m == pair[0]),
                    sum(1 for _, d, _ in self.fixed_allocations.values() if d == pair[1]),
                    self._estimate_mtsct(current_origin, *pair),
                ),
            )

        actual_is_waste = self.loader_materials[best_machine] == "ESTERIL"
        if actual_is_waste:
            self.dispatched_waste_mass += self.payload
        else:
            self.dispatched_ore_mass += self.payload

        return best_machine, best_dump, actual_is_waste

    def _valid_alternatives(self, machines: List[int]) -> List[Tuple[int, int]]:
        alternatives = []
        for m_idx in machines:
            load_loc = self.loader_locations[m_idx]
            material = self.loader_materials[m_idx]
            dumps = self.cfg.waste_dumps if material == "ESTERIL" else self.cfg.ore_dumps
            valid = [d for d in dumps if (load_loc, d) in self.cfg.mov_cheio]
            alternatives.extend((m_idx, d) for d in valid)
        if not alternatives:
            raise ValueError("Não há combinação compatível de máquina, material e destino.")
        return alternatives

    @staticmethod
    def _mean(table: Dict, key, fallback: Tuple[float, float]) -> float:
        return float(table.get(key, fallback)[0])

    def _estimate_mtsct(self, origin: int, m_idx: int, dump: int) -> float:
        load = self.loader_locations[m_idx]
        load_service = self._mean(self.cfg.manobra_carga, load, self.fallback_man_carga) + self._mean(self.cfg.carga, load, self.fallback_carga)
        inbound_loader = len(self.loader_reservations[m_idx])
        loader_ahead = len(self.loader_queues[m_idx]) + int(self.loader_busy[m_idx]) + inbound_loader
        wait_loader = loader_ahead * load_service
        waste = self.loader_materials[m_idx] == "ESTERIL"
        wait_dump = 0.0
        if not waste and dump in self.dump_queues:
            ahead = len(self.dump_queues[dump]) + len(self.dump_reservations.get(dump, set()))
            free = self.ore_slots.get(dump, self.ore_slots_per_dump)
            capacity = max(1, self.ore_slots_per_dump)
            dump_service = self._mean(self.cfg.manobra_basc, dump, self.fallback_man_basc) + self._mean(self.cfg.basculamento, dump, self.fallback_basc)
            wait_dump = math.ceil(max(0, ahead - free) / capacity) * dump_service
        return (
            self._mean(self.cfg.mov_vazio, (origin, load), self.fallback_mv)
            + wait_loader
            + self._mean(self.cfg.manobra_carga, load, self.fallback_man_carga)
            + self._mean(self.cfg.carga, load, self.fallback_carga)
            + self._mean(self.cfg.mov_cheio, (load, dump), self.fallback_mch)
            + wait_dump
            + self._mean(self.cfg.manobra_basc, dump, self.fallback_man_basc)
            + self._mean(self.cfg.basculamento, dump, self.fallback_basc)
        )

    def _reserve_dispatch(self, truck_id: int, m_idx: int, dump: int) -> None:
        self._release_reservation(truck_id)
        self.truck_reservations[truck_id] = (m_idx, dump)
        self.loader_reservations[m_idx].add(truck_id)
        if dump in self.dump_reservations:
            self.dump_reservations[dump].add(truck_id)

    def _release_reservation(self, truck_id: int) -> None:
        old = self.truck_reservations.pop(truck_id, None)
        if old is None:
            return
        m_idx, dump = old
        self.loader_reservations[m_idx].discard(truck_id)
        self.dump_reservations.get(dump, set()).discard(truck_id)

    def _schedule(self, delay: float, callback, *args) -> None:
        def _runner():
            if delay > 0.0:
                yield self.env.timeout(delay)
            callback(*args)

        self.env.process(_runner())

    def start_shift(self) -> None:
        loaders_desc = ", ".join(
            f"MAQ_{self.loader_ids[i]}@{self._fmt_load(self.loader_locations[i])}[{self.loader_materials[i]}]"
            for i in range(self.num_loaders)
        )
        trucks_desc = ", ".join(
            f"CAM_{tid}@{self._fmt_origin(orig)}"
            for tid, orig in self.cfg.truck_allocations
        )
        self._trace(
            event="INICIO_TURNO",
            details=(
                f"Inicio da replicacao {self.rep_id}; horizonte={self.horizon_min:.2f} min; "
                f"REM_alvo={self.waste_ore_ratio:.4f}; payload={self.payload:.2f} t; "
                f"slots_por_britador={self.ore_slots_per_dump}; "
                f"alocacao_carga=[{loaders_desc}]; alocacao_caminhao=[{trucks_desc}]"
            ),
        )
        for truck_id, init_origin in self.cfg.truck_allocations:
            m_idx, dump_loc, is_waste = self._decide_next_dispatch(init_origin)
            self.fixed_allocations[truck_id] = (m_idx, dump_loc, is_waste)
            self._reserve_dispatch(truck_id, m_idx, dump_loc)
            load_loc = self.loader_locations[m_idx]
            maq_id = self.loader_ids[m_idx]
            dt = self._get_mv_time(init_origin, load_loc)
            self.truck_origin[truck_id] = init_origin
            self._trace(
                event="DESPACHO_INICIAL",
                truck_id=truck_id,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=init_origin,
                dest=dump_loc,
                is_waste=is_waste,
                next_event="FIM_MOV_VAZIO",
                duration=dt,
                details=(
                    f"CAM_{truck_id} iniciou em {self._fmt_origin(init_origin)} e foi despachado "
                    f"para MAQ_{maq_id} em {self._fmt_load(load_loc)} "
                    f"({'ESTERIL' if is_waste else 'MINERIO'}) -> destino {self._fmt_dump(dump_loc)}; "
                    f"mov_vazio={dt:.4f} min"
                ),
            )
            self._schedule(
                dt, self.on_fim_movimento_vazio, truck_id, m_idx, dump_loc, is_waste
            )

    def on_fim_movimento_vazio(
        self, truck_id: int, m_idx: int, dump_loc: int, is_waste: bool
    ) -> None:
        load_loc = self.loader_locations[m_idx]
        maq_id = self.loader_ids[m_idx]
        origin = self.truck_origin.get(truck_id)
        self.loader_reservations[m_idx].discard(truck_id)
        self.load_arrivals += 1
        if len(self.loader_queues[m_idx]) > 0:
            self.loader_queues[m_idx].append((truck_id, dump_loc, is_waste, self.env.now))
            self._trace(
                event="FIM_MOV_VAZIO",
                truck_id=truck_id,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=origin,
                dest=dump_loc,
                is_waste=is_waste,
                next_event="FILA_CARGA",
                details=(
                    f"CAM_{truck_id} chegou em {self._fmt_load(load_loc)} (MAQ_{maq_id}) vindo de "
                    f"{self._fmt_origin(origin)}; fila pre-existente -> enfileirado na posicao "
                    f"{len(self.loader_queues[m_idx])}"
                ),
            )
        elif self.loader_busy[m_idx]:
            self.loader_queues[m_idx].append((truck_id, dump_loc, is_waste, self.env.now))
            self._trace(
                event="FIM_MOV_VAZIO",
                truck_id=truck_id,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=origin,
                dest=dump_loc,
                is_waste=is_waste,
                next_event="FILA_CARGA",
                details=(
                    f"CAM_{truck_id} chegou em {self._fmt_load(load_loc)} (MAQ_{maq_id}) vindo de "
                    f"{self._fmt_origin(origin)}; MAQ_{maq_id} ocupada -> enfileirado na posicao "
                    f"{len(self.loader_queues[m_idx])}"
                ),
            )
        else:
            idle_delta = self.env.now - self.loader_idle_start[m_idx]
            self.loader_busy[m_idx] = True
            self.loader_total_idle[m_idx] += idle_delta
            dt = self._get_manobra_carga_time(load_loc)
            self._trace(
                event="FIM_MOV_VAZIO",
                truck_id=truck_id,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=origin,
                dest=dump_loc,
                is_waste=is_waste,
                next_event="FIM_MANOBRA_CARGA",
                duration=dt,
                wait_min=0.0,
                details=(
                    f"CAM_{truck_id} chegou em {self._fmt_load(load_loc)} (MAQ_{maq_id} livre apos "
                    f"{idle_delta:.4f} min ociosa) vindo de {self._fmt_origin(origin)}; "
                    f"espera=0.0000 min; reservou MAQ_{maq_id} e iniciou manobra_carga={dt:.4f} min"
                ),
            )
            self._schedule(
                dt, self.on_fim_manobra_carga, truck_id, m_idx, dump_loc, is_waste
            )

    def on_fim_manobra_carga(
        self, truck_id: int, m_idx: int, dump_loc: int, is_waste: bool
    ) -> None:
        load_loc = self.loader_locations[m_idx]
        maq_id = self.loader_ids[m_idx]
        dt = self._get_carga_time(load_loc)
        self._trace(
            event="FIM_MANOBRA_CARGA",
            truck_id=truck_id,
            m_idx=m_idx,
            load_loc=load_loc,
            origin=load_loc,
            dest=dump_loc,
            is_waste=is_waste,
            next_event="FIM_CARREGAMENTO",
            duration=dt,
            details=(
                f"CAM_{truck_id} concluiu manobra em {self._fmt_load(load_loc)} (MAQ_{maq_id}); "
                f"iniciou carregamento={dt:.4f} min de {'ESTERIL' if is_waste else 'MINERIO'} "
                f"para destino {self._fmt_dump(dump_loc)}"
            ),
        )
        self._schedule(
            dt, self.on_fim_carregamento, truck_id, m_idx, dump_loc, is_waste
        )

    def on_fim_carregamento(
        self, truck_id: int, m_idx: int, dump_loc: int, is_waste: bool
    ) -> None:
        load_loc = self.loader_locations[m_idx]
        maq_id = self.loader_ids[m_idx]
        dt_cheio = self._get_mch_time(load_loc, dump_loc)
        self.truck_last_load[truck_id] = (m_idx, load_loc)
        self._schedule(dt_cheio, self.on_fim_mov_cheio, truck_id, dump_loc, is_waste)

        if len(self.loader_queues[m_idx]) == 0:
            self.loader_busy[m_idx] = False
            self.loader_idle_start[m_idx] = self.env.now
            self._trace(
                event="FIM_CARREGAMENTO",
                truck_id=truck_id,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=load_loc,
                dest=dump_loc,
                is_waste=is_waste,
                next_event="FIM_MOV_CHEIO",
                duration=dt_cheio,
                details=(
                    f"CAM_{truck_id} carregou {self.payload:.2f} t de "
                    f"{'ESTERIL' if is_waste else 'MINERIO'} em {self._fmt_load(load_loc)} "
                    f"(MAQ_{maq_id}); mov_cheio para {self._fmt_dump(dump_loc)} dt={dt_cheio:.4f} min; "
                    f"MAQ_{maq_id} liberada (fila vazia)"
                ),
            )
        else:
            next_truck, next_dump, next_waste, enqueue_t = self.loader_queues[
                m_idx
            ].popleft()
            wait_min = self.env.now - enqueue_t
            self.total_wait_load_min += wait_min
            dt_ma = self._get_manobra_carga_time(load_loc)
            self._trace(
                event="FIM_CARREGAMENTO",
                truck_id=truck_id,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=load_loc,
                dest=dump_loc,
                is_waste=is_waste,
                next_event="FIM_MOV_CHEIO",
                duration=dt_cheio,
                details=(
                    f"CAM_{truck_id} carregou {self.payload:.2f} t de "
                    f"{'ESTERIL' if is_waste else 'MINERIO'} em {self._fmt_load(load_loc)} "
                    f"(MAQ_{maq_id}); mov_cheio para {self._fmt_dump(dump_loc)} dt={dt_cheio:.4f} min; "
                    f"proximo da fila CAM_{next_truck} assumiu MAQ_{maq_id}"
                ),
            )
            self._trace(
                event="RETIRA_FILA_CARGA",
                truck_id=next_truck,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=self.truck_origin.get(next_truck),
                dest=next_dump,
                is_waste=next_waste,
                next_event="FIM_MANOBRA_CARGA",
                duration=dt_ma,
                wait_min=wait_min,
                details=(
                    f"CAM_{next_truck} saiu da fila da MAQ_{maq_id} ({self._fmt_load(load_loc)}) "
                    f"apos espera={wait_min:.4f} min e iniciou manobra_carga={dt_ma:.4f} min "
                    f"(destino {self._fmt_dump(next_dump)}, {'ESTERIL' if next_waste else 'MINERIO'})"
                ),
            )
            self._schedule(
                dt_ma,
                self.on_fim_manobra_carga,
                next_truck,
                m_idx,
                next_dump,
                next_waste,
            )

    def on_fim_mov_cheio(
        self, truck_id: int, dump_loc: int, is_waste: bool
    ) -> None:
        reservation = self.truck_reservations.pop(truck_id, None)
        if reservation is not None:
            self.dump_reservations.get(reservation[1], set()).discard(truck_id)
        m_idx, load_loc = self.truck_last_load.get(truck_id, (None, None))
        maq_label = f"MAQ_{self.loader_ids[m_idx]}" if m_idx is not None else "-"
        if is_waste:
            dt_basc = self._get_basc_time(dump_loc)
            self._trace(
                event="FIM_MOV_CHEIO",
                truck_id=truck_id,
                m_idx=m_idx,
                load_loc=load_loc,
                origin=load_loc,
                dest=dump_loc,
                is_waste=True,
                next_event="FIM_BASCULAMENTO",
                duration=dt_basc,
                details=(
                    f"CAM_{truck_id} (carregado em {self._fmt_load(load_loc)}/{maq_label}) chegou "
                    f"na pilha de esteril {self._fmt_dump(dump_loc)}; iniciou basculamento={dt_basc:.4f} min"
                ),
            )
            self._schedule(
                dt_basc, self.on_fim_basculamento, truck_id, dump_loc, True
            )
        else:
            self.dump_arrivals += 1
            slots = self.ore_slots.setdefault(dump_loc, self.ore_slots_per_dump)
            queue = self.dump_queues.setdefault(dump_loc, deque())
            if slots > 0:
                self.ore_slots[dump_loc] -= 1
                dt_mb = self._get_manobra_basc_time(dump_loc)
                self._trace(
                    event="FIM_MOV_CHEIO",
                    truck_id=truck_id,
                    m_idx=m_idx,
                    load_loc=load_loc,
                    origin=load_loc,
                    dest=dump_loc,
                    is_waste=False,
                    next_event="FIM_MANOBRA_BASC",
                    duration=dt_mb,
                    wait_min=0.0,
                    details=(
                        f"CAM_{truck_id} (carregado em {self._fmt_load(load_loc)}/{maq_label}) chegou "
                        f"no britador {self._fmt_dump(dump_loc)}; espera=0.0000 min; reservou slot "
                        f"(restantes={self.ore_slots[dump_loc]}) e iniciou manobra_basc={dt_mb:.4f} min"
                    ),
                )
                self._schedule(
                    dt_mb, self.on_fim_manobra_basc, truck_id, dump_loc, False
                )
            else:
                queue.append((truck_id, self.env.now))
                self._trace(
                    event="FIM_MOV_CHEIO",
                    truck_id=truck_id,
                    m_idx=m_idx,
                    load_loc=load_loc,
                    origin=load_loc,
                    dest=dump_loc,
                    is_waste=False,
                    next_event="FILA_BASC",
                    details=(
                        f"CAM_{truck_id} (carregado em {self._fmt_load(load_loc)}/{maq_label}) chegou "
                        f"no britador {self._fmt_dump(dump_loc)} sem slot disponivel -> enfileirado "
                        f"na posicao {len(queue)}"
                    ),
                )

    def on_fim_manobra_basc(
        self, truck_id: int, dump_loc: int, is_waste: bool
    ) -> None:
        m_idx, load_loc = self.truck_last_load.get(truck_id, (None, None))
        dt_b = self._get_basc_time(dump_loc)
        self._trace(
            event="FIM_MANOBRA_BASC",
            truck_id=truck_id,
            m_idx=m_idx,
            load_loc=load_loc,
            origin=load_loc,
            dest=dump_loc,
            is_waste=is_waste,
            next_event="FIM_BASCULAMENTO",
            duration=dt_b,
            details=(
                f"CAM_{truck_id} concluiu manobra_basc em {self._fmt_dump(dump_loc)}; "
                f"iniciou basculamento={dt_b:.4f} min"
            ),
        )
        self._schedule(dt_b, self.on_fim_basculamento, truck_id, dump_loc, is_waste)

    def on_fim_basculamento(
        self, truck_id: int, dump_loc: int, is_waste: bool
    ) -> None:
        prev_m_idx, prev_load_loc = self.truck_last_load.get(truck_id, (None, None))
        prev_maq_label = (
            f"MAQ_{self.loader_ids[prev_m_idx]}" if prev_m_idx is not None else "-"
        )
        dequeued_info: Optional[Tuple[int, int, float, float]] = None

        if is_waste:
            self.waste_tonnes += self.payload
        else:
            self.ore_tonnes += self.payload
            queue = self.dump_queues.setdefault(dump_loc, deque())
            if len(queue) == 0:
                self.ore_slots[dump_loc] = (
                    self.ore_slots.get(dump_loc, 0) + 1
                )
            else:
                next_truck, enqueue_t = queue.popleft()
                wait_min = self.env.now - enqueue_t
                self.total_wait_dump_min += wait_min
                dt_mb = self._get_manobra_basc_time(dump_loc)
                dequeued_info = (next_truck, dump_loc, dt_mb, wait_min)

        end_of_shift = self.env.now >= self.horizon_min - 15.0
        self._trace(
            event="FIM_BASCULAMENTO",
            truck_id=truck_id,
            m_idx=prev_m_idx,
            load_loc=prev_load_loc,
            origin=prev_load_loc,
            dest=dump_loc,
            is_waste=is_waste,
            next_event="PARADA_FIM_TURNO" if end_of_shift else "REDESPACHO",
            details=(
                f"CAM_{truck_id} basculou {self.payload:.2f} t de "
                f"{'ESTERIL' if is_waste else 'MINERIO'} em {self._fmt_dump(dump_loc)} "
                f"(origem carga={self._fmt_load(prev_load_loc)}/{prev_maq_label})"
                + (
                    f"; restam {self.horizon_min - self.env.now:.4f} min (<=15 min) -> fim de turno"
                    if end_of_shift
                    else ""
                )
            ),
        )

        if dequeued_info is not None:
            nt, nd, dt_mb, wait_min = dequeued_info
            nm, nl = self.truck_last_load.get(nt, (None, None))
            self._trace(
                event="RETIRA_FILA_BASC",
                truck_id=nt,
                m_idx=nm,
                load_loc=nl,
                origin=nl,
                dest=nd,
                is_waste=False,
                next_event="FIM_MANOBRA_BASC",
                duration=dt_mb,
                wait_min=wait_min,
                details=(
                    f"CAM_{nt} saiu da fila do britador {self._fmt_dump(nd)} apos "
                    f"espera={wait_min:.4f} min e iniciou manobra_basc={dt_mb:.4f} min"
                ),
            )
            self._schedule(dt_mb, self.on_fim_manobra_basc, nt, nd, False)

        if end_of_shift:
            return

        if self.dynamic_allocation:
            next_m_idx, next_dump_loc, next_is_waste = self._decide_next_dispatch(dump_loc)
        else:
            next_m_idx, next_dump_loc, next_is_waste = self.fixed_allocations[truck_id]
            if next_is_waste:
                self.dispatched_waste_mass += self.payload
            else:
                self.dispatched_ore_mass += self.payload
        next_load_loc = self.loader_locations[next_m_idx]
        next_maq_id = self.loader_ids[next_m_idx]
        dt_mv = self._get_mv_time(dump_loc, next_load_loc)
        self.truck_origin[truck_id] = dump_loc
        self._reserve_dispatch(truck_id, next_m_idx, next_dump_loc)

        self._trace(
            event="REDESPACHO",
            truck_id=truck_id,
            m_idx=next_m_idx,
            load_loc=next_load_loc,
            origin=dump_loc,
            dest=next_dump_loc,
            is_waste=next_is_waste,
            next_event="FIM_MOV_VAZIO",
            duration=dt_mv,
            details=(
                f"CAM_{truck_id} redespachado de {self._fmt_origin(dump_loc)} para "
                f"MAQ_{next_maq_id} em {self._fmt_load(next_load_loc)} -> "
                f"{self._fmt_dump(next_dump_loc)} ({'ESTERIL' if next_is_waste else 'MINERIO'}); "
                f"mov_vazio={dt_mv:.4f} min"
            ),
        )

        self._schedule(
            dt_mv,
            self.on_fim_movimento_vazio,
            truck_id,
            next_m_idx,
            next_dump_loc,
            next_is_waste,
        )

    def run(self) -> Dict[str, float]:
        self.start_shift()
        self.env.run(until=self.horizon_min)

        for m_idx in range(self.num_loaders):
            if not self.loader_busy[m_idx]:
                self.loader_total_idle[m_idx] += (
                    self.horizon_min - self.loader_idle_start[m_idx]
                )
            for _, _, _, enqueue_t in self.loader_queues[m_idx]:
                self.total_wait_load_min += self.horizon_min - enqueue_t

        for queue in self.dump_queues.values():
            for _, enqueue_t in queue:
                self.total_wait_dump_min += self.horizon_min - enqueue_t

        rem = (
            self.waste_tonnes / self.ore_tonnes
            if self.ore_tonnes > 0.0
            else math.nan
        )
        mean_q_load = (
            self.total_wait_load_min / self.load_arrivals
            if self.load_arrivals > 0
            else 0.0
        )
        mean_q_dump = (
            self.total_wait_dump_min / self.dump_arrivals
            if self.dump_arrivals > 0
            else 0.0
        )
        mean_total_queue = mean_q_load + mean_q_dump
        total_idle_min = sum(self.loader_total_idle)
        working_min_by_loader = [
            max(0.0, self.horizon_min - idle_min)
            for idle_min in self.loader_total_idle
        ]
        total_working_min = sum(working_min_by_loader)
        working_hours = total_working_min / 60.0
        idle_pct = (
            100.0 * total_idle_min / (self.num_loaders * self.horizon_min)
            if (self.num_loaders > 0 and self.horizon_min > 0.0)
            else 0.0
        )
        physical_utilization = (
            100.0 * total_working_min / (self.num_loaders * self.horizon_min)
            if (self.num_loaders > 0 and self.horizon_min > 0.0)
            else 0.0
        )

        metrics = {
            "ORE_PRODUCTION": self.ore_tonnes,
            "WASTE_PRODUCTION": self.waste_tonnes,
            "WASTE_ORE_RATIO": rem,
            "MEAN_QUEUE_LOADING": mean_q_load,
            "MEAN_QUEUE_DUMPING": mean_q_dump,
            "MEAN_TOTAL_QUEUE_TIME": mean_total_queue,
            "IDLE_TIME": idle_pct,
            "WORKING_HOURS": working_hours,
            "AVERAGE_PHYSICAL_UTILIZATION": physical_utilization,
        }
        self._trace(
            event="FIM_REPLICACAO",
            details=(
                f"Fim da replicacao {self.rep_id}; "
                f"ORE_PRODUCTION={self.ore_tonnes:.2f} t; "
                f"WASTE_PRODUCTION={self.waste_tonnes:.2f} t; "
                f"WASTE_ORE_RATIO={rem:.4f}; "
                f"MEAN_QUEUE_LOADING={mean_q_load:.4f} min (chegadas={self.load_arrivals}); "
                f"MEAN_QUEUE_DUMPING={mean_q_dump:.4f} min (chegadas={self.dump_arrivals}); "
                f"MEAN_TOTAL_QUEUE_TIME={mean_total_queue:.4f} min; "
                f"IDLE_TIME={idle_pct:.2f}% (ocioso_total={total_idle_min:.4f} min); "
                f"WORKING_HOURS={working_hours:.4f} h; "
                f"AVERAGE_PHYSICAL_UTILIZATION={physical_utilization:.2f}%"
            ),
        )

        return metrics


def resolve_trace_path(tracing_arg: Optional[str], output_path: str) -> Optional[str]:
    if tracing_arg is None:
        return None
    if tracing_arg == "":
        base, _ = os.path.splitext(output_path)
        return f"{base}-tracing.dat"
    if not tracing_arg.endswith(".dat"):
        return f"{tracing_arg}.dat"
    return tracing_arg


def resolve_dot_path(output_path: str) -> str:
    out_dir = os.path.dirname(output_path)
    return os.path.join(out_dir, "mine-start.dot") if out_dir else "mine-start.dot"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Simulador de eventos discretos (SimPy) de movimentação de mina."
    )
    parser.add_argument("--input", required=True, help="Arquivo de entrada da mina.")
    parser.add_argument(
        "--dinamic", action="store_true",
        help="Ativa alocação dinâmica MTSCT; sem a opção, a alocação é fixa.",
    )
    parser.add_argument(
        "--wasteoreration",
        "--wasteoreratio",
        dest="wasteoreration",
        type=float,
        required=True,
        help="Relação estéril/minério alvo (REM).",
    )
    parser.add_argument(
        "--horizon",
        type=float,
        required=True,
        help="Horizonte de simulação em horas.",
    )
    parser.add_argument(
        "--replication",
        "--replications",
        dest="replication",
        type=int,
        required=True,
        help="Número de replicações independentes.",
    )
    parser.add_argument(
        "--seed", type=int, required=True, help="Semente do gerador aleatório."
    )
    parser.add_argument(
        "--payload",
        type=float,
        required=True,
        help="Capacidade de carga (payload) por caminhão em toneladas.",
    )
    parser.add_argument(
        "--output", required=True, help="Arquivo CSV de saída com as métricas."
    )
    parser.add_argument(
        "--tracing",
        nargs="?",
        const="",
        default=None,
        help=(
            "Habilita rastreamento de eventos em arquivo .dat e gera o grafo "
            "mine-start.dot com as movimentações possíveis e alocações iniciais."
        ),
    )

    args = parser.parse_args()
    config = parse_mine_input(args.input)

    fieldnames = [
        "ORE_PRODUCTION",
        "WASTE_PRODUCTION",
        "WASTE_ORE_RATIO",
        "MEAN_QUEUE_LOADING",
        "MEAN_QUEUE_DUMPING",
        "MEAN_TOTAL_QUEUE_TIME",
        "IDLE_TIME",
        "WORKING_HOURS",
        "AVERAGE_PHYSICAL_UTILIZATION",
    ]
    trace_path = resolve_trace_path(args.tracing, args.output)
    trace_handle: Optional[TextIO] = None
    try:
        if trace_path is not None:
            dot_path = resolve_dot_path(args.output)
            write_mine_start_dot(config, dot_path)
            trace_handle = open(trace_path, "w", encoding="utf-8")
            trace_handle.write(MineSimulation.TRACE_HEADER)

        with open(args.output, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for rep in range(args.replication):
                sim = MineSimulation(
                    config=config,
                    waste_ore_ratio=args.wasteoreration,
                    horizon_hours=args.horizon,
                    payload=args.payload,
                    seed=args.seed + rep,
                    trace_file=trace_handle,
                    rep_id=rep + 1,
                    dynamic_allocation=args.dinamic,
                )
                metrics = sim.run()
                writer.writerow(metrics)
    finally:
        if trace_handle is not None:
            trace_handle.close()


if __name__ == "__main__":
    main()
