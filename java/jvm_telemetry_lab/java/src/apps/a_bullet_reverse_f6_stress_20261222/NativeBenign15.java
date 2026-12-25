package apps.a_bullet_reverse_f6_stress_20261222;

import lab.appkit.App;
import lab.appkit.AppDefinition;

/** Entrypoint for ABSTH_REV_NATIVE_BENIGN_15 (reverse-F6 stress corpus). */
public final class NativeBenign15 {

    public static void main(String[] args) {
        App.run(define());
    }

    public static AppDefinition define() {
        return Scenarios.nativeBenign(15);
    }
}
