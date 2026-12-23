from html.parser import HTMLParser
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
DEMO_ROOT = ROOT / "public" / "demo"
OUTPUT = ROOT / "app" / "demo" / "content"
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
BOOL_ATTRS = {
    "allowfullscreen", "async", "autofocus", "autoplay", "checked",
    "controls", "default", "defer", "disabled", "formnovalidate", "hidden",
    "inert", "ismap", "loop", "multiple", "muted", "nomodule", "novalidate",
    "open", "playsinline", "readonly", "required", "reversed", "selected",
}
SKIP_TAVOLA_SCRIPTS = True


class TreeParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = {"tag": "__document__", "attrs": {}, "children": []}
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = {
            "tag": tag.lower(),
            "attrs": {name.lower(): value for name, value in attrs},
            "children": [],
        }
        self.stack[-1]["children"].append(node)
        if tag.lower() not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if data:
            children = self.stack[-1]["children"]
            if children and isinstance(children[-1], str):
                children[-1] += data
            else:
                children.append(data)


def walk(node):
    if isinstance(node, dict):
        yield node
        for child in node.get("children", []):
            yield from walk(child)


def normalized_url(value, slug):
    value = value.strip()
    if not value or value.startswith(("#", "?", "//")):
        return value
    if re.match(r"^(?:[a-z][a-z0-9+.-]*:)", value, re.I):
        return value
    if value.startswith("/demo/"):
        return value
    if value.startswith("/"):
        return value
    return f"/demo/{slug}/{value.lstrip('./')}"


def convert_node(node, slug):
    if isinstance(node, str):
        return node

    tag = node["tag"]
    attrs = dict(node["attrs"])
    children = node.get("children", [])

    if tag in {"style", "link", "title", "meta", "base"}:
        return None

    if tag == "script":
        script_type = attrs.get("type", "").lower()
        if script_type in {"application/json", "application/ld+json", "application/manifest+json"}:
            return {
                "tag": "script",
                "attrs": attrs,
                "children": children,
            }
        return None

    converted_attrs = {}
    for name, value in attrs.items():
        if name.startswith("on"):
            converted_attrs[f"data-demo-{name}"] = value or ""
            continue
        if name in {"src", "href", "poster", "data-src", "xlink:href"} and value:
            converted_attrs[name] = normalized_url(value, slug)
        elif name == "srcset" and value:
            converted_attrs[name] = ", ".join(
                f"{normalized_url(part.strip().split()[0], slug)}"
                + (f" {part.strip().split(maxsplit=1)[1]}" if len(part.strip().split(maxsplit=1)) > 1 else "")
                for part in value.split(",")
            )
        elif name == "style" and value:
            converted_attrs[name] = value
        elif name in BOOL_ATTRS:
            converted_attrs[name] = True
        elif name == "class":
            converted_attrs["className"] = value or ""
        elif name == "for":
            converted_attrs["htmlFor"] = value or ""
        elif name == "tabindex":
            converted_attrs["tabIndex"] = value
        elif name == "readonly":
            converted_attrs["readOnly"] = True
        elif name == "maxlength":
            converted_attrs["maxLength"] = value
        elif name == "colspan":
            converted_attrs["colSpan"] = value
        elif name == "rowspan":
            converted_attrs["rowSpan"] = value
        elif name == "crossorigin":
            converted_attrs["crossOrigin"] = value or ""
        elif name == "contenteditable":
            converted_attrs["contentEditable"] = value
        else:
            converted_attrs[name] = value if value is not None else True

    return {
        "tag": tag,
        "attrs": converted_attrs,
        "children": [
            converted for child in children
            if (converted := convert_node(child, slug)) is not None
        ],
    }


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for page in sorted(DEMO_ROOT.glob("*/index.html")):
        slug = page.parent.name
        parser = TreeParser()
        parser.feed(page.read_text(encoding="utf-8", errors="replace"))
        nodes = list(walk(parser.root))
        title = next(
            ("".join(node["children"]).strip() for node in nodes if node["tag"] == "title"),
            slug.replace("-", " ").title(),
        )
        description = next(
            (node["attrs"].get("content", "") for node in nodes
             if node["tag"] == "meta" and node["attrs"].get("name", "").lower() == "description"),
            "",
        )
        document = next((node for node in nodes if node["tag"] == "html"), None)
        body = next((node for node in nodes if node["tag"] == "body"), None)
        if body is None:
            raise RuntimeError(f"{page} has no body")
        html_attrs = document["attrs"] if document else {}
        meta = [
            node["attrs"]
            for node in nodes
            if node["tag"] == "meta"
            and node["attrs"].get("name", "").lower() != "description"
        ]

        styles = []
        scripts = []
        inline_style_index = 0
        for node in nodes:
            if node["tag"] == "link":
                style = dict(node["attrs"])
                if style.get("href"):
                    style["href"] = normalized_url(style["href"], slug)
                if style.get("rel") or style.get("as") == "style":
                    styles.append(style)
            elif node["tag"] == "style":
                css = "".join(child for child in node["children"] if isinstance(child, str))
                filename = f"react-inline-{inline_style_index}.css"
                inline_style_index += 1
                (DEMO_ROOT / slug / filename).write_text(css, encoding="utf-8")
                styles.append({"rel": "stylesheet", "href": f"/demo/{slug}/{filename}"})

        if not (SKIP_TAVOLA_SCRIPTS and slug == "tavola"):
            for node in nodes:
                if node["tag"] != "script":
                    continue
                script_type = node["attrs"].get("type", "").lower()
                if script_type in {"application/json", "application/ld+json", "application/manifest+json"}:
                    continue
                src = node["attrs"].get("src")
                if src:
                    scripts.append({
                        "src": normalized_url(src, slug),
                        "type": node["attrs"].get("type", ""),
                        "async": "async" in node["attrs"],
                        "defer": "defer" in node["attrs"],
                    })
                else:
                    code = "".join(child for child in node["children"] if isinstance(child, str)).strip()
                    if code:
                        filename = f"react-inline-{len(scripts)}.js"
                        (DEMO_ROOT / slug / filename).write_text(code + "\n", encoding="utf-8")
                        scripts.append({
                            "src": f"/demo/{slug}/{filename}",
                            "type": node["attrs"].get("type", ""),
                            "async": False,
                            "defer": True,
                        })
        else:
            scripts = [{"src": f"/demo/{slug}/react-interactions.js", "defer": True}]

        body_children = []
        for child in body["children"]:
            converted = convert_node(child, slug)
            if converted is not None:
                body_children.append(converted)

        payload = {
            "slug": slug,
            "title": title,
            "description": description,
            "htmlAttrs": html_attrs,
            "meta": meta,
            "bodyAttrs": body["attrs"],
            "styles": styles,
            "scripts": scripts,
            "children": body_children,
        }
        (OUTPUT / f"{slug}.json").write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        print(f"{slug}: {len(body_children)} root nodes, {len(styles)} styles, {len(scripts)} scripts")


if __name__ == "__main__":
    main()
