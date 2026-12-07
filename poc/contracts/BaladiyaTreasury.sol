// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title BaladiyaTreasury — PoC Track 4
/// @notice Registre des votes quadratiques et des tranches décaissées.
///         Aucune donnée personnelle n'est écrite on-chain : seulement des hashes.
contract BaladiyaTreasury {
    struct Tranche {
        uint256 allocatedMillimes;
        uint256 releasedMillimes;
        bytes32 commitment;
        uint256 timestamp;
        bool released;
    }

    address public admin;
    bytes32 public registryRoot;              // racine Merkle du registre municipal
    mapping(address => bool) public auditors;
    mapping(bytes32 => bool) public usedNullifiers;
    mapping(uint256 => Tranche) public tranches;

    event VoteCast(uint256 indexed proposalId, bytes32 nullifier);
    event TrancheReleased(uint256 indexed proposalId, bytes32 commitment, uint256 amount, uint256 ts);
    event RegistryRootUpdated(bytes32 root);

    modifier onlyAdmin() {
        require(msg.sender == admin, "not admin");
        _;
    }

    modifier onlyAuditor() {
        require(auditors[msg.sender], "not auditor");
        _;
    }

    constructor(bytes32 _registryRoot) {
        admin = msg.sender;
        auditors[msg.sender] = true;
        registryRoot = _registryRoot;
    }

    function setRegistryRoot(bytes32 _root) external onlyAdmin {
        registryRoot = _root;
        emit RegistryRootUpdated(_root);
    }

    /// @notice Vérifie qu'une feuille appartient au registre municipal (preuve de résidence).
    function verifyResidency(bytes32 leaf, bytes32[] calldata proof) public view returns (bool) {
        bytes32 computed = leaf;
        for (uint256 i = 0; i < proof.length; i++) {
            computed = computed < proof[i]
                ? keccak256(abi.encodePacked(computed, proof[i]))
                : keccak256(abi.encodePacked(proof[i], computed));
        }
        return computed == registryRoot;
    }

    /// @notice Un citoyen vote une seule fois : le nullifier est à usage unique.
    function castVote(
        bytes32 nullifier,
        bytes32 leaf,
        bytes32[] calldata proof,
        uint256 proposalId,
        uint256 amountMillimes
    ) external {
        require(!usedNullifiers[nullifier], "nullifier already used");
        require(verifyResidency(leaf, proof), "not a resident");

        usedNullifiers[nullifier] = true;
        tranches[proposalId].allocatedMillimes += amountMillimes;

        emit VoteCast(proposalId, nullifier);
    }

    /// @notice Libère une tranche. Revert si le plafond est dépassé ou si déjà payée.
    function releaseTranche(
        uint256 proposalId,
        bytes32 commitment,
        uint256 amountMillimes
    ) external onlyAuditor {
        Tranche storage t = tranches[proposalId];
        require(!t.released, "tranche already released");
        require(amountMillimes <= t.allocatedMillimes, "over budget");

        t.released = true;
        t.releasedMillimes = amountMillimes;
        t.commitment = commitment;
        t.timestamp = block.timestamp;

        emit TrancheReleased(proposalId, commitment, amountMillimes, block.timestamp);
    }

    /// @notice Enregistre et libère une tranche en une transaction (démo solo).
    ///         Même contrôle d'auditeur et même événement que releaseTranche.
    function recordTranche(
        uint256 proposalId,
        bytes32 commitment,
        uint256 amountMillimes
    ) external onlyAuditor {
        Tranche storage t = tranches[proposalId];
        require(!t.released, "tranche already released");

        t.allocatedMillimes = amountMillimes;
        t.released = true;
        t.releasedMillimes = amountMillimes;
        t.commitment = commitment;
        t.timestamp = block.timestamp;

        emit TrancheReleased(proposalId, commitment, amountMillimes, block.timestamp);
    }
}
