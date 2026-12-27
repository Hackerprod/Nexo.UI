"""Operaciones del DOM de autor y consultas. Solo los motores deciden los aciertos."""
import argparse
import itertools
import random
import re
from pathlib import Path

SEED = 827031
OPERATORS = ("=", "~=", "|=", "^=", "$=", "*=")
FLAGS = ("", " i", " s")
STATES = "hover active focus invalid disabled checked focus-within read-only selected expanded".split()
serial = itertools.count(1)


def encode(value):
    return value.encode().hex() or "_"


def emit(*fields, label=None):
    print(label or f"m{next(serial)}", *fields)


def create(parent, value, kind="element"):
    emit(kind, parent, encode(value))


def html(source, op="parse"):
    emit(op, encode(source))


def attr(n, name, value):
    emit("set", n, encode(name), encode(value))


def compile_rule(source, mode="single", label=None):
    emit("compile", mode, encode(source), label=label)


def query(subject, root=0, label=None):
    emit("query", subject, root, label=label)


def check(source, subject, root=0, mode="single"):
    compile_rule(source, mode)
    query(subject, root)


def fixtures(aether):
    html("<ul id='menu'><li class='item'></li><!--x--><li id='save' class='item'></li></ul>")
    check("ul > li.item:nth-child(2)", 4)
    compile_rule("#menu:has(.item + #save),#save,#save", "list")
    query(4, label="control-menu")
    query(1)
    query(3, 2, "control-window")
    compile_rule("li.item,#menu", "list")
    query(4, label="control-order-match")
    check("#save,li.item,#menu,#save", 1, mode="strict")
    check("#save,?,li.item,:bad", 4, mode="list")
    compile_rule("::placeholder", "prelude", "control-omitted")
    query(1, label="control-omitted-query")
    for source, mode in (("a,?", "single"), ("?", "list"), ("li,?", "prelude"),
                         ("li,?", "strict"), ("li\0x", "strict"), ("", "prelude")):
        compile_rule(source, mode)
    view = aether / "examples/dotnet/RegistrationApp/Views"
    html((view / "RegistrationView.view.html").read_bytes().decode())
    css = (view / "RegistrationView.view.css").read_text()
    headers = re.findall(r"^([^{}\n]+)\{[ \t]*$", css, re.M)
    if len(headers) != 11 or not all(h.endswith(" ") for h in headers):
        raise SystemExit("Revisar los preámbulos de RegistrationView")
    for header in headers:
        check(header, 1, mode="prelude")


def table(path, name, size):
    text = path.read_text()
    body = text.split(f"const char*{name}[] = {{", 1)[1].split("};", 1)[0]
    names = re.findall(r'"([^"]+)"', body)
    if len(names) != size or len(set(names)) != size:
        raise SystemExit(f"Revisar {name} en {path}")
    return names


