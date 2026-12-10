"""Create a local encrypted ML-DSA-65 wallet for XARDION test units."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from qml import address, b64

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="founder", choices=["founder"])
    args = parser.parse_args()
    os.umask(0o077)
    root = Path.home() / ".xardion"
    root.mkdir(mode=0o700, exist_ok=True)
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise SystemExit("Wallet root must be a private, non-symlink directory.")
    wallet = root / args.name
    wallet.mkdir(mode=0o700, exist_ok=False)
    key = wallet / "private.pem"
    try:
        print("Choose a strong passphrase at the OpenSSL prompt. Keep it offline.")
        subprocess.run(["openssl", "genpkey", "-algorithm", "ML-DSA-65", "-aes-256-cbc", "-out", str(key)], check=True)
        key.chmod(0o600)
        if not key.read_bytes().startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----"):
            raise ValueError("Private key was not encrypted")
        print("Enter the same passphrase to derive your public key.")
        raw = subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout", "-outform", "DER"], stdout=subprocess.PIPE, check=True).stdout
        public = b64(raw)
        info = {"algorithm":"ML-DSA-65", "address":address(public), "public_key":public}
        (wallet / "public.json").write_text(json.dumps(info, indent=2)+"\n")
    except BaseException:
        shutil.rmtree(wallet)
        raise
    print("Public address:", info["address"])
    print("Public descriptor:", wallet / "public.json")
    print("Encrypted private key:", key)
    print("Back up the encrypted key and passphrase separately. Never upload either.")

if __name__ == "__main__":
    main()
