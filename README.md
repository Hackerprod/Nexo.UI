# Nexo.UI

Biblioteca en Nexo puro para calcular [geometría y espacios de una caja](PLAN.md), resolver [Flexbox en el eje principal](docs/etapas/02-flex-plan.md), analizar [longitudes CSS y `calc()`](docs/etapas/03-longitudes-plan.md) y [colores CSS](docs/etapas/04-color-plan.md), editar el [DOM](docs/etapas/05-dom-plan.md), [analizar HTML](docs/etapas/06-html-plan.md), [compilar selectores CSS](docs/etapas/07-selectores-plan.md) y [evaluarlos sobre el DOM](docs/etapas/08-coincidencias-plan.md). La aplicación aporta las medidas intrínsecas, el orden de los hijos y el contexto de resolución. La cascada, la colocación en pantalla y el dibujo quedan fuera de estas ocho etapas.

## Uso local

Con el proyecto consumidor y `Nexo.UI` en carpetas hermanas, añade esta dependencia al `nexo.toml` del consumidor.

```toml
[dependencies]
ui = { path = "../Nexo.UI" }
```

Este programa calcula el rectángulo interior de una caja con un relleno horizontal del 10 % por lado y 8 px arriba y abajo.

```nexo
use ui.box;
use ui.css;
use ui.css.Length;

fn Main() {
    let r = ui.Rect(F32(0), F32(0), F32(200), F32(80));
    let c = css.Context(r.Width, F32(16), F32(16), F32(800), F32(600), U32(4));
    let x = Length.Percent(F32(10));
    let y = Length.Px(F32(8));
    let padding = box.Resolve(box.Edges(x, y, x, y), c, false);
    let inner = ui.Deflate(r, padding);
    Print("{inner.X} {inner.Y} {inner.Width} {inner.Height}");
}
```

Ejecuta `nexo run` desde el consumidor. El origen esperado es (20, 8) y el tamaño es 160 × 64. El último argumento de `Context` expresa la escala en cuartos. Con 4, cada píxel conserva su valor. Solo se escala la parte absoluta de una longitud.

## Flexbox en el eje principal

Este programa reparte 200 px entre dos hijos y una separación de 10 px. Las bases suman 140 px. El primer hijo recibe los 50 px libres porque es el único con crecimiento positivo.

```nexo
use ui.flex;
use ui.flex.Basis;
use ui.flex.Error;

fn Main() {
    var first = flex.NewItem(Basis.Content(F32(60)));
    first.Grow = F32(1);
    let second = flex.NewItem(Basis.Length(Some(F32(80)), F32(50)));
    match flex.Resolve([first, second], Some(F32(200)), F32(10), false) {
        Ok(result) => {
            let line = result.Lines[0];
            Print("{line.Start}..<{line.End} {result.Items[0].Target} {result.Items[1].Target}");
        },
        Err(Error.NonFiniteHypothetical) => {
            Print("Hay una medida no finita");
        }
    }
}
```

La salida es `0..<2 110.0 80.0`. Cada línea delimita un intervalo de índices en el orden de entrada, con el extremo final excluido. `HypotheticalOuter` suma los tamaños hipotéticos, los márgenes y las separaciones de esa línea antes del reparto.

- Usa píxeles ya resueltos en `F32` para las medidas de caja de borde. `Decoration` suma relleno y borde. `Margins` suma los márgenes explícitos con su signo. Los factores `Grow` y `Shrink` carecen de unidad y empiezan en 0 y 1.
- `BaseSize` usa el tamaño especificado en `Basis.Auto` o la medida resuelta en `Basis.Length`. Si faltan o no son finitos, usa el contenido. Entrega `None` para una longitud indefinida, incluso si existe un valor provisional.
- Con `Min = None` se usa `AutomaticMinimum(item.AutoMin)`. Un contenedor desplazable tiene mínimo automático cero. `Max = None` deja libre el límite superior. El tamaño hipotético y el objetivo se ajustan a los límites y a la decoración. `InnerBase` conserva la base menos la decoración y puede ser negativa.
- `Resolve` admite una lista vacía. Con espacio disponible `None` o no finito, todos los hijos presentes quedan en una línea con objetivos iguales a sus bases y `Frozen = false`. Los márgenes no finitos cuentan como cero. El reparto de márgenes automáticos y el eje transversal quedan a cargo del consumidor.
- `HypotheticalSize` devuelve `Err(Error.NonFiniteHypothetical)` si la base recibida, la decoración o el contenido del mínimo automático no son finitos, o si un límite o sugerencia opcional es infinito. En esos opcionales `Some(NaN)` equivale a `None`. `Resolve` valida las bases después de resolverlas y propaga cualquier error sin devolver resultados parciales.

