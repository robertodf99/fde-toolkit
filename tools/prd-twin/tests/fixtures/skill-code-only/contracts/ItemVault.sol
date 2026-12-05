contract ItemVault {
    bytes32 public item;
    function store(bytes32 value) external { item = value; }
}
