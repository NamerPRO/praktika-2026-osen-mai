package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_01. */
public final class CsLeak01 {
    private CsLeak01() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_01", "leak", "versioned_snapshot_graph",
                "Old configuration roots remain linked through previous-version references.", "Monotone growth of a persistent version graph.",
                "Monotone growth of a persistent version graph.", "orphaned_configuration_snapshots",
                1, 1024, 0, 1800,
                28.0, 4.0, 12001L, "constant");
    }
}
