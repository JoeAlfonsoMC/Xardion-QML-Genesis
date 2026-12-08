"""QML Genesis 0.1: local, non-monetary replicated ledger experiment."""
import base64
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

CHAIN = 'qml-genesis-local-v1'
SUPPLY = 100_000_000  # indivisible experimental units
QUORUM = 3
KEY_PREFIX = bytes.fromhex('308207b2300b0609608648016503040312038207a100')


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')


def digest(data):
    return hashlib.sha3_512(data).hexdigest()


def b64(data):
    return base64.b64encode(data).decode('ascii')


def decode(s):
    if not isinstance(s, str):
        raise ValueError('expected base64 text')
    data = base64.b64decode(s, validate=True)
    if b64(data) != s:
        raise ValueError('noncanonical base64')
    return data


def run(*args):
    return subprocess.run(['openssl', *map(str, args)], capture_output=True, check=True, timeout=10).stdout


def public_bytes(key):
    raw = decode(key)
    if len(raw) != 1974 or not raw.startswith(KEY_PREFIX):
        raise ValueError('expected ML-DSA-65 canonical SPKI')
    return raw


def address(key):
    return digest(b'QML:address:v1\0' + public_bytes(key))


def valid_address(a):
    return isinstance(a, str) and len(a) == 128 and all(c in '0123456789abcdef' for c in a)


class Key:
    """Ephemeral demo key; never exported in the demo or ledger."""
    def __init__(self):
        self._dir = tempfile.TemporaryDirectory()
        self.path = Path(self._dir.name) / 'key.pem'
        run('genpkey', '-algorithm', 'ML-DSA-65', '-out', self.path)
        self.public = b64(run('pkey', '-in', self.path, '-pubout', '-outform', 'DER'))
        self.address = address(self.public)

    def sign(self, message):
        with tempfile.TemporaryDirectory() as d:
            m = Path(d) / 'message'; m.write_bytes(message)
            return b64(run('pkeyutl', '-sign', '-rawin', '-inkey', self.path, '-in', m))

    def close(self):
        self._dir.cleanup()