## Longitudes CSS y `calc()`

El análisis conserva las unidades hasta que se conoce el contexto. En este ejemplo el 50 % de 400 px menos 8 px da `192.0`.

```nexo
use ui.css;

fn Main() {
    let c = css.Context(F32(400), F32(16), F32(16), F32(1280), F32(720), U32(4));
    match css.ParseLength("calc(50% - 8px)") {
        Some(length) => {
            match css.Resolve(length, c) {
                Some(px) => {
                    Print(px);
                },
                None => {
                    Print("Longitud automática o fuera de rango");
                }
            }
        },
        None => {
            Print("Longitud inválida");
        }
    }
}
```

- `ParseLength(text)` acepta `auto` en minúsculas, un literal o un `calc()` dimensional. Un literal sin unidad se interpreta como píxeles. Un resultado numérico como `calc(0)` se rechaza. `None` indica fallo y `Some(Length.Auto)` es un análisis válido. Tanto esta función como `ParseLengthWith(text, allowNestedCalc)` leen hasta el primer byte NUL.
- `ParseNumericLiteral(text)` conserva el tipo en `Value`, como `Numeric.Number(F64)` o `Numeric.Dimension(Length)`. `Original` guarda el valor en `F64` previo a la conversión a `F32`. Por ejemplo, `-1e-46px` conserva un original negativo aunque se guarde como −0 px. Cada propiedad puede aplicar sus propios límites después del análisis.
- `LengthFromUnit(ident, value)` exige un identificador completo sin recortar y un `F32` finito. Reconoce `px`, `em`, `rem`, `vw`, `vh`, `vmin` y `vmax` sin distinguir mayúsculas ASCII. Las cuatro unidades de ventana admiten los prefijos `d`, `s` y `l`. Los analizadores admiten también `%` pegado al número.
- `ParseCalc(text, allowNestedCalc)` requiere la llamada completa y conserva números en `F64` o dimensiones en `Length.Linear`. Las operaciones redondean cada coeficiente a `F32` en cada paso. `vmin` y `vmax` y sus alias quedan fuera de `calc()`. Esta función, `ParseNumericLiteral` y `LengthFromUnit` usan el texto completo, incluido cualquier NUL.

Se admiten paréntesis de agrupación. Para aceptar llamadas anidadas a `calc()`, usa `true` en `ParseCalc` o `ParseLengthWith`. `ParseLength` deja desactivado ese anidamiento. Los operadores binarios `+` y `-` necesitan blancos CSS a ambos lados. Los comentarios pueden separar tokens de la expresión, pero sus blancos internos no cuentan. Solo se suman o restan valores de la misma clase. Para multiplicar hace falta al menos un número y para dividir se exige un divisor numérico distinto de cero. Los literales admiten punto decimal, signo y exponente. Se rechazan los valores no finitos y se sigue el comportamiento de glibc en el límite inferior de `F64`, detallado en el [plan de análisis](docs/etapas/03-longitudes-plan.md).

## Colores CSS y `currentColor`

Usa `ui.RgbaFromBytes(r, g, b, a)` para convertir cuatro bytes a canales `R`, `G`, `B` y `A` en `F32` entre 0 y 1. El alfa se conserva por separado. Por ejemplo, `#f000` tiene rojo 1 y alfa 0. Los tres analizadores devuelven `None` ante una entrada inválida. `transparent` es un color concreto válido.

