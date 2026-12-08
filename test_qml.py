import copy
import unittest
from qml import Key, Ledger, Validator, genesis, transaction, certify, SUPPLY, block_message

class TestGenesis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = [Key() for _ in range(8)]
        cls.treasury, cls.alice, cls.bob, *rest = cls.keys
        cls.vkeys, cls.outsider = rest[:4], rest[4]
        cls.cfg = genesis(cls.treasury.address, cls.vkeys)

    @classmethod
    def tearDownClass(cls):
        for key in cls.keys: key.close()

    def setUp(self):
        self.nodes = [Validator(k, self.cfg) for k in self.vkeys]
        self.l = self.nodes[0].ledger

    def tx(self, amount=1000, nonce=1, sender=None, recipient=None):
        return transaction(sender or self.treasury, (recipient or self.alice).address, amount, nonce, self.l.genesis_id)

    def block(self): return self.l.propose(self.tx())
    def commit(self):
        cert = certify(self.block(), self.nodes[:3])
        for n in self.nodes: n.ledger.commit(cert)
        return cert

    def test_replica_agreement_and_supply(self):
        self.commit()
        self.assertEqual(self.l.balances[self.alice.address],1000)
        for n in self.nodes:
            self.assertEqual(n.ledger.tip,self.l.tip)
            self.assertEqual(n.ledger.balances,self.l.balances)
            self.assertEqual(sum(n.ledger.balances.values()),SUPPLY)

    def test_replayed_transaction(self):
        self.commit()
        with self.assertRaisesRegex(ValueError,'nonce'): self.l.propose(self.tx())

    def test_replayed_block(self):
        cert=self.commit()
        with self.assertRaises(ValueError): self.l.commit(cert)

    def test_insufficient_funds(self):
        with self.assertRaisesRegex(ValueError,'insufficient'): self.l.propose(self.tx(sender=self.alice,recipient=self.bob))

    def test_tampered_amount(self):
        tx=self.tx(); tx['body']['amount']=5000
        with self.assertRaisesRegex(ValueError,'signature'): self.l.propose(tx)

    def test_negative_zero_boolean_amount(self):
        for a in [-1,0,True]:
            with self.subTest(a=a), self.assertRaises(ValueError): self.l.propose(self.tx(amount=a))

    def test_nonce_gap(self):
        with self.assertRaisesRegex(ValueError,'nonce'): self.l.propose(self.tx(nonce=2))

    def test_quorum_failure(self):
        cert=certify(self.block(),self.nodes[:2]); before=copy.deepcopy(self.l.balances)
        with self.assertRaisesRegex(ValueError,'quorum'): self.l.commit(cert)
        self.assertEqual(self.l.balances,before); self.assertEqual(self.l.height,0)

    def test_untrusted_validator(self):
        cert=certify(self.block(),self.nodes[:2]); cert['votes'][self.outsider.public]=self.outsider.sign(block_message(cert['block']))
        with self.assertRaisesRegex(ValueError,'validator'): self.l.commit(cert)

    def test_invalid_vote(self):
        cert=certify(self.block(),self.nodes[:3]); cert['votes'][self.vkeys[0].public]=self.treasury.sign(block_message(cert['block']))
        with self.assertRaisesRegex(ValueError,'validator'): self.l.commit(cert)

    def test_conflicting_vote(self):
        self.nodes[0].vote(self.block())
        other=self.l.propose(self.tx(amount=500))
        with self.assertRaisesRegex(ValueError,'conflicting'): self.nodes[0].vote(other)

    def test_cross_genesis_replay(self):
        other=Ledger(genesis(self.bob.address,self.vkeys))
        with self.assertRaisesRegex(ValueError,'network'): other.propose(self.tx())

    def test_forged_sender(self):
        tx=self.tx(sender=self.alice,recipient=self.bob)
        tx['body']['sender']=self.treasury.address
        with self.assertRaisesRegex(ValueError,'signature'): self.l.propose(tx)

if __name__=='__main__': unittest.main(verbosity=2)
