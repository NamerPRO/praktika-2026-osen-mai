package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_02. */
public final class CsBenign02 {
    private CsBenign02() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_02", "benign", "rotating_histogram_windows",
                "Histogram samples rotate across two bounded reporting epochs.", "Bounded two-generation window with replacement.",
                "Bounded two-generation window with replacement.", "benign_two_epoch_histograms",
                27, 1536, 44, 1800,
                19.0, 4.0, 13002L, "periodic");
    }
}
