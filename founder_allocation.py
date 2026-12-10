"""Create a one-shot, non-monetary 50% founder allocation snapshot."""
import argparse
import json
from pathlib import Path
from qml import Key, Ledger, Validator, address, genesis, transaction, certify, encode, SUPPLY, valid_address

def allocate(recipient):
    if not valid_address(recipient):
        raise ValueError("Expected a native XARDION address")
    keys = []
    try:
        for _ in range(5):
            keys.append(Key())
        treasury, *validators = keys
        cfg = genesis(treasury.address, validators)
        nodes = [Validator(k, cfg) for k in validators]
        ledger = nodes[0].ledger
        tx = transaction(treasury, recipient, SUPPLY // 2, 1, ledger.genesis_id)
        cert = certify(ledger.propose(tx), nodes[:3])
        for node in nodes:
            node.ledger.commit(cert)
        replay = Ledger(cfg)
        replay.commit(cert)
        if replay.balances.get(recipient) != SUPPLY // 2 or sum(replay.balances.values()) != SUPPLY:
            raise RuntimeError("Allocation verification failed")
        if any(n.ledger.tip != replay.tip or n.ledger.balances != replay.balances for n in nodes):
            raise RuntimeError("Replicas disagree")
        return {"genesis":cfg, "certificates":[cert]}, {"genesis_id":replay.genesis_id, "founder":recipient, "founder_test_units":replay.balances[recipient], "treasury_test_units":replay.balances[treasury.address], "total_supply":SUPPLY, "monetary_value_usd":0, "snapshot_only":True}
    finally:
        for key in keys:
            key.close()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wallet", type=Path, required=True, help="Public JSON descriptor only")
    p.add_argument("--export", type=Path, required=True)
    a = p.parse_args()
    if a.wallet.stat().st_size > 8192:
        raise SystemExit("Public descriptor too large")
    info = json.loads(a.wallet.read_text())
    if info.get("algorithm") != "ML-DSA-65" or address(info["public_key"]) != info["address"]:
        raise SystemExit("Invalid public descriptor")
    data, summary = allocate(info["address"])
    with a.export.open("xb") as out:
        out.write(encode(data)+b"\n")
    print(json.dumps(summary, indent=2))
    print("Snapshot only: treasury and validator keys are discarded; no subsequent transfers are possible on this snapshot.")

if __name__ == "__main__":
    main()
