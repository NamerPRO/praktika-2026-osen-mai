package apps.newtests;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** NEWTESTS: leak starts after 600 s (delayed linear retention). */
public final class NtLeakDelayed {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("NT_LEAK_DELAYED", "leak", "heap_retention")
                .description("Delayed linear retention: leak starts after 600 s")
                .expected("heap grows only in the second part of the window")
                .expectedGrowthPattern("delayed_linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: phase shift; tests early-third baseline")
                .retentionMechanism("retain 4 KiB per request after delay")
                .classificationRationale("controlled delayed leak")
                .leakTypes("Delayed Retention")
                .combination("single:DelayedRetention")
                .param("delaySec", 600)
                .param("bytesPerRequest", 4096)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(9001L)
                .mechanism(NewMech.DelayedRetention::new)
                .build();
    }
}
