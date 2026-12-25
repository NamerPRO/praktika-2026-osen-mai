package apps.leak;

import lab.appkit.App;
import lab.appkit.AppDefinition;
import lab.appkit.GrowthProfile;
import lab.appkit.mech.Leaks;

/**
 * Connection Leak: соединение не возвращается в пул при исключении (LEAK_044)
 *
 * <p>Тип сценария: leak; класс: resource_leak.
 * Домен памяти: native, heap.
 * Механизм: соединение не возвращается в пул при исключении.</p>
 *
 * <p>Ожидаемое поведение: пул исчерпывается, удержанные соединения держат буферы</p>
 * <p>Ожидаемые телеметрические признаки: G1: рост; container: рост native/RSS</p>
 *
 * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария задаётся исключительно составом механизмов и параметрами.</p>
 */
public final class Leak044 {
    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return AppDefinition.of("LEAK_044", "leak", "resource_leak")
                .description("Connection Leak: соединение не возвращается в пул при исключении")
                .expected("пул исчерпывается, удержанные соединения держат буферы")
                .expectedGrowthPattern("linear")
                .expectedMemoryDomain("native,heap")
                .expectedDetection("G1: рост; container: рост native/RSS")
                .retentionMechanism("соединение не возвращается в пул при исключении")
                .classificationRationale("пул исчерпывается, удержанные соединения держат сокеты и буферы")
                .leakTypes("Connection Leak")
                .combination("single:ConnectionLeak")
                .param("connBufferKiB", 128)
                .param("failureRate", 0.5)
                .param("poolSize", 256)
                .profile(GrowthProfile.constant())
                .load(60.0, 8.0)
                .seed(748L)
                .mechanism(Leaks.ConnectionLeak::new)
                .build();
    }
}
