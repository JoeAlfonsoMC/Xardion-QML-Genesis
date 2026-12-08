# Xardion — QML Genesis 0.1
**Lidensoft SAPI — experimental local ledger, December 2026**

No monetary value, no sale, no public network. This is a runnable research prototype, not an audited financial product.

## Quick start
Requires Python 3.10+ and OpenSSL 3.5+ with ML-DSA-65 enabled, on Linux/macOS or Windows via WSL. No pip packages required. Tested with Python 3.13.5 and OpenSSL 3.5.5.

```sh
openssl version
python3 qml.py --export my-demo.json
python3 -m unittest -v
python3 -c "import json; from qml import Ledger; print(Ledger(json.load(open('my-demo.json'))['genesis']).genesis_id)" 
# Pin the generated genesis ID independently before replay.
python3 verify_export.py my-demo.json --genesis-id YOUR_TRUSTED_GENESIS_ID
```
Generate a fresh sample ledger locally; pin the genesis ID using an authenticated external channel. The demo generates fresh temporary keys on each run, destroys them on exit, and does not export any secrets. All four replicas are in the same Python process. The initial treasury holds 100 million indivisible test units; 1,000 are transferred to Alice, then 250 to Bob.

## Protocol specification
- Genesis: chain identifier, version, treasury address, fixed supply, four sorted unique ML-DSA-65 public keys. SHA3-512 of domain-prefixed canonical JSON identifies the genesis.
- Address: SHA3-512 of a domain-prefixed DER SubjectPublicKeyInfo (ML-DSA-65).
- Transaction: chain ID, genesis ID, sender, recipient, integer amount, strictly increasing sender nonce, public key and ML-DSA-65 signature. No fees, no minting after genesis, no fractional units. Sender must control the key and have sufficient funds. A transaction signature covers all body fields.
- Block: one transaction, height, previous hash, chain ID, genesis ID. Three of four distinct trusted validator keys must sign the entire block. A local validator refuses conflicting votes at the same height during its lifetime. A replica checks all signatures and state rules before applying changes. The block ID is SHA3-512 of the domain-prefixed block encoding.
- Serialization: Python JSON sorted keys, ASCII, no whitespace, no nonfinite values; strict schema and base64. This is a prototype convention, not a general interoperable canonical JSON standard.
- Replay: public certificates can be independently verified from a trusted genesis. Export has no private keys.

## Threat model and limitations
This is a static membership, single-process quorum-certificate demonstration, not a full BFT consensus implementation. No peer discovery, networking, leader election, view changes, crash recovery, durable vote locks, concurrency, DoS controls, key custody, or permissionless validator admission. A stopped or conflicting proposer may halt progress. With four validators, a three-vote quorum intersects another quorum in two validators; safety depends on at most one faulty validator and persistent honest non-equivocation, which is not implemented across restarts. No claim of production quantum resistance: the signature and hash primitives are post-quantum-oriented, but the system needs a full security review. OpenSSL availability and canonical DER encoding are platform requirements. Python and subprocess calls favor simplicity over performance. No real reserve backing, redemption, price or investor offer. No real funds should be used.

## Next engineering milestone
1. Persist votes and state atomically and test crash recovery.
2. Specify and implement a reviewed consensus protocol with view changes and authenticated peer transport; run on four separate local processes.
3. Add strict bounded network parsing, fuzzing, key rotation and external security review.
4. Add a read-only explorer and wallet interface for test units only.
5. Obtain appropriate licenses and legal review before any monetary deployment. Decide open-source license with project owner before granting reuse rights.

References: NIST FIPS 204 (ML-DSA), FIPS 202 (SHA-3), OpenSSL ML-DSA documentation. Public experimental prototype. No reuse license has been selected.
