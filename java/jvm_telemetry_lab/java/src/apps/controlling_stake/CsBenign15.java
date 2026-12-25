package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_15. */
public final class CsBenign15 {
    private CsBenign15() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_15", "benign", "finite_metric_labels",
                "Metric series use a fixed finite label set and replace the current sample.", "Stable finite-cardinality heap state.",
                "Stable finite-cardinality heap state.", "benign_fixed_metric_cardinality",
                40, 8192, 4, 300,
                3, 4.0, 13015L, "ramp");
    }
}