| Entrada | Cuándo usarla | Límites del texto |
| --- | --- | --- |
| `css.ParseRgba(text)` | Para obtener un `ui.Rgba` concreto. | Lee hasta el primer NUL. Omite solo espacios y tabuladores iniciales. Deben quedar de 1 a 127 bytes UTF-8, sin recorte final. |
| `css.ParseLegacyRgbaStrict(text)` | Para exigir `rgba(r,g,b,a)` con cuatro valores y comas. | Rechaza NUL. Admite blancos CSS y comentarios cerrados alrededor de la función. Solo la función cuenta para el máximo de 127 bytes. |
| `css.ParseColor(text)` | Para conservar `css.Color.CurrentColor` o un `css.Color.Concrete` hasta la resolución. | Lee hasta el primer NUL, recorta espacio, tabulador, CR y LF en ambos extremos y admite el símbolo o un color concreto de hasta 127 bytes. |

El ejemplo resuelve un fondo primero para un elemento con texto rojo al 25 % de alfa y después para un descendiente con texto azul de alfa cero. Imprime `1.0 0.25 1.0 0.0`.

```nexo
use ui.css;

fn Main() {
    let blue = ui.RgbaFromBytes(0, 0, 255, 0);
    let red = css.ParseRgba("rgb(255 0 0 / 25%)").Or(blue);
    match css.ParseColor("currentColor") {
        Some(background) => {
            let parent = css.ResolveColor(background, red);
            let child = css.ResolveColor(background, blue);
            Print("{parent.R} {parent.A} {child.B} {child.A}");
        },
        None => {
            Print("Color inválido");
        }
    }
}
```

Para fondos, bordes y sombras, aporta el color de texto final del elemento, incluidos los cambios de `text-fill-color` y su alias. Para `color: currentColor`, aporta el color de partida, normalmente heredado. La resolución copia los cuatro canales del valor concreto o del contexto, sin aplicar opacidad. Un concreto igual al color del padre conserva su valor aunque cambie el contexto.

Se admiten los 148 nombres CSS, `transparent`, las cuatro formas hexadecimales y `rgb`, `rgba`, `hsl` y `hsla`. Se ignoran mayúsculas ASCII. Con comas, los tres componentes RGB deben usar todos números o todos porcentajes. Sin comas se admiten mezclas, `none` como cero y alfa opcional tras `/`. En HSL el tono admite grados sin unidad o `deg`, `grad`, `rad` y `turn`. La saturación y luminosidad se miden sobre 100 y, con comas, requieren `%`. La parte numérica de un porcentaje ocupa como máximo 31 bytes.

Los canales de las funciones se redondean directamente a `F32` antes de escalar y recortar. Se conservan los subnormales finitos y se rechazan los desbordamientos. El tono se convierte a grados en `F64` y se reduce a un giro antes de pasar a `F32`. Las reglas completas y los límites de la etapa están en el [plan de color](docs/etapas/04-color-plan.md).

## Documento y árbol DOM

El [módulo `ui.dom`](docs/etapas/05-dom-plan.md) permite construir y editar documentos a mano. El ejemplo busca un botón por ID, cambia su clase y lo separa del documento. Imprime `Guardar true false`. El nodo y su texto siguen disponibles tras la separación.

```nexo
use ui.dom;

fn Main() -> Result<(), I64> {
    var d = dom.NewDocument();
    let root = dom.Root(d);
    let button = dom.CreateElement(edit d, "BUTTON");
    let text = dom.CreateText(edit d, "Guardar");
    dom.SetAttribute(edit d, button, "ID", "save").OrErr(1)?;
    dom.AppendChild(edit d, button, text).OrErr(1)?;
    dom.AppendChild(edit d, root, button).OrErr(1)?;
    let found = dom.ElementById(d, "save").OrErr(1)?;
    dom.SetAttribute(edit d, found, "class", "primary").OrErr(1)?;
    dom.RemoveChild(edit d, root, found).OrErr(1)?;
    let label = dom.TextContent(d, text).OrErr(1)?;
    Print("{label.Value} {dom.HasClass(d, found, "primary")} {dom.IsConnected(d, found)}");
    return Ok(());
}
```

Cada `Document` es dueño de todos sus nodos, incluidas las ramas separadas. Préstalo con `view` para leer o `edit` para cambiarlo y usa `move` para transferir la propiedad. Al terminar su vida se libera el bosque completo. Los identificadores `Node` se pueden copiar, comparar y usar como claves de mapa. Siguen siendo válidos al mover el documento o reordenar el árbol. `IsValid` comprueba la pertenencia al documento y `IsConnected` exige además un camino hasta su raíz.

