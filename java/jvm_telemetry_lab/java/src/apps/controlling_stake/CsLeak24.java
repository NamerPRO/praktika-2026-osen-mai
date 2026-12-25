package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_24. */
public final class CsLeak24 {
    private CsLeak24() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_24", "leak", "retry_delivery_records",
                "Delivery state, retries, and message bodies remain after the broker has moved on.", "Monotone delivery-ledger growth.",
                "Monotone delivery-ledger growth.", "unacknowledged_delivery_state",
                24, 1024, 0, 1800,
                14, 4.0, 12024L, "constant");
    }
}
