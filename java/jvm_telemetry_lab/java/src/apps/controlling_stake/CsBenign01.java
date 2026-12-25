package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_01. */
public final class CsBenign01 {
    private CsBenign01() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_01", "benign", "template_budget_cache",
                "Compiled templates use a bounded insertion-order budget and evict old versions.", "Fill toward a fixed cache budget, then eviction/plateau.",
                "Fill toward a fixed cache budget, then eviction/plateau.", "benign_size_bounded_template_cache",
                26, 1024, 36, 300,
                28.0, 4.0, 13001L, "constant");
    }
}
