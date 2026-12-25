package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Persistence Context с крупными сущностями (LEAK_039)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: кэш первого уровня не очищается до конца транзакции.</p>
 *
 * <p>Ожидаемое поведение: рост объёма контекста</p>
 * <p>Ожидаемые телеметрические признаки: G1: устойчивый рост</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak039 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_039", "leak", "heap_retention")
                .description("Persistence Context с крупными сущностями")
                .expected("рост объёма контекста")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G1: устойчивый рост")
                .retentionMechanism("кэш первого уровня не очищается до конца транзакции")
                .classificationRationale("все прочитанные сущности остаются в персистентном контексте")
                .leakTypes("Hibernate Persistence Context")
                .combination("single:PersistenceContext")
                .param("entitiesPerTransaction", 200)
                .param("entityKiB", 8)
                .profile(GrowthProfile.constant())
                .load(50.0, 4.0)
                .seed(663L)
                .mechanism(Leaks.PersistenceContext::new)
                .build();
    }
}
