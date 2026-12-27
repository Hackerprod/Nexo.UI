#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if (( $# > 1 )) || [[ $# == 1 && $1 != --stress && $1 != --both ]]; then
    echo "Uso: bash scripts/check.sh [--stress | --both]" >&2
    exit 2
fi
ref=${AETHER:-../AetherUI}
native="$ref/native"
build=$(mktemp -d "${TMPDIR:-$PWD}/.parity.XXXXXX")
trap 'rm -rf "$build"' EXIT
echo "AetherUI $(git -C "$ref" rev-parse HEAD)"
nexo version
nexo check
nexo test | tee "$build/nexo-tests"
grep -Eq 'bien[[:space:]]+css[.]tokens[.]TestBoundedNumber' "$build/nexo-tests"
for test in TestOwnerAndBounds TestNonreciprocalRemove; do
    grep -Eq "bien[[:space:]]+dom[.]$test" "$build/nexo-tests"
done
for test in TestKeyCollision entities.TestReferenceBounds tokens.TestTokenLimits; do
    grep -F 'bien' "$build/nexo-tests" | grep -Fq "dom.html.$test"
done
for test in tokens.TestSelectorTokens parser.TestSelectorRollback parser.TestSelectorRecovery \
            conditions.TestMatchOrdinals evaluation.TestMatchColumns evaluation.TestMatchHasBoundary; do
    grep -F 'bien' "$build/nexo-tests" | grep -Fq "selector.$test"
done
nexo fmt . --check
(
    cd tests
    nexo lock --check
    nexo check
    nexo build -o "$build/compiled"
)

cxx=("${CXX:-g++}" -std=c++20 -I"$native/include" -I"$native/src" -I"$native/src/style_runtime"
     -pthread -ffunction-sections -fdata-sections)
"${cxx[@]}" -c "$native/src/css/css_length.cpp" -o "$build/css_length.o"
"${cxx[@]}" -Wl,--gc-sections tests/reference.cpp \
    "$native/src"/{layout/box_model,primitives/geometry}.cpp "$build/css_length.o" -o "$build/geometry"
"${cxx[@]}" -c "$native/src/layout/flex_resolver.cpp" -o "$build/flex.o"
"${cxx[@]}" "$native/tests/test_flex_resolver.cpp" "$build/flex.o" -o "$build/test-flex"
"$build/test-flex"
echo "test_flex_resolver.cpp original superado"
"${cxx[@]}" tests/flex_reference.cpp "$build/flex.o" -o "$build/flex"
"${cxx[@]}" "$native/tests/test_css_calc_trivia.cpp" "$build/css_length.o" -o "$build/test-trivia"
"$build/test-trivia"
echo "test_css_calc_trivia.cpp original superado"
# Los cuatro originales y el adaptador enlazan exactamente los mismos objetos.
color_objects=("$build/color_rgba.o" "$build/css_variable_tokens.o")
"${cxx[@]}" -c "$native/src/css/color_rgba.cpp" -o "${color_objects[0]}"
"${cxx[@]}" -c "$native/src/style_runtime/css_variable_tokens.cpp" -o "${color_objects[1]}"
"${cxx[@]}" "$native/tests/test_css_numeric_conversion.cpp" "$build/css_length.o" \
    "${color_objects[@]}" -o "$build/test-conversion"
"$build/test-conversion"
for test in named_colors rgb_tokens color_modern; do
    "${cxx[@]}" "$native/tests/test_$test.cpp" "${color_objects[@]}" -o "$build/test-$test"
    "$build/test-$test"
done
"${cxx[@]}" -Wl,--gc-sections tests/color_reference.cpp \
    "${color_objects[@]}" -o "$build/colors"
"${cxx[@]}" tests/length_reference.cpp "$build/css_length.o" -o "$build/lengths"
# Compartir las cinco unidades de DOM entre los originales y los tres adaptadores.
dom_objects=()
for source in abi/aether_abi dom/document_node dom/element_node dom/node dom/html_parser; do
    object="$build/${source##*/}.o"
    "${cxx[@]}" -c "$native/src/$source.cpp" -o "$object"
    dom_objects+=("$object")