| Operación | Resultado |
| --- | --- |
| `NewDocument`, `Root`, `Version` | Documento vacío, raíz de tipo `Kind.Document` y versión 0. La edición manual mantiene esa versión. |
| `CreateElement`, `CreateText`, `CreateComment` | Nuevo nodo sin padre. `NodeKind` distingue `Element`, `Text` y `Comment`. `StyleNodeId` da 0 para la raíz y números consecutivos desde 1 por orden de creación, independientes del atributo `id`. |
| `Parent`, `ChildCount`, `Child`, `IndexInParent` | Navegación en tiempo constante. Las posiciones empiezan en 0 e incluyen textos y comentarios. Un índice fuera de rango devuelve `None`. |
| `AppendChild`, `RemoveChild` | Mover al final, incluso dentro del mismo padre, o separar un hijo directo conservando su rama. Se admite cualquier tipo de padre. |
| `DocumentElement`, `Body`, `ElementById` | El primer `html` directo o, en su defecto, el primer hijo de la raíz. Para `body` o un ID exacto y no vacío, el primer elemento conectado en preorden actual. |
| `TextContent`, `TagName` | Texto propio, vacío en documento y elemento, y etiqueta solo para elementos. |
| `SetAttribute`, `Attribute`, `HasAttribute` | Asignar o sustituir por nombre, leer y comprobar presencia. Se admiten nombres y valores vacíos. `AttributeCount`, `AttributeName` y `AttributeValue` enumeran por nombre canónico en orden de bytes UTF-8. |
| `HasClass` | Token completo no vacío y sensible a mayúsculas. Solo separan espacio, tabulador, LF, FF y CR. |
| `IsRequired`, `IsDisabled`, `IsFocusable`, `CheckableKind` | Los dos primeros comprueban presencia. Son enfocables `input`, `button`, `textarea`, `select` y los elementos con `tabindex`, aun deshabilitados. Para `input` se reconoce el tipo `Checkbox` o `Radio` sin recortar blancos e ignorando mayúsculas ASCII. |
| `State`, `SetState` | Leer o reemplazar los 32 bits de cualquier nodo. `SetState` indica si cambiaron. Combina `StateNone`, `StateHover`, `StateActive`, `StateFocus` y `StateInvalid` con `BitOr`. |

Todas las entradas de texto terminan en el primer NUL. Solo se convierten A–Z a minúsculas en nombres de etiqueta y atributo. Las operaciones de edición manual conservan literalmente los valores, incluidos blancos, saltos de línea y entidades. Las consultas de cadenas dan `Option<Shared<String>>`. El valor en `.Value` sigue disponible al sustituir el atributo o liberar el documento. `None` indica ausencia, incluso cuando una cadena vacía sería válida.

Un identificador ajeno da `None`, cero en las cuentas y `false` en los predicados. Lo mismo ocurre al consultar propiedades exclusivas de elemento en los demás tipos. Los errores de edición son `Error.InvalidNode`, `NotElement`, `RootAsChild`, `Cycle` y `NotChild`. Los rechazos dejan el bosque intacto. Todas las operaciones garantizan `no_io`. Las consultas, `SetState` y `RemoveChild` garantizan además `no_alloc`.

Este árbol solo contiene nodos del autor. Los pseudo-elementos generados y los envoltorios de distribución quedan para etapas posteriores.

## Analizar y reemplazar HTML

El [analizador de HTML](docs/etapas/06-html-plan.md) construye el mismo tipo de documento que se puede editar a mano. El ejemplo guarda el texto del primer hijo antes de reemplazar el árbol. Imprime `Café & té 2 false`.

```nexo
use ui.dom;

fn Main() -> Result<(), I64> {
    var d = dom.ParseHtml("<p ID='pedido'>Caf&eacute; &amp; té</p>");
    let item = dom.ElementById(d, "pedido").OrErr(1)?;
    let child = dom.Child(d, item, 0).OrErr(1)?;
    let label = dom.TextContent(d, child).OrErr(1)?;
    dom.ReplaceHtml(edit d, "<p id='pedido'>Agua</p>");
    Print("{label.Value} {dom.Version(d)} {dom.IsValid(d, item)}");
    return Ok(());
}
```

