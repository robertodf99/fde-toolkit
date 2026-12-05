import "./ItemVault.sol";
contract VaultFactory {
    function createVault() external returns (ItemVault) { return new ItemVault(); }
    function createAnotherVault() external returns (ItemVault) { return new ItemVault(); }
}
