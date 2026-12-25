package apps.a_bullet_straight_to_the_heart_controlling_stake;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/** ABSTH_META_LEAK_15: Bursty ClassLoader leak: 1 loader/s base plus 5 loaders/s for 25 s every 100 s (avg 2/s) */
public final class MetaLeak15 {
    private MetaLeak15() { }

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("ABSTH_META_LEAK_15", "leak", "bursty_metaspace_classloader_leak")
                .description("Bursty ClassLoader leak: 1 loader/s base plus 5 loaders/s for 25 s every 100 s (avg 2/s)")
                .expected("Metaspace grows in bursts with a net gain of about +30 MiB over 1800 s")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bursty loader growth with positive net Metaspace trend")
                .retentionMechanism("Base 1 loader/s plus bursts of 5 loaders/s for 25 s every 100 s; each loader defines A+B and stays retained")
                .classificationRationale("Unbounded strong retention of ClassLoader/Class metadata; unload does not compensate.")
                .leakTypes("BurstyClassLoaderLeak")
                .combination("AbsthBaseChurn+AbsthMetaMech.ClassLoaderLeak")
                .param("churnKiB", 18)
                .param("serviceMs", 0.0)
                .param("ratePerSec", 1.0)
                .param("burstRatePerSec", 5.0)
                .param("burstSec", 25)
                .param("burstPeriodSec", 100)
                .param("classesPerLoader", 2)
                .param("template", "AB")
                .param("delaySec", 0)
                .param("maxLoaders", 5000)
                .profile(GrowthProfile.constant())
                .load(30.0, 5.0)
                .seed(44015L)
                .mechanism(AbsthBaseChurn::new)
                .mechanism(AbsthMetaMech.ClassLoaderLeak::new)
                .build();
    }
}