- `ParseHtml(source)` devuelve por transferencia un documento en versión 1. `ReplaceHtml(edit d, source)` sustituye todo su contenido y suma una versión, incluso con la misma fuente, una cadena vacía o una etiqueta incompleta. La edición ordinaria conserva esa versión. Ambas funciones garantizan `no_io`.
- Al reemplazar, vuelve a obtener `Root(d)`. Se conservan sus 32 bits de estado. Los demás nodos nuevos empiezan sin bits activos y los números de estilo vuelven a empezar en 1. Los identificadores anteriores, incluida la raíz y las ramas separadas, pasan a ser inválidos. Editar con ellos da `Error.InvalidNode`. Las cadenas `Shared<String>` obtenidas antes siguen disponibles aunque cambie la fuente o se libere el documento.
- Se lee UTF-8 hasta el primer NUL. CRLF y CR se convierten en LF antes de reconocer las marcas. Se decodifican una vez las referencias numéricas y los 251 nombres admitidos por AetherUI con punto y coma en texto, atributos, `title` y `textarea`. Los comentarios, `style` y `script` conservan las referencias literales. En `pre`, `listing` y `textarea` se omite como máximo un LF inicial elegible.
- En una apertura gana el primer atributo de cada nombre canónico. `SetAttribute` permite sustituirlo después. La barra de `<x a=b/>` pertenece al valor. En `<x a=b />` cierra el elemento. Una apertura truncada se descarta completa. El analizador conserva los nodos ya confirmados y admite varios hijos directos de la raíz.
- Se reproduce el subconjunto de AetherUI, con clasificación ASCII explícita. No se añaden envoltorios implícitos, no se ejecutan scripts y no se sanea el contenido. No ofrece conformidad HTML5 completa ni recuperación ante el agotamiento de memoria.

## Compilar selectores CSS

El [módulo `ui.selector`](docs/etapas/07-selectores-plan.md) prepara los selectores para su lectura de derecha a izquierda. El ejemplo entrega el texto previo a la llave de una regla. AetherUI admite `::placeholder` en el preámbulo y omite esa rama. La primera rama conserva el ID del botón, su especificidad y el enlace al formulario. El programa imprime `true 1 save 1 1 2`.

```nexo
use ui.selector;

fn Main() -> Result<(), I64> {
    let report = selector.CompilePrelude("form > button#save.primary, input::placeholder ");
    let list = report.Selectors.OrErr(1)?;
    let button = selector.At(list, 0).OrErr(1)?;
    let info = selector.Info(button);
    let id = info.Anchor.Id.OrErr(1)?;
    let spec = info.Specificity;
    Print("{report.Discarded} {selector.Count(list)} {id.Value} {spec.Ids} {spec.Classes} {spec.Types}");
    return Ok(());
}
```

| Entrada | Resultado y tratamiento de errores |
| --- | --- |
| `Compile(source)` | `Option<Selector>` para una sola rama completa. Solo esta entrada guarda en `Info(s).Source` el texto efectivo, incluidos comentarios y blancos. |
| `CompileList(source)` | `Report` con las ramas válidas en orden, incluidas las repetidas. Exige al menos una. |
| `CompilePrelude(source)` | `Report` para una regla completa. Un error invalida la lista entera. Se omiten las ramas admitidas sin soporte de evaluación. Si todas son omitibles, hay una lista válida vacía. |
| `CompileStrictProfile(source)` | `Option<SelectorList>` del perfil H5. Exige listas válidas y no vacías en todos los niveles. Rechaza NUL, más de 65 536 bytes UTF-8 o más de 32 funciones lógicas anidadas por ruta. |
| `ProfileSupported(source)` | `Bool` que indica si la compilación estricta tiene éxito. |

Las tres primeras entradas leen hasta el primer NUL y carecen de los límites de bytes y profundidad del perfil. Una fuente efectiva de longitud cero falla sin descartar ramas. `Report.Selectors = None` indica fallo sin resultado parcial. `Discarded` señala cualquier rama omitida o inválida visitada, incluso dentro de otra rama o si se rechaza la lista. Salvo en el perfil estricto, `:is` y `:where` se recuperan localmente y conservan el argumento aunque esté vacío. `:not` y `:has` exigen una lista íntegra y prohíben pseudo-elementos en sus argumentos. En un preámbulo, un `:has` relativo como `:has(> img)` puede volver omitible la rama tras validarla.

