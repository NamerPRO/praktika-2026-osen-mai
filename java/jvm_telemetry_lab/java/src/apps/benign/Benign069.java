package apps.benign;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Benign;

/**
 * Классы загружаются один раз при старте (BENIGN_069)
 *
 * <p>Тип сценария: benign; класс: benign_stable.
 * Домен памяти: metaspace.
 * Механизм: классы загружаются один раз при старте.</p>
 *
 * <p>Ожидаемое поведение: Metaspace стабильна</p>
 * <p>Ожидаемые телеметрические признаки: H_meta: наклон ~0</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Benign069 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("BENIGN_069", "benign", "benign_stable")
                .description("Классы загружаются один раз при старте")
                .expected("Metaspace стабильна")
                .expectedGrowthPattern("constant")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: наклон ~0")
                .retentionMechanism("классы загружаются один раз при старте")
                .classificationRationale("Metaspace стабильна")
                .leakTypes("")
                .combination("single:StartupClassloadStable")
                .profile(GrowthProfile.constant())
                .load(60.0, 4.0)
                .seed(2173L)
                .mechanism(Benign.StartupClassloadStable::new)
                .build();
    }
}
