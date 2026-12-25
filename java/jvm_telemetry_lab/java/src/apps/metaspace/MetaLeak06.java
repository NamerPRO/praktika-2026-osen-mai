package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_LEAK_06: bursty-утечка ClassLoader — 20 с по 32 класса/с каждые 120 с
 * на фоне 4 классов/с; Metaspace растёт пачками с общим линейным трендом.
 */
public final class MetaLeak06 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_LEAK_06", "leak", "metaspace_growth")
                .description("Bursty ClassLoader Leak: 32 classes/s for 20 s every 120 s")
                .expected("Metaspace grows in bursts with a net linear trend to about 40-45 MiB; heap flat")
                .expectedGrowthPattern("bursty")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: bursty class-loading increments with positive net Metaspace trend")
                .retentionMechanism("every 120 s a 20 s burst retains 32 fresh child ClassLoaders per second; base rate 4/s")
                .classificationRationale("unbounded bursty retention of class metadata via ClassLoader references")
                .leakTypes("ClassLoader Leak")
                .combination("single:ClassLoaderLeak")
                .param("classesPerSec", 4)
                .param("delaySec", 0)
                .param("burstPeriodSec", 120)
                .param("burstSec", 20)
                .param("burstMultiplier", 8)
                .param("maxClasses", 60000)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(25.0, 4.0)
                .seed(7106L)
                .mechanism(MetaLeakMech.ClassLoaderLeak::new)
                .build();
    }
}