- `Count` y `At` recorren las ramas. `StepCount` y `StepAt` recorren cada selector desde el sujeto en la posición 0. `Relation` indica el combinador hacia el paso siguiente y acaba en `Combinator.End`. `TypeName` da `None` tanto para el universal como para un tipo ausente.
- Cada paso conserva las categorías en su orden original. Usa `IdCount` y `IdAt`, `ClassCount` y `ClassAt`, `AttributeCount` y `AttributeAt`, `PseudoCount` y `PseudoAt`. Los índices son `I64` desde cero y los accesos fuera de rango devuelven `None`. `Attribute` distingue valor ausente, valor vacío, operador, modo de comparación de mayúsculas y política HTML predeterminada. `Pseudo` conserva el bit de estado, el par An+B o la lista anidada cuando corresponde.
- `Info` devuelve el pseudo-elemento terminal, el calificador de barra, las dependencias `Dep…`, la especificidad y el anclaje. `Compare` ordena primero por IDs, luego por clases y después por tipos. `:where` suma cero y las demás funciones lógicas suman la mayor terna conservada. Las dependencias combinan todas las ramas conservadas, incluidas las de `:where`. El anclaje reúne el primer ID directo, la primera clase directa y el tipo del sujeto. `IsUniversal` exige que falten las tres claves.
- La compilación garantiza `no_io`. Las consultas de metadatos y pasos garantizan además `no_alloc` y tienen coste constante. `SelectorList`, `Selector` y `Step` son referencias opacas copiables. Una sola referencia retiene toda la compilación, incluidas las ramas hermanas. Los textos `Shared<String>` se leen con `.Value` y sobreviven a la liberación del resultado. Modificar una copia con `PrepareUnique` conserva los datos originales.

La lectura sigue el subconjunto de AetherUI. Solo se convierten A–Z a minúsculas en tipos, nombres de atributo y pseudos. Se conservan las mayúsculas en IDs, clases y valores. Los caracteres Unicode se guardan sin normalización. La compilación es iterativa, sin recursión por nivel lógico. La creación de contenido generado, las hojas completas y la cascada quedan fuera de esta API.

## Evaluar selectores sobre el DOM

Con [estas consultas](docs/etapas/08-coincidencias-plan.md) puedes comprobar un elemento concreto o buscar los anfitriones de una o varias ramas. Este menú contiene un comentario entre los dos elementos de la lista. `save` sigue siendo el segundo elemento y su hermano anterior cumple `.item`. La unión devuelve `menu` y `save`, en ese orden, aunque `#save` aparezca dos veces. El programa imprime `true 2 true`.

```nexo
use ui.dom;
use ui.selector;

fn Main() -> Result<(), I64> {
    let d = dom.ParseHtml("<ul id='menu'><li class='item'></li><!--x--><li id='save' class='item'></li></ul>");
    let menu = dom.ElementById(d, "menu").OrErr(1)?;
    let save = dom.ElementById(d, "save").OrErr(1)?;
    let item = selector.Compile("ul > li.item:nth-child(2)").OrErr(1)?;
    let rules = selector.CompileList("#menu:has(.item + #save),#save,#save").Selectors.OrErr(1)?;
    let hit = selector.Matches(d, save, item);
    let nodes = selector.FindAllAny(d, dom.Root(d), rules);
    Print("{hit} {nodes.Len()} {nodes == [menu, save]}");
    return Ok(());
}
```

| Consulta en `ui.selector` | Resultado |
| --- | --- |
| `Matches(d, n, s)` | `Bool` para un `Selector`. |
| `MatchesAny(d, n, list)` | `Bool` para la disyunción de una `SelectorList`. |
| `FindAll(d, root, s)` | `List<dom.Node>` con los anfitriones de una rama. |
| `FindAllAny(d, root, list)` | `List<dom.Node>` con la unión de todas las ramas. |

Las cuatro funciones reciben sus argumentos por `view` y garantizan `no_io`. Solo pueden coincidir elementos. Una lista vacía o una referencia de nodo inválida dan falso o una lista vacía. Una compilación fallida se distingue antes de consultar por su `None`. Para tratar cada acierto por separado recorre `Count` y `At` y usa `Info` sobre la rama. Por ejemplo, `div::before` comprueba el `div`. El pseudo-elemento y el calificador se leen en `Info`. No se crea contenido ni se elige una declaración ganadora.

