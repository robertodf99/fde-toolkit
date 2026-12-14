/// UUID-shaped identifiers accepted by app thread routers. Values keep their original case.
public enum AppThreadID {
    /// Keeps only the canonical 8-4-4-4-12 ASCII hex shape, with no surrounding text.
    public static func valid(_ value: String?) -> String? {
        guard let value, value.utf8.count == 36 else { return nil }
        for (index, byte) in value.utf8.enumerated() {
            if [8, 13, 18, 23].contains(index) {
                guard byte == 45 else { return nil }
            } else {
                guard (48...57).contains(byte) || (65...70).contains(byte) || (97...102).contains(byte) else {
                    return nil
                }
            }
        }
        return value
    }
}