done
for test in dom_mutation_boundary dom_id_order html_attribute_case html_space_tokens \
    html_{comments,end_tag_suffix,numeric_references,pre_leading_lf,raw_text,rcdata,source_newlines,start_tag_eof,tag_names}; do
    "${cxx[@]}" -Wl,--gc-sections "$native/tests/test_$test.cpp" \
        "${dom_objects[@]}" -o "$build/test-$test"
    if [[ $test == html_* && $test != html_attribute_case && $test != html_space_tokens ]]; then
        "$build/test-$test" | tee "$build/$test.log"
        grep -Eq '([1-9][0-9]* checks[,;] 0 failures|checks=[1-9][0-9]* failures=0)' "$build/$test.log"
    else
        "$build/test-$test"
    fi
done
for stage in dom html; do
    "${cxx[@]}" -Wl,--gc-sections "tests/${stage}_reference.cpp" \
        "${dom_objects[@]}" -o "$build/$stage"
done
# Un solo analizador y evaluador para los dos adaptadores y los originales.
# Los de preámbulos y H5 reutilizan unidades de CSS, color y DOM.
for source in style_runtime/{selector_parser,selector_matcher,style_source_compiler,rule_index,media_condition} css/linear_gradient; do
    options=()
    if [[ $source == style_runtime/selector_matcher ]]; then options=(-O1); fi
    "${cxx[@]}" "${options[@]}" -c "$native/src/$source.cpp" -o "$build/${source##*/}.o"
done
parser="$build/selector_parser.o"
"${cxx[@]}" -Wl,--gc-sections tests/selector_reference.cpp "$parser" -o "$build/selectors"

check_selector_original() {
    local source=$1 checks=$2 test
    test=$(basename "$source" .cpp)
    shift 2
    "${cxx[@]}" -Wl,--gc-sections "$source" "$parser" "$@" -o "$build/$test"
    "$build/$test" | tee "$build/$test.log"
    if [[ $test == h5_core_tests ]]; then
        grep -Eq "^H5 core checks=$checks " "$build/$test.log"
    else
        grep -Eq "(CHECKS=$checks FAILURES=0| $checks checks, 0 failures)([ ;]|$)" "$build/$test.log"
    fi
    if [[ $test == test_pseudo_name_parser ]]; then
        grep -Eq 'MODE=full$' "$build/$test.log"
    fi
}

check_selector_original "$native/tests/test_has_strict_list_parser.cpp" 7949
check_selector_original "$native/tests/test_has_pseudo_element_parser.cpp" 199273
check_selector_original "$native/tests/test_pseudo_name_parser.cpp" 13896
check_selector_original "$native/tests/test_selector_comments_parser.cpp" 10915
check_selector_original "$native/tests/test_selector_escape_parser.cpp" 337
check_selector_original "$native/tests/test_selector_identifier_start_parser.cpp" 2670
check_selector_original "$native/tests/test_selector_multiple_ids_parser.cpp" 559
check_selector_original "$native/tests/test_forgiving_empty_list_parser.cpp" 5645 "$build/selector_matcher.o"
shared=("$build"/{media_condition,css_variable_tokens,css_length}.o)
check_selector_original "$native/tests/test_selector_list_rule.cpp" 962 "${shared[@]}" \
    "$build"/{style_source_compiler,rule_index,linear_gradient,color_rgba,aether_abi}.o
check_selector_original "$ref/tests/isolated_capture/h5_core_tests.cpp" 48 "${shared[@]}"

matcher="$build/selector_matcher.o"
"${cxx[@]}" -Wl,--gc-sections tests/match_reference.cpp "$parser" "$matcher" \
    "${dom_objects[@]}" -o "$build/matches"
check_selector_original "$native/tests/test_selector_attribute_case.cpp" 9305 "$matcher"
check_selector_original "$native/tests/test_selector_attribute_values.cpp" 68906 "$matcher"
check_selector_original "$native/tests/test_selector_dom_boundary.cpp" 50 "$matcher"
check_selector_original "$native/tests/test_selector_ancestor_ids.cpp" 474 "$matcher"
for test in selector_adjacent_cache selector_nth_cache; do
    check_selector_original "$native/tests/test_$test.cpp" '[1-9][0-9]*' -O1 "$matcher"
