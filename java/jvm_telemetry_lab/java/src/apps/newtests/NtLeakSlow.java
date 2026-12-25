package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: very slow linear leak (1 KiB/request, ~20 rps). */
public final class NtLeakSlow {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_LEAK_SLOW", "leak", "heap_retention")
                .description("Very slow linear retention: 1 KiB per request")
                .expected("small persistent growth, near the lower sensitivity bound")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: expected near/below 0.60")
                .retentionMechanism("retain 1 KiB per request")
                .classificationRationale("controlled slow leak")
                .leakTypes("Slow Retention")
                .combination("single:SlowRetention")
                .param("bytesPerRequest", 1024)
                .profile(GrowthProfile.constant())
                .load(20.0, 4.0)
                .seed(9002L)
                .mechanism(NewMech.SlowRetention::new)
                .build();
    }
}
