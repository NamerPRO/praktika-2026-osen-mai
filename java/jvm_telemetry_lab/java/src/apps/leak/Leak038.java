package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Hibernate Persistence Context: кэш первого уровня не очищается (LEAK_038)
 *
 * <p>Тип сценария: leak; класс: heap_retention.
 * Домен памяти: heap.
 * Механизм: кэш первого уровня не очищается до конца транзакции.</p>
 *
 * <p>Ожидаемое поведение: объём пропорционален числу обработанных сущностей</p>
 * <p>Ожидаемые телеметрические признаки: G2: кандидат — сущности/byte[] контекста</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak038 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_038", "leak", "heap_retention")
                .description("Hibernate Persistence Context: кэш первого уровня не очищается")
                .expected("объём пропорционален числу обработанных сущностей")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("heap")
                .expectedDetection("G2: кандидат — сущности/byte[] контекста")
                .retentionMechanism("кэш первого уровня не очищается до конца транзакции")
                .classificationRationale("все прочитанные сущности остаются в персистентном контексте")
                .leakTypes("Hibernate Persistence Context")
                .combination("single:PersistenceContext")
                .param("entitiesPerTransaction", 500)
                .param("entityKiB", 4)
                .profile(GrowthProfile.constant())
                .load(30.0, 4.0)
                .seed(646L)
                .mechanism(Leaks.PersistenceContext::new)
                .build();
    }
}
