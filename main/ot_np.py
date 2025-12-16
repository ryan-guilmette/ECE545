import os, hashlib

P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD1"
    "29024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245"
    "E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3D"
    "C2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D"
    "670C354E4ABC9804F1746C08CA237327FFFFFFFFFFFFFFFF", 16
)
G = 2

def H(x):
    return hashlib.sha256(x).digest()[:16]

def sender_init():
    a = int.from_bytes(os.urandom(32), "big") % P
    A = pow(G, a, P)
    return a, A

def sender_keys(a, A, B):
    k0 = H(pow(B, a, P).to_bytes(256, "big"))
    k1 = H(pow(B * pow(A, -1, P), a, P).to_bytes(256, "big"))
    return k0, k1

def receiver_make_B(bit, A):
    b = int.from_bytes(os.urandom(32), "big") % P
    gb = pow(G, b, P)
    return (gb if bit == 0 else (A * gb) % P), b

def receiver_key(A, b):
    return H(pow(A, b, P).to_bytes(256, "big"))
