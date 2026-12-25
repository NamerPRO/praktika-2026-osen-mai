package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_03. */
public final class CsBenign03 {
    private CsBenign03() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_03", "benign", "checkpoint_snapshot_swap",
                "Checkpoint snapshots replace old generations instead of accumulating roots.", "Fill current generation, then bounded generation swap.",
                "Fill current generation, then bounded generation swap.", "benign_checkpoint_generation_swap",
                28, 2048, 104, 1800,
                11.997, 4.0, 13003L, "bursty");
    }
}