La búsqueda incluye `root` y visita su subárbol en preorden, una vez por identidad. El contexto de cada candidato abarca toda la componente, incluidos los antepasados y hermanos que quedan fuera del intervalo. También se puede partir de una rama separada. `dom.Root(d)` solo alcanza la parte conectada. Los identificadores devueltos conservan el orden del momento de la búsqueda. Tras una edición, vuelve a consultar para ver los cambios. `ReplaceHtml` invalida incluso la raíz anterior.

- Los IDs y las clases se comparan exactamente. Para valores de atributo rigen `CaseMode` y la clasificación HTML compilada. El plegado afecta solo a A–Z. Los estados proceden de los bits de `dom.State`. La presencia de un atributo o el foco de un hijo no derivan bits adicionales.
- Los ordinales cuentan hermanos elementos desde uno. Un elemento sin padre es raíz, primero y último, pero falla `:only-child`. `:empty` ignora comentarios y texto vacío. Un blanco basta para que falle.
- En `:has`, tanto el inicio como el final de la rama deben quedar estrictamente bajo el sujeto. En `body > section > i`, el `section` cumple `:has(i)` y `:has(:is(body i))` pero falla `:has(body i)`. `:is`, `:where` y `:not` evalúan sus argumentos por separado en el nodo actual. Una lista extraída de un argumento se puede consultar independientemente.

Un cotejo puntual de un solo compuesto con tipo, IDs, clases, atributos o estados trabaja directamente sobre el nodo. Las búsquedas y los cotejos estructurales preparan la componente una vez por llamada. Para `N` nodos, `S` pasos, términos y ramas alcanzables, `L` bytes de patrones largos con tabla de prefijos y `R` resultados, el trabajo estructural amortizado es `O(N × (S + 1) + L + R)`. Se añade el coste de consultar atributos, comparar y recorrer bytes y calcular hashes. Se supone coste esperado constante por operación del mapa de primeros tipos, aparte del coste de las claves.

El evaluador conserva la mayor profundidad de inicio de cada camino. Cada relación propaga esas marcas en una o dos pasadas y `:has` las acumula en preorden inverso. El plan es plano. Al resolver primero el subárbol que necesita más columnas, solo un empate requiere una adicional. Cada aumento duplica como mínimo el número de hojas. El espacio temporal y la salida ocupan `O(S + L + N × (1 + log(S + 1)) + R)`. No hay garantía de recuperación ante agotamiento de memoria.

## Verificación

Para usar la biblioteca basta con Nexo. Para contrastarla con AetherUI en Linux se necesitan también Git, Bash, awk, Python 3, compiladores C y C++20 y un enlazador compatible con `--gc-sections`.

Desde la raíz de Nexo.UI, usa un clon independiente de seguimiento para Nexo y el árbol de referencia de AetherUI indicado en el [plan](PLAN.md).

```bash
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
```

El primer comando consulta `origin/main` y avisa con salida distinta de cero si difiere de `nexo.rev`. El segundo usa el `nexo` de `PATH` y compara el [consumidor de pruebas](tests/main.n) en ejecución directa y compilada con las fuentes C++ originales. También ejecuta los ocho ejemplos de este archivo desde un consumidor aislado. Para añadir 10 500 consultas Flex, 18 000 de longitudes, 26 991 de colores, 5 200 pasos aleatorios sobre cuatro bosques DOM, 3 000 fuentes HTML, 3 200 fuentes de selectores y 3 200 consultas de coincidencia aleatorias con semillas fijas, ejecuta el segundo comando con `--stress`. La serie ampliada incluye además la página de validación de Flexbox completa y pruebas de profundidad, anchura, nombres largos y texto de más de 1 MiB. Con `bash scripts/check.sh --both` se ejecutan la serie habitual y la ampliada en orden, reutilizando la compilación y las comprobaciones comunes. Cada serie conserva sus propias entradas, referencias, ejecuciones, controles negativos y huellas SHA-256. Los comandos y recuentos están en [VALIDACION.md](VALIDACION.md).
