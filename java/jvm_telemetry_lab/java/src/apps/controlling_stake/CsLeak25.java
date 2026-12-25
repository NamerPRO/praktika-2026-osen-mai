package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_25. */
public final class CsLeak25 {
    private CsLeak25() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_25", "leak", "content_addressed_blobs",
                "A content-addressed blob index retains both payloads and independent references.", "Monotone blob-index growth.",
                "Monotone blob-index growth.", "blob_and_reference_index",
                25, 2048, 0, 1800,
                4, 4.0, 12025L, "ramp");
    }
}
