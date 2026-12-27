// El análisis, las consultas y las ediciones se hacen sobre AetherUI.
// Solo la preparación manual necesita crear nodos en la estructura original.
#include "author_document.h"

namespace {
std::string ref(Node node) { return node ? std::to_string(style(node)) : "-"; }

struct Document : AuthorDocument {
    void write(const Fields& f, size_t queries) {
        std::cout << f[0] << ' ' << f[1] << ' ' << aether_doc_get_version(doc) << ' ' << style(doc)
                  << ' ' << ref(aether_doc_get_document_element(doc)) << ' ' << ref(aether_doc_get_body(doc));
        for (size_t i = queries; i < f.size(); ++i)
            std::cout << ' ' << f[i] << ' ' << ref(aether_doc_get_element_by_id(doc, decode(f[i]).c_str()));
        std::cout << '\n';

        const bool fresh = nodes.empty();
        struct Visit { Node node; Node parent; int index; };
        std::vector<Visit> pending{{doc, nullptr, -1}};
        std::set<Node> seen;
        while (!pending.empty()) {
            auto [node, parent, index] = pending.back();
            pending.pop_back();
            require(node && seen.insert(node).second && seen.size() <= limit
                    && aether_node_get_parent(node) == parent, "enlace HTML inválido");
            if (fresh) nodes.push_back(node);
            require(style(node) >= 0 && nodes.at(style(node)) == node, "número de estilo");
            const int count = aether_node_get_child_count(node);
            const int attrs = aether_element_get_attribute_count(node);
            require(count >= 0 && size_t(count) + pending.size() + seen.size() <= limit
                    && !aether_node_get_child(node, count) && attrs >= 0, "tamaño del árbol");
            std::cout << f[0] << " node " << aether_node_get_type(node) << ' ' << style(node)
                      << ' ' << ref(parent) << ' ' << (index < 0 ? "-" : std::to_string(index))
                      << ' ' << state(node) << ' ' << take(aether_element_get_tag_name(node))
                      << ' ' << take(aether_node_get_text_content(node)) << ' ' << count << ' ' << attrs;
            const auto base = pending.size();
            pending.resize(base + count);
            for (int i = 0; i < count; ++i) {
                auto child = aether_node_get_child(node, i);
                require(child != nullptr, "falta hijo");
                pending[base + count - i - 1] = {child, node, i};
                std::cout << ' ' << style(child);
            }
            for (int i = 0; i < attrs; ++i) {
                auto name = take(aether_element_get_attribute_name(node, i));
                auto value = take(aether_element_get_attribute_value(node, i));
                auto key = decode(name);
                require(value != "-" && aether_element_has_attribute(node, key.c_str())
                        && value == take(aether_element_get_attribute(node, key.c_str())), "atributo no recíproco");
                std::cout << ' ' << name << ' ' << value;
            }
            std::cout << '\n';
        }
        require(int64_t(nodes.size()) == doc->next_style_node_id, "identificador siguiente");
    }
};
} // namespace

int main() {
    std::unique_ptr<Document> current;
    std::set<std::string> seen;
    for (std::string line; std::getline(std::cin, line);) {
        std::istringstream input(line);
        Fields fields;
        for (std::string token; input >> token;) fields.push_back(token);
        require(fields.size() >= 4 && seen.insert(fields[0]).second, "caso HTML inválido o repetido");
        auto end = std::find(fields.begin(), fields.end(), "?") - fields.begin();
        require(size_t(end + 1) < fields.size(), "faltan consultas");
        if (fields[1] == "new" || fields[1] == "parse") current = std::make_unique<Document>();
        require(current != nullptr, "falta el documento HTML");
        current->execute(fields, end);
        current->write(fields, end + 1);
    }
    require(current != nullptr, "catálogo HTML vacío");
}
