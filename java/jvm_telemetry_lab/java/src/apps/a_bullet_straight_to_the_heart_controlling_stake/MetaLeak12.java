package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_12: Bursty ClassLoader leak: 0.5 loaders/s base plus 6 loaders/s for 25 s every 150 s (avg ~1.4/s) */
public final class MetaLeak12 {
    private MetaLeak12() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_12", "leak", "bursty_metaspace_classloader_leak")
                .description("Bursty ClassLoader leak: 0.5 loaders/s base plus 6 loaders/s for 25 s every 150 s (avg ~1.4/s)")
                .expected("Metaspace grows in bursts with a net gain of about +22 MiB over 1800 s")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bursty loader/class growth with positive net Metaspace trend")
                .retentionMechanism("Base 0.5 loaders/s plus bursts of 6 loaders/s for 25 s every 150 s; loaders define A+B and stay retained")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("BurstyClassLoaderLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.ClassLoaderLeak")
                .param("churnKiB", 22)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 0.5)
                .param("burstRatePerSec", 6.0)
                .param("burstSec", 25)
                .param("burstPeriodSec", 150)
                .param("classesPerLoader", 2)
                .param("template", "AB")
                .param("delaySec", 0)
                .param("maxLoaders", 5000)
                .profile(GrowthProfile.constant())
                .load(28.0, 4.0)
                .seed(44012L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.ClassLoaderLeak::new)
                .build();
    }
}
