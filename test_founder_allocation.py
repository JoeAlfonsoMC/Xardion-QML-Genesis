import unittest
from qml import Key, Ledger, SUPPLY
from founder_allocation import allocate

class FounderAllocationTest(unittest.TestCase):
    def test_half_supply_and_replay(self):
        key = Key()
        try:
            data, summary = allocate(key.address)
            ledger = Ledger(data["genesis"])
            for cert in data["certificates"]:
                ledger.commit(cert)
            self.assertEqual(ledger.balances[key.address], SUPPLY // 2)
            self.assertEqual(ledger.balances[data["genesis"]["treasury"]], SUPPLY // 2)
            self.assertEqual(sum(ledger.balances.values()), SUPPLY)
            self.assertEqual(summary["genesis_id"], ledger.genesis_id)
        finally:
            key.close()

    def test_invalid_address(self):
        with self.assertRaises(ValueError):
            allocate("invalid")
