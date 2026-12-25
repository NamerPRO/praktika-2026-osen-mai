package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Connection Leak с высокой долей отказов (LEAK_045)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: native, heap.
 * Механизм: соединение не возвращается в пул при исключении.</p>
 *
 * <p>Ожидаемое поведение: быстрое исчерпание пула</p>
 * <p>Ожидаемые телеметрические признаки: G1: крутой рост; G2: кандидат — Connection</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak045 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_045", "leak", "resource_leak")
                .description("Connection Leak с высокой долей отказов")
                .expected("быстрое исчерпание пула")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native,heap")
                .expectedDetection("G1: крутой рост; G2: кандидат — Connection")
                .retentionMechanism("соединение не возвращается в пул при исключении")
                .classificationRationale("пул исчерпывается, удержанные соединения держат сокеты и буферы")
                .leakTypes("Connection Leak")
                .combination("single:ConnectionLeak")
                .param("connBufferKiB", 256)
                .param("failureRate", 0.9)
                .param("poolSize", 512)
                .profile(GrowthProfile.constant())
                .load(40.0, 8.0)
                .seed(765L)
                .mechanism(Leaks.ConnectionLeak::new)
                .build();
    }
}
