"""Ensayar el esquema de la etapa 8 con copias del primer escenario real."""
from contextlib import ExitStack
from pathlib import Path
import sys
import tempfile

from compare import Comparison, match_catalog


class Probe(Comparison):
    def report(self, message):
        pass


def alter(sample, old, new):
    if sample.count(old) != 1:
        raise SystemExit(f"Revisar la fila de control {old!r}")
    return sample.replace(old, new)


def run(root, catalog, reference, direct, compiled):
    for path, content in (("matches-input", catalog), ("expected", reference),
                          ("run", direct), ("build", compiled)):
        (root / path).write_text(content)
    with ExitStack() as files:
        probe = Probe(root, files)
        probe.matches(match_catalog(root / "matches-input"))
        probe.finish()


def check(root, catalog, clean):
    run(root, catalog, clean, clean, clean)
    total = 0

    def reject(name, inputs=catalog, expected=clean, direct=clean, compiled=clean, mode=None):
        nonlocal total
        try:
            run(root, inputs, expected, direct, compiled)
        except SystemExit as error:
            message = str(error)
            if mode and not message.startswith(f"etapa 8, {mode}, caso "):
                raise
            if not message.startswith(("etapa 8,", "Catálogo de coincidencias", "No hay consultas")):
                raise
            total += 1
        else:
            raise SystemExit(f"Se aceptó una copia inválida de coincidencias, {name}")

    menu = "control-menu query 4 0"
    for name, old, new in (
        ("operación", menu, "control-menu fetch 4 0"),
        ("sujeto", menu, "control-menu query 99 0"),
        ("raíz", menu, "control-menu query 4 99"),
        ("referencia no canónica", menu, "control-menu query 04 0"),
        ("argumentos", menu, "control-menu query 4"),
        ("repetición", menu, "control-order-match query 4 0"),
        ("modo", "control-omitted compile prelude", "control-omitted compile other"),
    ):
        catalog_copy = alter(catalog, old, new)
        broken = alter(clean, old, new)
        reject(name, catalog_copy, broken, broken, broken)
    for data in ("_", "xff", "FF", "c0af", "zz"):
        first = catalog.splitlines()[0]
        case = first.split()[0]
        corrupted = f"{case} parse {data}"
        broken = alter(clean, first, corrupted)
        reject("hexadecimal o límite HTML", alter(catalog, first, corrupted), broken, broken, broken)
    reject("catálogo vacío", "")
    reject("catálogo sin salto final", catalog[:-1])
    reject("sin consultas", catalog.splitlines()[0] + "\n")
    branch = "control-order-match branch 0 1 2 2 4"
    changes = [
        ("sujeto", branch, "control-order-match branch 0 0 2 2 4"),
        ("índice", branch, "control-order-match branch 1 1 2 2 4"),
        ("orden", branch, "control-order-match branch 0 1 2 4 2"),
        ("duplicado", branch, "control-order-match branch 0 1 2 4 4"),
        ("comentario", branch, "control-order-match branch 0 1 2 3 4"),
        ("ausente", branch, "control-order-match branch 0 1 2 2 9"),
        ("cantidad", branch, "control-order-match branch 0 1 9223372036854775807"),
        ("intervalo", "control-window branch 0 0 0", "control-window branch 0 0 1 1"),
        ("unión", "control-menu union - 1 2 1 4", "control-menu union - 1 1 4"),
        ("vacía", "control-omitted-query union - 0 0", "control-omitted-query union - 1 1 1"),
        ("ramas excesivas", "control-menu query 4 0 list 3", "control-menu query 4 0 list 9223372036854775807"),
    ]
    for name, old, new in changes:
        broken = alter(clean, old, new)
        reject(name, catalog, broken, broken, broken)
    for name, broken in (
        ("sección ausente", clean.removeprefix("@matches\n")),
        ("sección vacía", "@matches\n"),
        ("truncada", clean[:-5]),
        ("falta salto final", clean[:-1]),
        ("sobrante", clean + "extra\n"),
        ("desorden", alter(clean, branch, "control-menu branch 0 0 1 1")),
        ("cantidad", alter(clean, branch, "control-order-match branch 0 1 9223372036854775807")),
    ):
        reject(name, direct=broken, mode="run")
        reject(name, compiled=broken, mode="build")
    print(f"Etapa 8, {total} copias inválidas rechazadas")


if __name__ == "__main__":
    base = Path(sys.argv[1])
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        check(Path(tmp), (base / "sample-input").read_text(), (base / "sample-output").read_text())
