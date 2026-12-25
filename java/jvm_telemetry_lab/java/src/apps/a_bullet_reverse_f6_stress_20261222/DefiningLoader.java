package apps.a_bullet_reverse_f6_stress_20261222;

/**
 * Dedicated class loader: classes defined here can be unloaded once the last
 * strong reference to the loader (or to its Class objects) is dropped.
 */
final class DefiningLoader extends ClassLoader {

    DefiningLoader() {
        super(ClassLoader.getPlatformClassLoader());
    }

    Class<?> define(String binaryName, byte[] bytes) {
        return defineClass(binaryName, bytes, 0, bytes.length);
    }
}
