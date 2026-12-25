package apps.metaspace;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;

/**
 * MS_LEAK_02: отложенная утечка ClassLoader — первые 600 с Metaspace
 * стабилен, затем растёт линейно (~12 классов/с).
 */
public final class MetaLeak02 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("MS_LEAK_02", "leak", "metaspace_growth")
                .description("Delayed ClassLoader Leak: flat for 600 s, then 12 retained classes/s")
                .expected("Metaspace is flat for the first 600 s, then grows linearly to about 40 MiB")
                .expectedGrowthPattern("delayed")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: flat segment followed by linear Metaspace growth; heap stays flat")
                .retentionMechanism("after 600 s each second 12 fresh child ClassLoaders define a template class and stay reachable")
                .classificationRationale("delayed unbounded retention of class metadata via ClassLoader references")
                .leakTypes("ClassLoader Leak")
                .combination("single:ClassLoaderLeak")
                .param("classesPerSec", 12)
                .param("delaySec", 600)
                .param("maxClasses", 60000)
                .param("churnKiB", 24)
                .profile(GrowthProfile.constant())
                .load(25.0, 4.0)
                .seed(7102L)
                .mechanism(MetaLeakMech.ClassLoaderLeak::new)
                .build();
    }
}
