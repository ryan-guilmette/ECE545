import socket, json
from main.bits import int_to_bits
from main.ot_np import receiver_make_B, receiver_key
from main.yao import evaluate

HOST = "127.0.0.1"
PORT = 9999

def send_json(sock, obj):
    sock.sendall((json.dumps(obj) + "\n").encode("utf-8"))

def recv_json(sock):
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = sock.recv(65536)
        if not chunk:
            raise ConnectionError("Server disconnected")
        buf += chunk
    return json.loads(buf.decode("utf-8"))

def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))

def main():
    state = input("Enter state (e.g., MA or Massachusetts): ").strip()
    salary = int(input("Enter salary: ").strip())
    B_bits = int_to_bits(salary, 32)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.connect((HOST, PORT))

        send_json(sock, {"type": "hello", "state": state})

        init = recv_json(sock)
        if init.get("type") != "init":
            raise ValueError("Did not receive init packet")

        OT_A = int(init["ot_A"])
        gc = init["gc"]

        server_A_labels = [bytes.fromhex(x) for x in init["server_A_labels"]]
        out0 = bytes.fromhex(init["output_labels"]["0"])
        out1 = bytes.fromhex(init["output_labels"]["1"])

        client_B_labels = []
        for bit in B_bits:
            B, b = receiver_make_B(bit, OT_A)
            send_json(sock, {"type": "ot_B", "B": str(B)})

            payload = recv_json(sock)
            if payload.get("type") != "ot_payload":
                raise ValueError("Expected ot_payload")

            c0 = bytes.fromhex(payload["c0"])
            c1 = bytes.fromhex(payload["c1"])
            k = receiver_key(OT_A, b)

            chosen = xor_bytes(c0, k) if bit == 0 else xor_bytes(c1, k)
            client_B_labels.append(chosen)

        out_labels = evaluate(gc, server_A_labels, client_B_labels)
        out_lab = out_labels[0]

        # A < B comparator, A=median, B=salary:
        if out_lab == out1:
            text = "salary > median"
        elif out_lab == out0:
            text = "salary <= median"
        else:
            raise RuntimeError("Output label did not match decode labels")

        print("Result:", text)
        send_json(sock, {"type": "result", "text": text})

if __name__ == "__main__":
    main()
