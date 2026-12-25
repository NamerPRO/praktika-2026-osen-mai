package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_20. */
public final class CsBenign20 {
    private CsBenign20() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_20", "benign", "decoded_tile_hotset",
                "A hot tile set has a configured maximum and evicts cold entries.", "Bounded cache fill and replacement.",
                "Bounded cache fill and replacement.", "benign_bounded_image_hotset",
                45, 4096, 68, 300,
                7.0, 4.0, 13020L, "periodic");
    }
}
