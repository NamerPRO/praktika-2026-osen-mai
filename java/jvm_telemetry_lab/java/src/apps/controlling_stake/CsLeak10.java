package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_10. */
public final class CsLeak10 {
    private CsLeak10() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_10", "leak", "graph_adjacency_index",
                "Completed graph traversals leave parent/child adjacency paths in an index.", "Monotone linked-graph growth.",
                "Monotone linked-graph growth.", "orphaned_graph_paths",
                10, 4096, 0, 1800,
                5.128, 4.0, 12010L, "step");
    }
}
