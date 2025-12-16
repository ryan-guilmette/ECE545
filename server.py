import socket, json, csv
from main.bristol_circuit import load_bristol
from main.bits import int_to_bits
from main.ot_np import sender_init, sender_keys
from main.yao import garble

HOST = "127.0.0.1"
PORT = 9999

STATE_ABBREV = {
    "AL":"Alabama","AK":"Alaska","AZ":"Arizona","AR":"Arkansas","CA":"California","CO":"Colorado","CT":"Connecticut",
    "DE":"Delaware","DC":"District of Columbia","FL":"Florida","GA":"Georgia","HI":"Hawaii","ID":"Idaho","IL":"Illinois",
    "IN":"Indiana","IA":"Iowa","KS":"Kansas","KY":"Kentucky","LA":"Louisiana","ME":"Maine","MD":"Maryland","MA":"Massachusetts",
    "MI":"Michigan","MN":"Minnesota","MS":"Mississippi","MO":"Missouri","MT":"Montana","NE":"Nebraska","NV":"Nevada",
    "NH":"New Hampshire","NJ":"New Jersey","NM":"New Mexico","NY":"New York","NC":"North Carolina","ND":"North Dakota",
    "OH":"Ohio","OK":"Oklahoma","OR":"Oregon","PA":"Pennsylvania","RI":"Rhode Island","SC":"South Carolina","SD":"South Dakota",
    "TN":"Tennessee","TX":"Texas","UT":"Utah","VT":"Vermont","VA":"Virginia","WA":"Washington","WV":"West Virginia",
    "WI":"Wisconsin","WY":"Wyoming"
}

def normalize_state(s: str) -> str:
    s = (s or "").strip()
    if not s:
        return s
    up = s.upper()
    if up in STATE_ABBREV:
        return STATE_ABBREV[up]
    return s

def send_json(conn, obj):
    conn.sendall((json.dumps(obj) + "\n").encode("utf-8"))

def recv_json(conn):
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = conn.recv(65536)
        if not chunk:
            raise ConnectionError("Client disconnected")
        buf += chunk
    return json.loads(buf.decode("utf-8"))

def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))

def load_threshold_from_csv(state: str, path: str) -> int:
    state = normalize_state(state)

    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []

        if "NAME" in cols and "S1901_C01_012E" in cols:
            target = state.strip().lower()
            for row in reader:
                name = (row.get("NAME") or "").strip().lower()
                if name == target:
                    raw = (row.get("S1901_C01_012E") or "").replace(",", "").strip()
                    if not raw:
                        raise ValueError(f"Missing S1901_C01_012E for {state}")
                    return int(raw)
            raise ValueError(f"State not found in CSV: {state}")

        if "Label (Grouping)" in cols and any("United States!!Households!!Estimate" in c for c in cols):
            estimate_col = None
            if "United States!!Households!!Estimate" in cols:
                estimate_col = "United States!!Households!!Estimate"
            else:
                for c in cols:
                    if c.startswith("United States!!Households!!Estimate"):
                        estimate_col = c
                        break

            if estimate_col is None:
                raise ValueError("Could not find US household estimate column")

            for row in reader:
                label = (row.get("Label (Grouping)") or "").strip()
                if label.startswith("Median income"):
                    raw = (row.get(estimate_col) or "").replace(",", "").strip()
                    return int(raw)
            raise ValueError("Median income row not found (US-only)")

        if "Label (Grouping)" in cols and any(c.endswith("!!Households!!Estimate") for c in cols):
            target_col = f"{state}!!Households!!Estimate"
            if target_col not in cols:
                raise ValueError(f"Could not find state column '{target_col}'. Example cols: {cols[:8]} ...")

            for row in reader:
                label = (row.get("Label (Grouping)") or "").strip()
                if label.startswith("Median income"):
                    raw = (row.get(target_col) or "").replace(",", "").strip()
                    if not raw:
                        raise ValueError(f"Median income cell empty for state={state}")
                    return int(raw)

            raise ValueError("Median income row not found (wide table)")

        raise ValueError(f"Unrecognized CSV format. Columns={cols}")


def main():
    circuit = load_bristol("circuits/gt32.bristol")

    gc = garble(circuit)
    wire_labels = [(bytes.fromhex(a), bytes.fromhex(b)) for (a, b) in gc["wire_labels"]]

    out_wire = gc["output_wires"][0]
    out0 = bytes.fromhex(gc["output_decode"][str(out_wire)]["0"])
    out1 = bytes.fromhex(gc["output_decode"][str(out_wire)]["1"])

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen(1)
        print(f"Server listening on {HOST}:{PORT}")

        conn, _ = s.accept()
        with conn:
            hello = recv_json(conn)
            if hello.get("type") != "hello":
                raise ValueError("Expected hello message")
            state = hello.get("state", "").strip() or "Massachusetts"

            median = load_threshold_from_csv(state, path="data/medianIncomeData.csv")
            print(f"Using state={normalize_state(state)}, median={median}")

            A_bits = int_to_bits(median, 32)

            server_A_labels = []
            for i, bit in enumerate(A_bits):
                L0, L1 = wire_labels[i]
                server_A_labels.append((L0 if bit == 0 else L1).hex())

            ot_secret_a, OT_A = sender_init()

            send_json(conn, {
                "type": "init",
                "ot_A": str(OT_A),
                "gc": {
                    "n_wires": gc["n_wires"],
                    "n_inputs_a": gc["n_inputs_a"],
                    "n_inputs_b": gc["n_inputs_b"],
                    "output_wires": gc["output_wires"],
                    "gates": gc["gates"],
                },
                "server_A_labels": server_A_labels,
                "output_labels": {"0": out0.hex(), "1": out1.hex()},
            })

            for i in range(32):
                msg = recv_json(conn)
                if msg.get("type") != "ot_B":
                    raise ValueError("Expected ot_B message")
                B = int(msg["B"])

                k0, k1 = sender_keys(ot_secret_a, OT_A, B)

                L0, L1 = wire_labels[32 + i]
                c0 = xor_bytes(L0, k0).hex()
                c1 = xor_bytes(L1, k1).hex()

                send_json(conn, {"type": "ot_payload", "c0": c0, "c1": c1})

            res = recv_json(conn)
            if res.get("type") == "result":
                print("Client result:", res["text"])
            else:
                print("Unexpected final message:", res)

if __name__ == "__main__":
    main()