def attributes(native):
    path = native / "test_selector_attribute_values.cpp"
    names = table(path, "legacy", 46) + table(path, "ordinary", 26)
    if len(set(names)) != 72:
        raise SystemExit("Revisar las dos políticas de atributos")
    # Cada búsqueda cubre el valor original, el cambio ASCII, el fallo por
    # límite, un valor más corto y la ausencia, en elementos hermanos.
    samples = (("MiXeD", "MiXeDX"), ("pre\tMiXeD\npost", "pre MiXeDX post"),
               ("MiXeD-tail", "MiXeDX-tail"), ("MiXeD-tail", "xMiXeD"),
               ("head-MiXeD", "MiXeDx"), ("head-MiXeD-tail", "head-other-tail"))
    for op, (exact, miss) in zip(OPERATORS, samples):
        emit("new")
        for tag in ("div", "custom-widget", "div", "div", "custom-widget"):
            create(0, tag)
        for name in names:
            for i, value in enumerate((exact, exact.lower(), miss, "Mi"), 1):
                attr(i, name, value)
            for index, flag in enumerate(FLAGS):
                check(f'[{name}{op}"MiXeD"{flag}]', 1 + index)
            check(f"[{name}]", 5)
    emit("new")
    examples = ["", "-", "-X", "x-", "--", "abc-", "I", "i", "ı", "İ", "café", "cafe\u0301",
                "🙂", "a🙂b", "MiXeD", "pre\vmixed\vend", "pre\xa0mixed\xa0end", "A\0ignored"]
    examples.extend("a" + sep + "MiXeD" + sep + "b" for sep in " \t\n\f\r")
    for i, value in enumerate(examples, 1):
        create(0, "DiV")
        attr(i, "DAtA-X", value)
        attr(i, "class", value)
    for op, flag, operand in itertools.product(OPERATORS, FLAGS, ("", "-", "x", "I", "é", "🙂")):
        check(f'[DATA-x{op}"{operand}"{flag}]', 2)
    for sep in " \t\n\f\r\v\xa0":
        token = f"pre\\{ord(sep):x} mixed\\{ord(sep):x} end"
        check(f'[data-x~="{token}" i]', 16)
        check(f'[data-x~="\\{ord(sep):x} "]', 17)
    for source in (".mixed", ".MiXeD", "[class~=mixed i]", "[class~=mixed s]",
                   '[data-x~="MiXeD"]', "[data-x='café']", "[data-x='cafe\u0301']",
                   "[data-x='A']\0?", "[data-x='İ' i]", "[data-x='ı' i]", "[missing]"):
        check(source, 15)
    emit("new")
    create(0, "x:y")
    attr(1, "x:y", "a'!b")
    attr(1, "ID", "10!x")
    attr(1, "class", "a:b a:b")
    for source in (r"x\:y#\31 0\!x.a\:b.a\:b", """[x\\:y="a'!b"]""", r"[x\:y='a\'!b']"):
        check(source, 1)
    long = "Ab" * 1024
    attr(1, "title", long + "END")
    for pattern in (long + "end", "ab" * 256 + "enD", "ab" * 256 + "enn", "ab" * 1026):
        check(f'[title*="{pattern}" i]', 1)


def identities():
    emit("new")
    for i, (tag, identity) in enumerate(itertools.product(("INPUT", "input", "DiV", "x-Ä", "x-ä"), "Ii"), 1):
        create(0, tag)
        for name, value in (("ID", identity), ("class", identity), ("TYPE", "I"), ("data-x", "I")):
            attr(i, name, value)
    create(0, "")
    create(0, "*")
    for source in ("input", "INPUT", "div", "x-Ä", "x-ä", "#I", "#i", ".I", ".i", "input#I", "input.I",
                   "*", r"\*", "#I#I", "#I#i", ".I.I", ":first-of-type", "[type=i i]", "[type=i]",
                   "[type=i s]", "[type=I s]", "[class=i i]", "[data-x=i]", "input:is([type=I s])::before"):
        check(source, 1)
    for op, flag in itertools.product(OPERATORS, FLAGS):
        check(f"[type{op}i{flag}]", 2)
    for source in ("div::before", "div::after", "div::first-letter", "::before", ":is(::before)",
                   ":where(div::after)", ":is()", ":not(:where())", ":has(:is(::before))"):
        check(source, 5)
    check("div::-webkit-scrollbar,div::-webkit-scrollbar:vertical,div::-webkit-scrollbar:horizontal",
          5, mode="prelude")
    check("::before,::after,::first-letter,::-webkit-scrollbar", 12, mode="prelude")
    check(":is(?,:where(.I),:hover),:where(:bad),:not(:has(*))", 11, mode="list")
    html("<html><body><InPuT id='I' class='I' TYPE='I'></body></html>")
    compile_rule("INPUT[type=i],input[type=i i],#I.I,#i,.i,input:is([type=i s]),input:is([type=I s])::before", "list")
    for value in ("I", "i", "I"):
        attr(3, "TYPE", value)
        query(3)
    emit("new")
    create(0, "form")
    masks = [0, 2**31, 2**32 - 1, 5, 16 | 128, 1 | 2 | 4 | 64] + [1 << n for n in range(10)]
    for i, mask in enumerate(masks, 2):
        create(1, "input")
        emit("state", i, mask)
    attr(2, "disabled", "")
    for state in STATES + ["enabled", "read-write", "enabled:read-write", "hover:focus", "focus-within:focus",
                           "enabled:disabled", "checked:selected:expanded", "read-write:read-only"]:
        check(f":{state}", 1)
    check("input:disabled:not([disabled]),[disabled]:enabled,form:focus-within,input:focus", 2, mode="strict")


