package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_07. */
public final class CsLeak07 {
    private CsLeak07() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_07", "leak", "uncommitted_segments",
                "Append-only event segments are indexed but no compaction/checkpoint runs.", "Monotone segmented-index growth.",
                "Monotone segmented-index growth.", "uncompacted_segment_index",
                7, 1536, 0, 1800,
                19.0, 4.0, 12007L, "constant");
    }
}
