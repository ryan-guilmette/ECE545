from dataclasses import dataclass
from typing import List

@dataclass
class Gate:
    in_wires: List[int]
    out_wires: List[int]
    op: str

@dataclass
class BristolCircuit:
    n_wires: int
    n_gates: int
    n_inputs_a: int
    n_inputs_b: int
    n_outputs: int
    gates: List[Gate]
    output_wires: List[int]

def load_bristol(path: str) -> BristolCircuit:
    with open(path, "r") as f:
        lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]

    n_gates, n_wires = map(int, lines[0].split())
    n_inputs_a, n_inputs_b, n_outputs = map(int, lines[1].split())

    gates = []
    idx = 2
    for _ in range(n_gates):
        parts = lines[idx].split()
        idx += 1
        nin = int(parts[0])
        nout = int(parts[1])
        ins = list(map(int, parts[2:2+nin]))
        outs = list(map(int, parts[2+nin:2+nin+nout]))
        op = parts[-1].upper()
        gates.append(Gate(ins, outs, op))

    output_wires = list(range(n_wires - n_outputs, n_wires))
    return BristolCircuit(n_wires, n_gates, n_inputs_a, n_inputs_b, n_outputs, gates, output_wires)
