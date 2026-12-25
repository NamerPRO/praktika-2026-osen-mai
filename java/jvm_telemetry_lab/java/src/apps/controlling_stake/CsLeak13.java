package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_13. */
public final class CsLeak13 {
    private CsLeak13() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_13", "leak", "compiled_expression_rules",
                "A rule service compiles and retains distinct externally supplied expressions.", "Monotone compiled-rule metadata growth.",
                "Monotone compiled-rule metadata growth.", "high_cardinality_rule_catalog",
                13, 2048, 0, 1800,
                14.0, 4.0, 12013L, "constant");
    }
}
