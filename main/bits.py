def int_to_bits(x: int, nbits: int):
    return [(x >> i) & 1 for i in range(nbits)]
