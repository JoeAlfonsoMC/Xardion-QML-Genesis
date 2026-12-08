"""Replay a public export. Supply its trusted genesis hash independently."""
import argparse, json
from pathlib import Path
from qml import Ledger
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('file', type=Path); p.add_argument('--genesis-id', required=True)
a=p.parse_args(); data=json.loads(a.file.read_text()); ledger=Ledger(data['genesis'])
if ledger.genesis_id != a.genesis_id: raise SystemExit('Untrusted genesis')
for cert in data['certificates']: ledger.commit(cert)
print(json.dumps({'genesis_id':ledger.genesis_id,'height':ledger.height,'tip':ledger.tip,'supply':sum(ledger.balances.values()),'accounts':len(ledger.balances)},indent=2))
