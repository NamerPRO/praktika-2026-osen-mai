package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_14. */
public final class CsLeak14 {
    private CsLeak14() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_14", "leak", "columnar_window_history",
                "Closed aggregation windows leave their column vectors in a sorted history.", "Monotone columnar-history growth.",
                "Monotone columnar-history growth.", "uncompacted_column_vectors",
                14, 3072, 0, 1800,
                10.0, 4.0, 12014L, "periodic");
    }
}
