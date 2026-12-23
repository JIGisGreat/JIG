"""Run llama.cpp's converter (docs/ai/models/converting.md) in the image runtime's
Python, which `converting.py` starts isolated (`-I`), so neither the user's site nor Python's
variables reach it: the converter's folder is put first on the path, as running its script there
would.

A model's own code (its folder's `.py` files, which the converter's `trust_remote_code` lets
transformers import) is run only when `--own-code` is given, for a model whose download the user
allowed it. Otherwise transformers is told it's untrusted, as though the converter hadn't asked:
it uses its own class for a model it has one for, and is refused one it hasn't.

`python -I -B -u convert_main.py [--own-code] <the converter's folder> <its script> <its
arguments>`. JIG imports it for `REFUSED` and `OWN_CODE` alone, so it imports nothing of JIG's,
nor transformers until it runs."""

import inspect
import runpy
import sys

# Said when a model's own code is refused, which JIG looks for in what the converter says.
REFUSED = "JIG refused to run the model's own code"
OWN_CODE = "--own-code"


def _refuse(*args: object, **kwargs: object) -> type:
    raise RuntimeError(REFUSED)


def _untrusting(original):  # noqa: ANN001, ANN202
    """transformers' `resolve_trust_remote_code`, answering as it does when it isn't trusted,
    but refusing rather than asking when it has no class of its own."""
    signature = inspect.signature(original)

    def resolve(*args: object, **kwargs: object) -> bool:
        asked = signature.bind_partial(*args, **kwargs).arguments
        if asked.get("has_remote_code") and not asked.get("has_local_code"):
            raise RuntimeError(REFUSED)
        return False

    return resolve


def _refuse_own_code() -> None:
    # transformers imports a model's code through these alone; without transformers, the
    # converter says what it's missing.
    try:
        import transformers.dynamic_module_utils as dynamic
    except ImportError:
        return
    original = dynamic.resolve_trust_remote_code
    resolve = _untrusting(original)
    dynamic.resolve_trust_remote_code = resolve  # type: ignore[assignment]
    # Its auto classes import it by name, some already.
    for module in list(sys.modules.values()):
        if getattr(module, "resolve_trust_remote_code", None) is original:
            module.resolve_trust_remote_code = resolve  # type: ignore[attr-defined]
    dynamic.get_class_in_module = _refuse  # type: ignore[assignment]


def main() -> None:
    args = sys.argv[1:]
    own_code = args[:1] == [OWN_CODE]
    folder, script, *rest = args[1:] if own_code else args
    sys.path.insert(0, folder)
    if not own_code:
        _refuse_own_code()
    sys.argv = [f"{folder}/{script}", *rest]
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
