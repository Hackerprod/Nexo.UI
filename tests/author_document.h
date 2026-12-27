#pragma once
// Propiedad compartida por los dos adaptadores de pruebas. Las raíces
// separadas se liberan antes de cada reemplazo y al destruir el documento.
#include "dom_codec.h"
#include "primitives/ascii_text.h"
#include <iostream>
#include <set>
#include <sstream>
#include <memory>

namespace {
int64_t style(Node node) { return aether_node_get_style_node_id(node); }

struct AuthorDocument {
    aether_doc_t doc = nullptr;
    std::vector<Node> nodes;
    std::set<Node> detached;
    size_t limit = 1;

    AuthorDocument() { require(aether_doc_create(&doc) == AETHER_OK && doc, "crear documento"); }
    AuthorDocument(const AuthorDocument&) = delete;

    void clear_refs() {
        nodes.clear();
        for (auto root : detached) aether_destroy_dom_subtree(root);
        detached.clear();
    }

    ~AuthorDocument() {
        clear_refs();
        aether_doc_destroy(doc);
    }

    void parse(const std::string& source) {
        clear_refs();
        limit = 1 + std::strlen(source.c_str());
        require(aether_doc_parse_html(doc, source.c_str()) == AETHER_OK, "análisis HTML");
    }

    void create(Node parent, const std::string& op, const std::string& data) {
        auto child = std::make_unique<aether_node_s>();
        child->type = op == "element" ? AETHER_NODE_ELEMENT : op == "text" ? AETHER_NODE_TEXT : AETHER_NODE_COMMENT;
        if (op == "element") child->tag_name = aether::ascii_lowercase(data.c_str());
        else child->text = data.c_str();
        child->style_node_id = doc->next_style_node_id++;
        require(style(child.get()) == int64_t(nodes.size()), "secuencia de creación manual");
        require(aether_node_append_child(parent, child.get()) == AETHER_OK, "insertar nodo");
        nodes.push_back(child.release());
        ++limit;
    }

    void execute(const Fields& f, size_t end) {
        const auto& op = f.at(1);
        auto arity = [&](size_t n) { require(end == n + 2, "argumentos HTML"); };
        if (op == "new") {
            arity(0);
        } else if (op == "parse" || op == "replace") {
            arity(1);
            parse(decode(f.at(2)));
        } else {
            arity(op == "set" ? 3 : 2);
            Node n = nodes.at(number<size_t>(f.at(2)));
            if (op == "set") {
                require(aether_element_set_attribute(n, decode(f[3]).c_str(), decode(f[4]).c_str()) == AETHER_OK,
                        "cambiar atributo");
            } else if (op == "state") {
                aether_element_set_state(n, std::bit_cast<int32_t>(number<uint32_t>(f[3])));
            } else if (op == "append" || op == "detach") {
                Node child = nodes.at(number<size_t>(f[3]));
                require(child != doc, "raíz como hijo");
                if (op == "append") {
                    require(aether_node_append_child(n, child) == AETHER_OK, "reinsertar rama");
                    detached.erase(child);
                } else {
                    require(aether_node_remove_child(n, child) == AETHER_OK, "separar rama");
                    detached.insert(child);
                }
            } else {
                require(op == "element" || op == "text" || op == "comment", "operación HTML");
                create(n, op, decode(f[3]));
            }
        }
    }
};
} // namespace
