package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Metaspace Class Growth с высокой скоростью (LEAK_043)
 *
 * <p>Тип сценария: leak; класс: metaspace_growth.
 * Домен памяти: metaspace.
 * Механизм: retained Class-объекты удерживают Metaspace.</p>
 *
 * <p>Ожидаемое поведение: очень быстрый рост Metaspace</p>
 * <p>Ожидаемые телеметрические признаки: H_meta: крутой тренд; риск OOM по Metaspace</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak043 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_043", "leak", "metaspace_growth")
                .description("Metaspace Class Growth с высокой скоростью")
                .expected("очень быстрый рост Metaspace")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("metaspace")
                .expectedDetection("H_meta: крутой тренд; риск OOM по Metaspace")
                .retentionMechanism("retained Class-объекты удерживают Metaspace")
                .classificationRationale("классы не выгружаются, Metaspace растёт")
                .leakTypes("Metaspace Growth")
                .combination("single:MetaspaceClassGrowth")
                .param("classesPerStep", 20)
                .profile(GrowthProfile.constant())
                .load(3.0, 2.0)
                .seed(731L)
                .mechanism(Leaks.MetaspaceClassGrowth::new)
                .build();
    }
}
