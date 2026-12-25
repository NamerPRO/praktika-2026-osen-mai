package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_15. */
public final class CsLeak15 {
    private CsLeak15() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_15", "leak", "audit_event_chain",
                "Audit event roots are never checkpointed or pruned.", "Monotone linked audit-log growth.",
                "Monotone linked audit-log growth.", "append_only_audit_chain",
                15, 4096, 0, 1800,
                5.998, 4.0, 12015L, "bursty");
    }
}
