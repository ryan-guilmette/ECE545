import os, hashlib
from typing import Dict, List, Tuple

LABEL_LEN = 16

def _xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))

def _H(*parts: bytes, out_len: int = LABEL_LEN) -> bytes:
    h = hashlib.sha256()
    for p in parts:
        h.update(p)
    return h.digest()[:out_len]

def _label_with_perm_bit(perm_bit: int) -> bytes:
    lab = bytearray(os.urandom(LABEL_LEN))
    lab[-1] = (lab[-1] & 0xFE) | (perm_bit & 1)
    return bytes(lab)

def garble(circuit) -> Dict:
    wire_labels: List[Tuple[bytes, bytes]] = []
    for _ in range(circuit.n_wires):
        L0 = _label_with_perm_bit(0)
        L1 = _label_with_perm_bit(1)
        wire_labels.append((L0, L1))

    gates_out = []
    gate_id = 0

    for g in circuit.gates:
        gate_id += 1
        op = g.op.upper()

        if op in ("INV", "NOT"):
            inw = g.in_wires[0]
            outw = g.out_wires[0]
            Lin0, Lin1 = wire_labels[inw]
            Lout0, Lout1 = wire_labels[outw]

            table = [b"", b""]
            for a in (0, 1):
                in_lab = Lin0 if a == 0 else Lin1
                idx = in_lab[-1] & 1
                out_bit = 1 - a
                out_lab = Lout0 if out_bit == 0 else Lout1
                key = _H(in_lab, gate_id.to_bytes(4, "big"), b"NOT")
                table[idx] = _xor(out_lab, key)

            gates_out.append({
                "nin": 1,
                "op": "NOT",
                "in_wires": [inw],
                "out_wire": outw,
                "table": [x.hex() for x in table],
            })
            continue

        if op not in ("AND", "XOR", "OR"): 
            raise ValueError(f"Unsupported gate op in this demo: {op}")

        in0, in1 = g.in_wires
        outw = g.out_wires[0]
        L00, L01 = wire_labels[in0]
        L10, L11 = wire_labels[in1]
        Lout0, Lout1 = wire_labels[outw]

        table = [b""] * 4
        for a in (0, 1):
            for b in (0, 1):
                in_lab_a = L00 if a == 0 else L01
                in_lab_b = L10 if b == 0 else L11
                ia = in_lab_a[-1] & 1
                ib = in_lab_b[-1] & 1
                idx = (ia << 1) | ib

                if op == "AND":
                    out_bit = a & b
                elif op == "XOR":
                    out_bit = a ^ b
                elif op == "OR":
                    out_bit = a | b
                else:
                    raise ValueError(op)

                out_lab = Lout0 if out_bit == 0 else Lout1
                key = _H(in_lab_a, in_lab_b, gate_id.to_bytes(4, "big"), op.encode("utf-8"))
                table[idx] = _xor(out_lab, key)

        gates_out.append({
            "nin": 2,
            "op": op,
            "in_wires": [in0, in1],
            "out_wire": outw,
            "table": [x.hex() for x in table],
        })

    output_decode = {}
    for ow in circuit.output_wires:
        out0, out1 = wire_labels[ow]
        output_decode[str(ow)] = {"0": out0.hex(), "1": out1.hex()}

    return {
        "n_wires": circuit.n_wires,
        "n_inputs_a": circuit.n_inputs_a,
        "n_inputs_b": circuit.n_inputs_b,
        "output_wires": circuit.output_wires,
        "gates": gates_out,
        "wire_labels": [(a.hex(), b.hex()) for (a, b) in wire_labels],
        "output_decode": output_decode,
    }

def evaluate(gc: Dict, a_labels: List[bytes], b_labels: List[bytes]) -> List[bytes]:
    n_wires = gc["n_wires"]
    n_inputs_a = gc["n_inputs_a"]
    n_inputs_b = gc["n_inputs_b"]
    out_wires = gc["output_wires"]

    wire_val: List[bytes] = [b""] * n_wires

    for i in range(n_inputs_a):
        wire_val[i] = a_labels[i]

    base = n_inputs_a
    for i in range(n_inputs_b):
        wire_val[base + i] = b_labels[i]

    gate_id = 0
    for g in gc["gates"]:
        gate_id += 1
        op = g["op"]
        table = [bytes.fromhex(x) for x in g["table"]]
        outw = g["out_wire"]

        if g["nin"] == 1:
            inw = g["in_wires"][0]
            in_lab = wire_val[inw]
            idx = in_lab[-1] & 1
            key = _H(in_lab, gate_id.to_bytes(4, "big"), b"NOT")
            wire_val[outw] = _xor(table[idx], key)
        else:
            in0, in1 = g["in_wires"]
            la = wire_val[in0]
            lb = wire_val[in1]
            idx = ((la[-1] & 1) << 1) | (lb[-1] & 1)
            key = _H(la, lb, gate_id.to_bytes(4, "big"), op.encode("utf-8"))
            wire_val[outw] = _xor(table[idx], key)

    return [wire_val[w] for w in out_wires]
