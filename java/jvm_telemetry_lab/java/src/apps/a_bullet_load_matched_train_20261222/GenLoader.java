package apps.a_bullet_load_matched_train_20261222;

/** Minimal isolated ClassLoader for defining generated classes. */
final class GenLoader extends ClassLoader {

    GenLoader() {
        super(ClassLoader.getPlatformClassLoader());
    }

    Class<?> define(String name, byte[] bytes) {
        return defineClass(name, bytes, 0, bytes.length);
    }
}