def structural(native):
    emit("new")
    check("*", 0)
    check(":not(.absent)", 0)
    create(0, "div")                     # 1
    create(1, "", "text")              # 2
    create(1, "x", "comment")          # 3
    create(3, "i")                       # 4
    create(2, "i")                       # 5
    create(2, "b")                       # 6
    create(0, "html")                    # 7
    create(0, "section")                 # 8
    create(8, " ", "text")             # 9
    create(0, "section")                 # 10
    create(10, " ", "comment")         # 11
    create(0, "section")                 # 12
    create(12, "", "text")             # 13
    create(12, "i")                      # 14
    for n in (1, 4, 5, 6, 7, 8, 10, 12, 14):
        attr(n, "id", "same")
        attr(n, "class", "item")
    for source in ("*", ":root", ":empty", ":not(:empty)", ":first-child", ":last-child", ":only-child",
                   ":first-of-type", "div i", "div > i", "div:has(i)", "i + b", "i ~ b", ":not(.absent)"):
        compile_rule(source)
        for subject, root in ((0, 0), (2, 2), (3, 3), (5, 2), (4, 4)):
            query(subject, root)
    path = native / "test_selector_edge_children.cpp"
    matrix = path.read_text().split("for (const char* source : {", 1)[1].split("})", 1)[0]
    sources = re.findall(r'"([^"]+)"', matrix)
    if len(sources) != 37:
        raise SystemExit("Revisar la matriz de posiciones")
    for source in sources:
        check(source, 4)
    compile_rule(":root,:first-child,:last-child,:only-child,:first-of-type,:nth-child(1),:empty,:has(*)", "list")
    emit("detach", 12, 14)
    query(14, 14)
    query(14)
    emit("detach", 0, 1)
    query(1, 1)
    query(4, 3)
    query(1)
    emit("append", 7, 1)
    query(1)
    html("<body><section><i></i></section></body>")
    for source in (":has(section > i)", ":has(body i)", ":has(i)", ":has(:is(body i))",
                   ":has(:where(section > i))", ":has(:not(body i))", ":has(:has(i))",
                   ":has(:is(:has(i)))", ":has(section i,i)", ":not(:has(section i))", ":has(:is(::before))"):
        check(source, 2)
    compile_rule(":has(> i)")
    check(":has(> i)", 2, mode="prelude")
    html("<a id='x'><b id='x'><b><c id='target'></c></b></b></a>")
    for source in ("a > b c", "a b > c", "#x c", "#none c", "#target c", "#x #x c", "#x#x c",
                   "b:has(b > c)", "b:has(a c)", "b:has(a c,b c)", "a:has(b:has(b c))", ":has(b c)"):
        compile_rule(source)
        query(4)
        query(4, 4)
        query(2, 2)
    html("<p><a></a>x<!--x--><b></b><b></b><c><d><e></e></d></c></p>")
    for source in ("a + b ~ c", "a ~ b + c", "p > a + b ~ c e", "a + b + b + c > d e",
                   "p:has(a + b ~ c e)", "p:has(a ~ c)", "p:has(b ~ c > d > e)",
                   "p:has(a + b ~ c:has(d > e))", "a:has(a ~ c)", "b:has(b + c)",
                   "c:has(p e,d e)", "p:has(:not(:where(p e)) ~ c)", ":has(:is(a ~ c) > d)"):
        compile_rule(source)
        query(1)
        query(7, 7)
        query(9, 8)


