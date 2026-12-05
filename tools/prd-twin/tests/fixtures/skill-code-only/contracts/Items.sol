// One cohesive public item lifecycle interface, not one capability per method.
import "./LinkedMath.sol";
contract Items {
    function createItem(bytes32 id) external { LinkedMath.normalize(id); }
    function updateItem(bytes32 id) external { }
    function listItems() external view returns (bytes32[] memory) { }
}
