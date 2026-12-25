package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_09. */
public final class CsLeak09 {
    private CsLeak09() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_09", "leak", "decoded_image_tiles",
                "Decoded tiles remain reachable from per-image pyramid roots after delivery.", "Monotone object-graph growth.",
                "Monotone object-graph growth.", "image_pyramid_roots",
                9, 3072, 0, 1800,
                8.569, 4.0, 12009L, "bursty");
    }
}
