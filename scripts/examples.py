"""Ejecuta los ejemplos publicados con una copia aislada del paquete Nexo."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
examples = re.findall(r"^```nexo\n(.*?)^```$", (root / "README.md").read_text(), re.M | re.S)
expected = ["20.0 8.0 160.0 64.0", "0..<2 110.0 80.0", "192.0", "1.0 0.25 1.0 0.0", "Guardar true false",
            "Café & té 2 false", "true 1 save 1 1 2", "true 2 true"]
if len(examples) != len(expected):
    raise SystemExit("Revisar el número de ejemplos Nexo del README")

with tempfile.TemporaryDirectory() as tmp:
    package = Path(tmp) / "Nexo.UI"
    consumer = Path(tmp) / "demo"
    package.mkdir()
    consumer.mkdir()
    shutil.copy(root / "nexo.toml", package)
    for module in root.glob("*.n"):
        shutil.copy(module, package)
        for source in module.with_suffix("").rglob("*.n"):
            destination = package / source.relative_to(root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, destination)
    (consumer / "nexo.toml").write_text('''[package]
name = "demo"
version = "0.1.0"
root = "main.n"

[dependencies]
ui = { path = "../Nexo.UI" }
''')
    modules = []
    calls = []
    for index, code in enumerate(examples, 1):
        # Comprobar cada consumidor exactamente como se publica. Construir
        # los módulos solo después de las ocho comprobaciones individuales.
        (consumer / "main.n").write_text(code)
        subprocess.run(["nexo", "check"], cwd=consumer, check=True)
        name = f"example{index}"
        call = "Main()?;" if "fn Main() -> Result" in code else "Main();"
        wrapper = f"\npub fn Run() -> Result<(), I64> with unrestricted {{\n    {call}\n    return Ok(());\n}}\n"
        modules.append((name, code + wrapper))
        calls.append(f"    {name}.Run()?;")
    for name, source in modules:
        (consumer / f"{name}.n").write_text(source)
    main = [*(f"mod {name};" for name, _ in modules), "", "fn Main() -> Result<(), I64> {",
            *calls, "    return Ok(());", "}"]
    (consumer / "main.n").write_text("\n".join(main) + "\n")
    direct = subprocess.check_output(["nexo", "run", "--no-hot"], cwd=consumer)
    subprocess.run(["nexo", "build", "-o", "example"], cwd=consumer, check=True)
    compiled = subprocess.check_output(["./example"], cwd=consumer)
    for mode, result in (("run", direct), ("build", compiled)):
        lines = result.splitlines(keepends=True)
        if len(lines) != len(expected):
            raise SystemExit(f"README {mode}, número de líneas incorrecto: {lines}")
        for index, (line, output) in enumerate(zip(lines, expected), 1):
            if line != (output + "\n").encode():
                raise SystemExit(f"README {index}, {mode}, esperado [{output}], resultado [{line}]")
            print(f"README {index} aislado, {mode}, {output}")

    # La privacidad y la propiedad se comprueban desde el consumidor.
    invalid = [
        ("NX-E0201", '''use ui.dom;
fn Main() {
    let d = dom.NewDocument();
    let copy = d;
    Print("{dom.Version(d)} {dom.Version(copy)}");
}
'''),
        ("NX-E1308", '''use std.arena;
use ui.dom;
fn Main() {
    var storage = arena.New<I64>();
    let owner = edit storage.Insert(0);
    let fake = dom.Node(owner, 0);
    Print(dom.IsValid(dom.NewDocument(), fake));
}
'''),
        ("NX-E1308", '''use ui.dom;
fn Main() {
    var d = dom.NewDocument();
    dom.html.Fill(edit d, "x");
}
'''),
        ("NX-E1308", '''use ui.selector;
fn Main() {
    let fake = selector.Selector(0, 0);
    Print(selector.StepCount(fake));
}
'''),
    ]
    for code, source in invalid:
        (consumer / "main.n").write_text(source)
        check = subprocess.run(["nexo", "check"], cwd=consumer, capture_output=True, text=True)
        if check.returncode == 0 or code not in check.stdout + check.stderr:
            raise SystemExit(f"Falta rechazo {code}: {check.stdout}{check.stderr}")
        print(f"Rechazo esperado del consumidor aislado, {code}")