def verify(public, message, signature):
    try:
        raw = public_bytes(public); sig = decode(signature)
        if len(sig) != 3309:
            return False
        with tempfile.TemporaryDirectory() as d:
            p, m, s = (Path(d) / x for x in ('pub.der', 'msg', 'sig'))
            p.write_bytes(raw); m.write_bytes(message); s.write_bytes(sig)
            run('pkeyutl', '-verify', '-rawin', '-pubin', '-keyform', 'DER', '-inkey', p, '-in', m, '-sigfile', s)
        return True
    except (ValueError, TypeError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False


def tx_message(body):
    return b'QML:tx:v1\0' + encode(body)


def transaction(key, recipient, amount, nonce, genesis_id):
    body = dict(chain=CHAIN, genesis=genesis_id, sender=key.address, recipient=recipient,
                amount=amount, nonce=nonce, public_key=key.public)
    return dict(body=body, signature=key.sign(tx_message(body)))


def genesis(treasury, validators):
    return dict(chain=CHAIN, version=1, supply=SUPPLY, treasury=treasury,
                validators=sorted(k.public for k in validators))


def block_message(block):
    return b'QML:block:v1\0' + encode(block)


class Ledger:
    def __init__(self, config):
        # A trusted genesis is required; each replica pins the same config hash.
        config = json.loads(encode(config))
        if set(config) != {'chain','version','supply','treasury','validators'} or config['chain'] != CHAIN or config['version'] != 1 or config['supply'] != SUPPLY or not valid_address(config['treasury']):
            raise ValueError('invalid genesis')
        vals = config['validators']
        if len(vals) != 4 or len(set(vals)) != 4 or vals != sorted(vals):
            raise ValueError('expected four unique sorted validators')
        for v in vals: public_bytes(v)
        self.config = config
        self.genesis_id = digest(b'QML:genesis:v1\0' + encode(config))
        self.tip = self.genesis_id
        self.height = 0
        self.balances = {config['treasury']: SUPPLY}
        self.nonces = {}
        self.history = []

    def check_tx(self, tx):
        if not isinstance(tx, dict) or set(tx) != {'body','signature'}:
            raise ValueError('invalid transaction envelope')
        b = tx['body']
        if not isinstance(b, dict) or set(b) != {'chain','genesis','sender','recipient','amount','nonce','public_key'}:
            raise ValueError('invalid transaction fields')
        if b['chain'] != CHAIN or b['genesis'] != self.genesis_id:
            raise ValueError('wrong network')
        sender, recipient, amount, nonce = (b[x] for x in ('sender','recipient','amount','nonce'))
        if not valid_address(sender) or not valid_address(recipient) or sender == recipient:
            raise ValueError('invalid addresses')
        if type(amount) is not int or not 0 < amount <= SUPPLY or type(nonce) is not int or not 1 <= nonce <= 2**63-1:
            raise ValueError('invalid amount or nonce')
        if sender != address(b['public_key']) or not verify(b['public_key'], tx_message(b), tx['signature']):
            raise ValueError('invalid sender signature')
        if nonce != self.nonces.get(sender, 0) + 1:
            raise ValueError('invalid nonce / replay')
        if self.balances.get(sender, 0) < amount:
            raise ValueError('insufficient funds')
        return sender, recipient, amount, nonce

    def propose(self, tx):
        self.check_tx(tx)
        return dict(chain=CHAIN, genesis=self.genesis_id, height=self.height+1, previous=self.tip, transaction=tx)

    def check_block(self, block):
        if not isinstance(block, dict) or set(block) != {'chain','genesis','height','previous','transaction'}:
            raise ValueError('invalid block fields')
        if block['chain'] != CHAIN or block['genesis'] != self.genesis_id or type(block['height']) is not int or block['height'] != self.height+1 or block['previous'] != self.tip:
            raise ValueError('block does not extend current tip')
        return self.check_tx(block['transaction'])

    def commit(self, certificate):
        # No mutation until all transaction and quorum checks have succeeded.
        certificate = json.loads(encode(certificate))
        if set(certificate) != {'block','votes'}:
            raise ValueError('invalid certificate')
        block, votes = certificate['block'], certificate['votes']
        sender, recipient, amount, nonce = self.check_block(block)
        if not isinstance(votes, dict) or not QUORUM <= len(votes) <= 4:
            raise ValueError('insufficient quorum')
        for public, sig in votes.items():
            if public not in self.config['validators'] or not verify(public, block_message(block), sig):
                raise ValueError('invalid validator vote')
        self.balances[sender] -= amount
        self.balances[recipient] = self.balances.get(recipient, 0) + amount
        self.nonces[sender] = nonce
        self.height = block['height']; self.tip = digest(block_message(block))
        self.history.append(certificate)
        assert sum(self.balances.values()) == SUPPLY


class Validator:
    def __init__(self, key, config):
        if key.public not in config['validators']:
            raise ValueError('not a validator')
        self.key = key; self.ledger = Ledger(config); self.voted = {}

    def vote(self, block):
        self.ledger.check_block(block)
        h = block['height']; message = block_message(block); fingerprint = digest(message)
        if h in self.voted and self.voted[h] != fingerprint:
            raise ValueError('refusing conflicting vote at same height')
        self.voted[h] = fingerprint
        return self.key.sign(message)


def certify(block, validators):
    return dict(block=block, votes={v.key.public: v.vote(block) for v in validators})


def demo():
    keys = [Key() for _ in range(7)]
    try:
        treasury, alice, bob, *vk = keys
        cfg = genesis(treasury.address, vk)
        replicas = [Validator(k, cfg) for k in vk]
        for sender, receiver, amount in [(treasury, alice, 1000), (alice, bob, 250)]:
            ledger = replicas[0].ledger
            tx = transaction(sender, receiver.address, amount, ledger.nonces.get(sender.address,0)+1, ledger.genesis_id)
            block = ledger.propose(tx)
            cert = certify(block, replicas[:3])  # fourth validator abstains
            for v in replicas: v.ledger.commit(cert)
        ledger = replicas[0].ledger
        assert all(v.ledger.tip == ledger.tip and v.ledger.balances == ledger.balances for v in replicas)
        print(json.dumps({'network':CHAIN,'monetary_value_usd':0,'signature':'ML-DSA-65','height':ledger.height,'replicas_agree':True,'votes_per_block':3,'balances':{'treasury':ledger.balances[treasury.address],'alice':ledger.balances[alice.address],'bob':ledger.balances[bob.address]},'total_supply':sum(ledger.balances.values()),'tip':ledger.tip}, indent=2))
        return {'genesis':cfg,'certificates':ledger.history}
    finally:
        for k in keys: k.close()


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--export', type=Path, help='write public genesis and certificate history (no private keys)')
    args = p.parse_args(); result = demo()
    if args.export: args.export.write_bytes(encode(result)+b'\n')
