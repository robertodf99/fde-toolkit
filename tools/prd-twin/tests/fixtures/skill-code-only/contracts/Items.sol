// One cohesive public item lifecycle interface, not one capability per method.
contract Items {
    function createItem(bytes32 id) external { }
    function updateItem(bytes32 id) external { }
    function listItems() external view returns (bytes32[] memory) { }
}
