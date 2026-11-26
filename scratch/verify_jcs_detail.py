# [DEPRECATED HISTORICAL SCRIPT — Retained for historical provenance only; see scratch/verify_phase00_7.py]
# Updated in Phase 00.9 (IA-08-01) so Vector 1 retains U+FFFF (18 bytes) and matches NFR-SEC-004.
import hashlib

print("[DEPRECATED HISTORICAL SCRIPT] Use scratch/verify_phase00_7.py for active verification.")

def analyze_vector(name, canonical_str):
    raw_bytes = canonical_str.encode("utf-8")
    hex_str = raw_bytes.hex()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    print(f"=== {name} ===")
    print(f"Canonical string : {ascii(canonical_str)}")
    print(f"Byte length      : {len(raw_bytes)}")
    print(f"Hex bytes        : {hex_str}")
    print(f"SHA-256 digest   : {sha256}")
    return raw_bytes, hex_str, sha256

v1 = analyze_vector("Vector 1", '{"😀":1,"\uffff":2}')
v2 = analyze_vector("Vector 2", '{"exp":1e+21,"float":1,"large":100000000000000000000,"neg_zero":0}')
v3 = analyze_vector("Vector 3", '{"a":true,"m":null,"z":[1,2]}')
v4 = analyze_vector("Vector 4", '{"url":"https://serviq.io/api/v1"}')