def positions():
    emit("new")
    create(0, "p")
    for n in range(14):
        create(1, "i")
    for expression in ("0", "-1", "1", "5", "odd", "even", "n", "-n", "2n-3", "-3n+12",
                       "4n+3", "-3n-1", "0n+2", "+0n-1", "2147483647", "-2147483648",
                       "2147483647n-2147483648", "-2147483648n+3", "-2147483648n-2147483648",
                       "3n-2147483648", "2147483647n-2147483646"):
        check(f"i:nth-child({expression})", 2)
    for count in (127, 128, 129, 257):
        emit("new")
        create(0, "p")
        # El primer intervalo tiene count hijos totales. El segundo tiene
        # count elementos, con blancos y comentarios entre ellos.
        for end in (count, 2 * count - 1):
            for i in range(0 if end == count else count, end):
                if i % 2:
                    create(1, " ", "text" if i % 4 == 1 else "comment")
                else:
                    create(1, ("i", "I", "Ä", "ä")[i // 2 % 4])
            ids = list(range(2, end + 2, 2))
            compile_rule(":first-child,:last-child,:first-of-type,:nth-child(even),* + *,i ~ *", "list")
            for node in (ids[0], ids[len(ids) // 2], ids[-1]):
                query(node, 1)
                query(node, node)


def edits():
    html("<p><i class='x'></i><I></I><b></b></p><q><i></i></q>")
    compile_rule("i.x:hover,i:first-of-type,i:first-child,i:last-child,p:has(i + b),q > i,#top i", "list")
    query(2)
    attr(1, "ID", "top")
    query(2)
    emit("state", 2, 1)
    query(2)
    emit("append", 1, 2)
    query(3)
    emit("cycle", 2, 1)
    emit("unrelated", 5, 2)
    query(3)
    emit("detach", 1, 3)
    query(3)
    query(3, 3)
    emit("append", 5, 3)
    query(3)
    emit("append", 1, 6)
    query(6)
    attr(2, "class", "z")
    query(2)
    query(2)
    query(6, 1)
    html("<q><i></i></q><p id='top'><i></i></p>", "replace")
    query(2)
    html("<q><i></i><i></i></q>")
    query(3)


def random_branch(rng):
    atom = rng.choice(("*", ".x", "i", "b", "#x", "[type=i]", ":first-child", ":empty",
                       ":not(.x)", ":is(b,i)", ":has(i)", ":where(.x, :checked)", ":nth-child(2n+1)",
                       ":last-child", ":only-child", ":first-of-type", ":" + rng.choice(STATES)))
    for _ in range(rng.randrange(3)):
        atom = rng.choice(("a", "*", ":not(b)", ".x", "#x", "i", ":is(*,x)")) + rng.choice((" ", "+", ">", "~")) + atom
    return atom


def random_queries():
    rng = random.Random(SEED)
    for tree in range(100):
        emit("new")
        create(0, "a")
        elements = [1]
        # Solo los nodos 1..8 reciben hijos. Las hojas 9..12 se pueden
        # trasladar a cualquiera de esos padres sin formar ciclos.
        for i in range(2, 13):
            parent = rng.randrange(1, min(i, 9))
            if i in (4, 7):
                create(parent, " ", rng.choice(("text", "comment")))
            else:
                create(parent, rng.choice(("a", "b", "i", "I", "div")))
                elements.append(i)
                attr(i, rng.choice(("id", "class", "TYPE")), rng.choice(("x", "I", "i")))
                emit("state", i, rng.randrange(1024))
        for j in range(32):
            index = 32 * tree + j
            if j % 4 == 0:
                emit("state", rng.choice(elements), rng.randrange(2**32))
            elif j % 4 == 1:
                attr(rng.choice(elements), "class", rng.choice(("x", "X", "x y", "")))
            elif j % 4 == 2:
                emit("append", rng.randint(1, 8), rng.randint(9, 12))
            mode = ("single", "strict", "prelude", "list")[j % 4]
            head = random_branch(rng)
            if j == 0:
                head, mode = "*", "single"
            if j == 1:
                head, mode = "missing", "single"
            # La condición de ID distingue todas las fuentes sin alterar
            # el predicado aleatorio de cada una.
            source = f"{head}:not(#never-{index})"
            if mode != "single":
                source += "," + random_branch(rng)
            compile_rule(source, mode)
            query(rng.choice(elements), rng.choice((0, 0, rng.randint(1, 12))), f"random-{index}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--aether", type=Path, required=True)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    native = args.aether / "native/tests"
    fixtures(args.aether)
    attributes(native)
    identities()
    structural(native)
    positions()
    edits()
    if args.stress:
        random_queries()


if __name__ == "__main__":
    main()
