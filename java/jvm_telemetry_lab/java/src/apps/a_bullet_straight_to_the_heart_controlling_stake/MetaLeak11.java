package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_11: Bursty hidden-class leak: 1 class/s base plus 12 classes/s for 20 s every 120 s (avg ~2.8/s) */
public final class MetaLeak11 {
    private MetaLeak11() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_11", "leak", "bursty_metaspace_hidden_leak")
                .description("Bursty hidden-class leak: 1 class/s base plus 12 classes/s for 20 s every 120 s (avg ~2.8/s)")
                .expected("Metaspace grows in bursts with a net gain of about +17 MiB over 1800 s")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bursty class loading with positive net Metaspace trend")
                .retentionMechanism("Base 1 hidden class/s plus bursts of 12/s for 20 s every 120 s; all classes retained")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("BurstyHiddenClassLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.HiddenLeak")
                .param("churnKiB", 20)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 1.0)
                .param("burstRatePerSec", 12.0)
                .param("burstSec", 20)
                .param("burstPeriodSec", 120)
                .param("template", "A")
                .param("delaySec", 0)
                .param("maxClasses", 12000)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(44011L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.HiddenLeak::new)
                .build();
    }
}
