"""Client Web3 minimal pour la treasury Baladiya (Anvil ou tout EVM local).

Variables d'environnement :
    WEB3_RPC_URL        défaut http://127.0.0.1:8545
    TREASURY_ADDRESS    adresse du contrat déployé
    AUDITOR_PRIVATE_KEY clé privée du compte auditeur (Anvil compte #0 par défaut)

Sans ces variables (ou si la chaîne n'est pas joignable), `services.anchor`
retombe proprement sur la chaîne de hachages locale : la démo ne casse jamais.
"""
import json
import os
from pathlib import Path

RPC_URL = os.environ.get("WEB3_RPC_URL", "http://127.0.0.1:8545")
CONTRACT_ADDRESS = os.environ.get("TREASURY_ADDRESS", "")
PRIVATE_KEY = os.environ.get(
    "AUDITOR_PRIVATE_KEY",
    "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
)
CHAIN_ID = int(os.environ.get("WEB3_CHAIN_ID", "31337"))

ABI_PATH = Path(__file__).resolve().parent / "BaladiyaTreasury.abi.json"
DEPLOYED_PATH = Path(__file__).resolve().parent / "deployed.json"
ABI = json.loads(ABI_PATH.read_text(encoding="utf-8")) if ABI_PATH.exists() else []


def address() -> str:
    if CONTRACT_ADDRESS:
        return CONTRACT_ADDRESS
    try:
        return json.loads(DEPLOYED_PATH.read_text(encoding="utf-8")).get("address", "")
    except Exception:
        return ""


def _web3():
    from web3 import Web3

    return Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 2}))


def available() -> bool:
    if not address() or not ABI:
        return False
    try:
        return _web3().is_connected()
    except Exception:
        return False


def contract():
    w3 = _web3()
    return w3, w3.eth.contract(address=w3.to_checksum_address(address()), abi=ABI)


def _send(fn):
    w3, _ = contract()
    account = w3.eth.account.from_key(PRIVATE_KEY)
    tx = fn.build_transaction(
        {
            "from": account.address,
            "nonce": w3.eth.get_transaction_count(account.address),
            "chainId": CHAIN_ID,
            "gas": 300_000,
            "gasPrice": w3.eth.gas_price,
        }
    )
    signed = account.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=10)
    if receipt.status != 1:
        raise RuntimeError(f"transaction reverted: {tx_hash.hex()}")
    return "0x" + receipt.transactionHash.hex().removeprefix("0x")


def record_tranche(proposal_id: int, commitment_hex: str, amount_millimes: int) -> str:
    """Ancre une tranche déjà libérée (fonction de démonstration du contrat)."""
    _, c = contract()
    commitment = bytes.fromhex(commitment_hex.removeprefix("0x"))
    return _send(c.functions.recordTranche(proposal_id, commitment, int(amount_millimes)))


def release_tranche(proposal_id: int, commitment_hex: str, amount_millimes: int) -> str:
    _, c = contract()
    commitment = bytes.fromhex(commitment_hex.removeprefix("0x"))
    return _send(c.functions.releaseTranche(proposal_id, commitment, int(amount_millimes)))


def get_tranche(proposal_id: int) -> dict:
    _, c = contract()
    allocated, released, commitment, timestamp, is_released = c.functions.tranches(
        int(proposal_id)
    ).call()
    return {
        "allocated_millimes": allocated,
        "released_millimes": released,
        "commitment": "0x" + commitment.hex(),
        "timestamp": timestamp,
        "released": is_released,
    }


def registry_root() -> str:
    _, c = contract()
    return "0x" + c.functions.registryRoot().call().hex()
