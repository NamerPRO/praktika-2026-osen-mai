package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_11. */
public final class CsLeak11 {
    private CsLeak11() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_11", "leak", "protocol_ack_backlog",
                "Heap-backed protocol frames and offset tables remain queued without acknowledgements.", "Monotone consumer-backlog growth.",
                "Monotone consumer-backlog growth.", "unacknowledged_heap_frames",
                11, 1024, 0, 1800,
                32.941, 4.0, 12011L, "decay");
    }
}
