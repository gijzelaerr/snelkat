# SPDX-License-Identifier: MIT
"""Public API, plus the underscored calls required by MIT consumers."""
import inspect
import sys
from importlib import metadata


def main():
    print("python", sys.version.split()[0])
    if "--without" in sys.argv:
        name = sys.argv[sys.argv.index("--without") + 1]
        if name not in ("eidos", "katbeam", "scipy"):
            raise ValueError(name)
        sys.modules[name] = None
        try:
            from snel import beam_holography as b

            print("module loaded without", name)
            if name != "scipy":
                model = (b.KatBeam if name == "katbeam" else b.EidosBeam)()
                print(model.power_i(0, 0.0, 0.0, 1.284e9))
        except Exception as exc:
            print(name, type(exc).__name__, str(exc))
        return
    have_eidos = False
    for pkg in ("snelkat", "numpy", "scipy", "katbeam", "eidos", "pytest", "requests"):
        try:
            print(pkg, metadata.version(pkg))
            have_eidos |= pkg == "eidos"
        except Exception as exc:
            print(type(exc).__name__, str(exc))
    if have_eidos:
        try:
            import eidos

            for name in dir(eidos):
                if name.startswith("_"):
                    continue
                value = getattr(eidos, name)
                if callable(value):
                    print("eidos", name, inspect.signature(value))
        except Exception as exc:
            print(type(exc).__name__, str(exc))
    from snel import beam_holography as b

    for key in dir(b):
        if key.startswith("_") and key != "_prefilter":
            continue
        obj = getattr(b, key)
        if key.isupper() and isinstance(obj, (int, float, str, tuple, dict, list)):
            print(key, type(obj).__name__, obj)
        if callable(obj) and getattr(obj, "__module__", "") == b.__name__:
            print(key, inspect.signature(obj))
            if isinstance(obj, type):
                for attr in dir(obj):
                    if attr.startswith("_") and attr not in ("_raw", "_coefficients", "_maps"):
                        continue
                    fun = getattr(obj, attr)
                    print(" ", attr, inspect.signature(fun) if callable(fun) else fun)
    for cls in (b.KatBeam, b.EidosBeam):
        try:
            model = cls()
            for name in dir(model):
                if name.startswith("_"):
                    continue
                value = getattr(model, name)
                if isinstance(value, (int, float, str, tuple)):
                    print(cls.__name__, name, value)
                elif not callable(value):
                    print(cls.__name__, name, type(value).__name__, getattr(value, "shape", None))
        except Exception as exc:
            print(type(exc).__name__, str(exc))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        sys.exit(1)
