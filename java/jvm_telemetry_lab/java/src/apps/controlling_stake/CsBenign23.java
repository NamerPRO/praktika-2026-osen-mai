package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_23. */
public final class CsBenign23 {
    private CsBenign23() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_23", "benign", "drained_retry_batch",
                "Retry work is drained in batches and queue depth is capped.", "Small bounded queue with repeated drain.",
                "Small bounded queue with repeated drain.", "benign_drained_retry_batches",
                48, 2048, 52, 300,
                16.471, 4.0, 13023L, "decay");
    }
}
