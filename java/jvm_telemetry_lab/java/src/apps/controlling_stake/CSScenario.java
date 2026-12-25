package apps.controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** Shared metadata/builder for the separately versioned controlling-stake corpus. */
final class CSScenario {
    private CSScenario() {
    }

    static AppDefinition define(
            String id, String type, String scenarioClass, String description,
            String behavior, String growthPattern, String mechanismName,
            int kind, int payloadBytes, int capMiB, int windowSec,
            double rps, double concurrency,
            long seed, String profileName) {
        AppDefinition.Builder b = AppDefinition.of(id, type, scenarioClass)
                .description(description)
                .expected(behavior)
                .expectedGrowthPattern(growthPattern)
                .expectedMemoryDomain("heap")
                .expectedDetection("G1 V10-A: exploratory; assess only from the frozen 1800 s / exposure-gated run")
                .retentionMechanism(mechanismName)
                .classificationRationale(type.equals("leak")
                        ? "Application-owned heap references have no intended release path."
                        : "The live set has an explicit lifecycle bound, replacement, expiry, or reuse path.")
                .leakTypes(type.equals("leak") ? mechanismName : "")
                .combination("single:" + mechanismName)
                .param("payloadBytes", payloadBytes)
                .param("capMiB", capMiB)
                .param("capacityItems", Math.max(1, (capMiB * 1024 * 1024) / Math.max(1, payloadBytes)))
                .param("windowSec", windowSec)
                .param("retentionWindowSec", windowSec)
                .profile(profile(profileName))
                .load(rps, concurrency)
                .seed(seed)
                .mechanism(() -> new CSMechanism(kind));
        return b.build();
    }

    private static GrowthProfile profile(String name) {
        switch (name) {
            case "ramp":
                return GrowthProfile.rampThenPlateau(600, 1.6, 0);
            case "periodic":
                return GrowthProfile.periodic(0.18, 240);
            case "step":
                return GrowthProfile.step(0.08, 300);
            case "bursty":
                return GrowthProfile.bursty(25, 2.2, 180);
            case "decay":
                return GrowthProfile.decay(0.00012);
            case "sawtooth":
                return GrowthProfile.sawtooth(0.0003, 600);
            case "constant":
            default:
                return GrowthProfile.constant();
        }
    }

    static void run(AppDefinition definition) {
        App.run(definition);
    }
}