done
check_selector_original "$native/tests/test_class_token_consumers.cpp" '[1-9][0-9]*' \
    "$matcher" "$build/element_node.o"
grep -Eq '[1-9][0-9]* locale pairs' "$build/test_class_token_consumers.log"
python3 scripts/examples.py

# Tiempo de pared y pico residente de cada consumidor completo, incluida
# su E/S pero fuera de la generación, la compilación y la comparación.
measure_consumer() {
    python3 -c '
import resource, subprocess, sys, time
start = time.monotonic()
subprocess.run(sys.argv[2:], check=True)
elapsed = time.monotonic() - start
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
print(f"Consumidor {sys.argv[1]} {elapsed:.3f} s, {peak} KiB", file=sys.stderr)
' "$@"
}

run_series() {
    local name=$1 dir="$build/$1" part mode stage
    shift
    echo "Serie $name"
    mkdir "$dir"
    python3 scripts/flex_cases.py "$@" > "$dir/flex-input"
    python3 scripts/length_cases.py "$@" > "$dir/lengths-input"
    python3 scripts/color_cases.py "$@" > "$dir/colors-input"
    python3 scripts/dom_cases.py "$@" > "$dir/dom-input"
    python3 scripts/html_cases.py --aether "$ref" "$@" > "$dir/html-input"
    python3 scripts/selector_cases.py --aether "$ref" "$@" > "$dir/selectors-input"
    python3 scripts/match_cases.py --aether "$ref" "$@" > "$dir/matches-input"
    {
        cat "$dir/flex-input"
        for part in lengths colors dom html selectors matches; do
            echo "@$part"
            cat "$dir/$part-input"
        done
    } > "$dir/input"
    {
        echo "@geometry"
        "$build/geometry"
        for part in flex lengths colors dom html selectors matches; do
            echo "@$part"
            "$build/$part" < "$dir/$part-input"
        done
    } > "$dir/expected"
    (
        cd tests
        measure_consumer "$name run" nexo run --no-hot main.n -- "$@" < "$dir/input" > "$dir/run"
        measure_consumer "$name build" "$build/compiled" "$@" < "$dir/input" > "$dir/build"
    )
    python3 scripts/compare.py "$dir" --controls | tee "$dir/comparison"
    test "$(grep -c '^Control negativo correcto ' "$dir/comparison")" -eq 45
    python3 -B scripts/match_negative.py "$dir"

    # El comparador ya ha leído cada fila. Exigir sus recuentos por modo.
    local rows=(0 8390 4369 3415 7360 4585 13092 88784 10368)
    local html_cases=2522 selector_cases=7047 queries=2248
    if [[ $name == ampliada ]]; then
        rows=(0 8390 89795 21415 34351 13674 42468 264430 30068)
        html_cases=5532
        selector_cases=10253
        queries=5448
    fi
    for mode in run build; do
        for stage in {1..8}; do
            grep -Eq "^etapa $stage, $mode, ([0-9]+ (casos|consultas), )?${rows[stage]} filas idénticas$" "$dir/comparison"
        done
        grep -Fqx "etapa 6, $mode, $html_cases casos, ${rows[6]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 7, $mode, $selector_cases casos, ${rows[7]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 8, $mode, $queries consultas, ${rows[8]} filas idénticas" "$dir/comparison"
        if [[ $name == ampliada ]]; then
            grep -Fq "etapa 8, $mode, 3200 consultas aleatorias," "$dir/comparison"
        fi
    done
    local digest
    for part in input expected run build; do
        digest=$(sha256sum "$dir/$part")
        echo "SHA-256 $name $part ${digest%% *}"
    done
}

case ${1:-} in
    --both) run_series habitual; run_series ampliada --stress ;;
    --stress) run_series ampliada --stress ;;
    *) run_series habitual ;;
esac
