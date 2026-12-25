package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_08. */
public final class CsLeak08 {
    private CsLeak08() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_08", "leak", "translation_revisions",
                "Every external locale revision leaves a separate translation bundle reachable.", "Monotone language-bundle metadata growth.",
                "Monotone language-bundle metadata growth.", "per_locale_bundle_versions",
                8, 2048, 0, 1800,
                14.0, 4.0, 12008L, "periodic");
    }
}
