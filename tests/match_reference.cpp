// Selector y DOM de autor originales. Las dos sobrecargas deben coincidir
// en cada visita, antes de agrupar las ramas o proyectar los identificadores.
#include "author_document.h"
#include "style_runtime_types.h"
#include "selector_match_context.h"
#include "h5_parser_profile.h"

namespace {
using List = std::vector<compiled_selector_s>;

std::vector<Node> preorder(Node root, size_t limit) {
    std::vector<Node> order, stack{root};
    while (!stack.empty()) {
        auto n = stack.back();
        stack.pop_back();
        order.push_back(n);
        require(order.size() + stack.size() + n->children.size() <= limit, "tamaño de la rama");
        for (auto it = n->children.rbegin(); it != n->children.rend(); ++it) {
            require((*it)->parent == n, "enlace de hijo");
            stack.push_back(*it);
        }
    }
    return order;
}

void project(AuthorDocument& d) {
    d.nodes = preorder(d.doc, d.limit);
    std::cout << ' ' << d.nodes.size();
    size_t index = 0;
    for (Node n : d.nodes) {
        require(style(n) == int64_t(index++), "referencia en documento nuevo");
        std::cout << ' ' << aether_node_get_type(n) << ' ' << (n->parent ? style(n->parent) : -1);
    }
    std::cout << '\n';
}

struct Rule {
    List selectors;
    std::string mode;
    bool ok = false;

    void compile(const Fields& f) {
        require(f.size() == 4, "argumentos de compilación");
        mode = f[2];
        const auto source = decode(f[3]);
        auto flag = std::string("-");
        selectors.clear();
        if (mode == "single") {
            selectors.emplace_back();
            ok = selector_parse(source.c_str(), selectors.front());
            if (!ok) selectors.clear();
        } else if (mode == "strict") {
            ok = selector_parse_list_strict_profile(std::string_view(source), selectors);
        } else {
            require(mode == "list" || mode == "prelude", "modo de compilación");
            auto parse = mode == "list" ? selector_parse_list : selector_parse_rule_prelude;
            bool discarded = false;
            ok = parse(source.c_str(), selectors, &discarded);
            flag = discarded ? "1" : "0";
        }
        require(ok || selectors.empty(), "fallo con publicación");
        std::cout << ' ' << ok << ' ' << flag << ' ' << selectors.size() << '\n';
    }

    void query(const Fields& f, const AuthorDocument& d) const {
        require(ok && f.size() == 4, "consulta sin compilación o argumentos");
        Node subject = d.nodes.at(number<size_t>(f[2]));
        Node root = d.nodes.at(number<size_t>(f[3]));
        const auto order = preorder(root, d.nodes.size());
        std::cout << ' ' << mode << ' ' << selectors.size() << '\n';
        selector_match_context_s context(true);
        std::vector<bool> total(order.size());
        bool any = false;
        auto write = [&](const std::string& marker, bool hit, const std::vector<bool>& hits) {
            std::cout << f[0] << ' ' << marker << ' ' << hit << ' ' << std::count(hits.begin(), hits.end(), true);
            for (size_t j = 0; j < order.size(); ++j)
                if (hits[j]) std::cout << ' ' << style(order[j]);
            std::cout << '\n';
        };
        for (size_t i = 0; i < selectors.size(); ++i) {
            const auto& s = selectors[i];
            auto matches = [&](Node n) {
                const bool result = selector_match(s, n);
                require(result == selector_match(s, n, context), "contexto de " + f[0]);
                return result;
            };
            const bool hit = matches(subject);
            any |= hit;
            std::vector<bool> hits(order.size());
            for (size_t j = 0; j < order.size(); ++j) {
                hits[j] = matches(order[j]);
                if (hits[j]) total[j] = true;
            }
            write("branch " + std::to_string(i), hit, hits);
        }
        if (mode != "single") write("union -", any, total);
    }
};
} // namespace

int main() {
    std::unique_ptr<AuthorDocument> d;
    std::set<std::string> seen;
    Rule rule;
    size_t queries = 0;
    for (std::string line; std::getline(std::cin, line);) {
        Fields f;
        std::istringstream input(line);
        for (std::string token; input >> token;) f.push_back(token);
        require(f.size() >= 2 && seen.insert(f[0]).second, "operación inválida o repetida");
        const auto& op = f[1];
        if (op == "new" || op == "parse") d = std::make_unique<AuthorDocument>();
        require(d != nullptr, "falta el documento");
        std::cout << line;
        if (op == "compile") {
            rule.compile(f);
        } else if (op == "query") {
            rule.query(f, *d);
            ++queries;
        } else if (op == "cycle" || op == "unrelated") {
            require(f.size() == 4, "argumentos de rechazo");
            auto parent = d->nodes.at(number<size_t>(f[2]));
            auto child = d->nodes.at(number<size_t>(f[3]));
            require(child != d->doc, "raíz como hijo");
            auto status = op == "cycle" ? aether_node_append_child(parent, child)
                                        : aether_node_remove_child(parent, child);
            require(status == AETHER_ERROR_INVALID_STATE, "se aceptó una edición inválida");
            std::cout << '\n';
        } else {
            d->execute(f, f.size());
            if (d->nodes.empty()) project(*d);
            else std::cout << '\n';
        }
    }
    require(queries > 0, "faltan consultas");
}
