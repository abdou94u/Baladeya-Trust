"""Compile et déploie BaladiyaTreasury sur un EVM local (Anvil ou Ganache).

    python blockchain/deploy.py

Anvil (recommandé) :
    anvil --host 127.0.0.1 --port 8545 --chain-id 31337

Puis exporter les variables affichées :
    WEB3_RPC_URL=http://127.0.0.1:8545
    TREASURY_ADDRESS=0x...
    AUDITOR_PRIVATE_KEY=0xac09...  (compte #0 d'Anvil)
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import solcx  # noqa: E402
from web3 import Web3  # noqa: E402

RPC_URL = os.environ.get("WEB3_RPC_URL", "http://127.0.0.1:8545")
PRIVATE_KEY = os.environ.get(
    "AUDITOR_PRIVATE_KEY",
    "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
)
CHAIN_ID = int(os.environ.get("WEB3_CHAIN_ID", "31337"))
SOLC_VERSION = "0.8.24"


def registry_root_bytes() -> bytes:
    try:
        from blockchain.registry import registry_root_hex

        return bytes.fromhex(registry_root_hex().removeprefix("0x"))
    except Exception:
        return b"\x00" * 32


def main():
    source = (ROOT / "contracts" / "BaladiyaTreasury.sol").read_text(encoding="utf-8")
    if SOLC_VERSION not in [str(version) for version in solcx.get_installed_solc_versions()]:
        solcx.install_solc(SOLC_VERSION)
    compiled = solcx.compile_source(
        source, output_values=["abi", "bin"], solc_version=SOLC_VERSION
    )
    _, artifact = next(iter(compiled.items()))

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 5}))
    if not w3.is_connected():
        raise SystemExit(f"EVM injoignable sur {RPC_URL}. Lance Anvil d'abord.")

    account = w3.eth.account.from_key(PRIVATE_KEY)
    contract = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bin"])
    tx = contract.constructor(registry_root_bytes()).build_transaction(
        {
            "from": account.address,
            "nonce": w3.eth.get_transaction_count(account.address),
            "chainId": CHAIN_ID,
            "gas": 2_000_000,
            "gasPrice": w3.eth.gas_price,
        }
    )
    signed = account.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=30)
    address = receipt.contractAddress

    (ROOT / "blockchain" / "BaladiyaTreasury.abi.json").write_text(
        json.dumps(artifact["abi"], indent=2), encoding="utf-8"
    )
    (ROOT / "blockchain" / "deployed.json").write_text(
        json.dumps(
            {"address": address, "tx_hash": "0x" + receipt.transactionHash.hex().removeprefix("0x")},
            indent=2,
        ),
        encoding="utf-8",
    )

    print("Contrat déployé :", address)
    print("Transaction    : 0x" + receipt.transactionHash.hex().removeprefix("0x"))
    print("\nVariables à exporter :")
    print(f"  WEB3_RPC_URL={RPC_URL}")
    print(f"  TREASURY_ADDRESS={address}")
    print(f"  AUDITOR_PRIVATE_KEY={PRIVATE_KEY}")


if __name__ == "__main__":
    main()
