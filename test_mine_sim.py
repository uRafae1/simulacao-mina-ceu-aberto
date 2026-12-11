import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("mine_sim", ROOT / "mine-sim.py")
mine_sim = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mine_sim
SPEC.loader.exec_module(mine_sim)


class AllocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = mine_sim.parse_mine_input(str(ROOT / "config-mina.dat"))

    def simulation(self, dynamic=False):
        return mine_sim.MineSimulation(
            self.config, 1.5, 0.15, 240, 12345, dynamic_allocation=dynamic
        )

    def test_fixed_allocation_remains_constant(self):
        sim = self.simulation()
        sim.start_shift()
        initial = dict(sim.fixed_allocations)
        for truck, (machine, dump, waste) in initial.items():
            self.assertIn(truck, sim.truck_reservations)
            if sim.loader_materials[machine] == "ESTERIL":
                self.assertTrue(waste)
                self.assertIn(dump, self.config.waste_dumps)
            else:
                self.assertFalse(waste)
                self.assertIn(dump, self.config.ore_dumps)
        sim.env.run(until=sim.horizon_min)
        self.assertEqual(initial, sim.fixed_allocations)

    def test_estimate_uses_means_and_commitments(self):
        sim = self.simulation(dynamic=True)
        machine = sim.ore_loader_indices[0]
        load = sim.loader_locations[machine]
        dump = next(d for d in self.config.ore_dumps if (load, d) in self.config.mov_cheio)
        origin = self.config.local_origem[0]
        base = sim._estimate_mtsct(origin, machine, dump)
        sim._reserve_dispatch(999, machine, dump)
        committed = sim._estimate_mtsct(origin, machine, dump)
        self.assertGreaterEqual(committed, base)
        self.assertGreaterEqual(len(sim.loader_reservations[machine]), 1)

    def test_dynamic_dispatch_selects_lowest_mtsct_alternative(self):
        sim = self.simulation(dynamic=True)
        sim.waste_ore_ratio = 0.0
        origin = self.config.local_origem[0]
        candidates = sim._valid_alternatives(sim.ore_loader_indices)
        expected = min(candidates, key=lambda pair: sim._estimate_mtsct(origin, *pair))
        selected = sim._decide_next_dispatch(origin)
        self.assertEqual(selected[:2], expected)

    def test_reservations_release_at_arrival_and_redispatch(self):
        sim = self.simulation(dynamic=True)
        sim.start_shift()
        truck = next(
            truck for truck, (_, _, waste) in sim.fixed_allocations.items() if not waste
        )
        machine, dump = sim.truck_reservations[truck]
        sim.on_fim_movimento_vazio(truck, machine, dump, False)
        sim.truck_last_load[truck] = (machine, sim.loader_locations[machine])
        self.assertIn(truck, sim.dump_reservations.get(dump, set()))
        sim.on_fim_mov_cheio(truck, dump, False)
        self.assertNotIn(truck, sim.truck_reservations)
        self.assertNotIn(truck, sim.loader_reservations[machine])
        self.assertNotIn(truck, sim.dump_reservations.get(dump, set()))

    def test_incompatible_combinations_are_excluded(self):
        sim = self.simulation(dynamic=True)
        for machine in sim.ore_loader_indices:
            load = sim.loader_locations[machine]
            for candidate, dump in sim._valid_alternatives([machine]):
                self.assertEqual(candidate, machine)
                self.assertEqual(self.config.dump_material[dump], "MINERIO")
                self.assertIn((load, dump), self.config.mov_cheio)

    def test_cli_accepts_exact_dynamic_flag(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "mine-sim.py"), "--help"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("--dinamic", result.stdout)


if __name__ == "__main__":
    unittest.main()
