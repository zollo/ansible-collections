"""Write the Markdown pages that Retype builds: the READMEs, and one page per module or plugin."""

import json
import re
import subprocess
from pathlib import Path

import yaml
from antsibull_docs_parser.dom import PluginIdentifier
from antsibull_docs_parser.format import LinkProvider
from antsibull_docs_parser.md import md_escape, to_md
from antsibull_docs_parser.parser import Context, parse

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "docs" / "pages"
NAMESPACE = ROOT / "ansible_collections" / "zollo"
SOURCE = "https://github.com/zollo/ansible-collections/blob/main"


def page_name(fqcn, plugin_type):
    """Return the path of a plugin's page without its extension, such as artex/task."""
    _namespace, collection, name = fqcn.split(".", 2)
    return f"{collection}/{name}" + ("" if plugin_type == "module" else f"_{plugin_type}")


class Links(LinkProvider):
    """Link to the pages of this site and, for other collections, to the Ansible documentation."""

    def plugin_link(self, plugin):
        namespace, collection, name = plugin.fqcn.split(".", 2)
        if namespace == "zollo":
            return f"../{page_name(plugin.fqcn, plugin.type)}.md"
        return (
            "https://docs.ansible.com/projects/ansible/latest/collections/"
            f"{namespace}/{collection}/{name}_{plugin.type}.html"
        )


def markup(text, plugin, separator="\n\n"):
    """Convert Ansible markup, a string or a list of paragraphs, to Markdown."""
    paragraphs = parse(text, Context(current_plugin=plugin))
    return to_md(paragraphs, link_provider=Links(), par_sep=separator, current_plugin=plugin)


def code(value):
    text = value if isinstance(value, str) and value else json.dumps(value)
    return f"<code>{md_escape(text)}</code>"


def rows(fields, plugin, nested, parent=""):
    """Yield a table row for each option or return value, followed by those nested in it."""
    for name, field in fields.items():
        kind = field.get("type", "str")
        if "elements" in field:
            kind += f" of {field['elements']}"
        notes = [kind] + ["**required**"] * bool(field.get("required"))
        text = [markup(field["description"], plugin, "<br>")]
        if "choices" in field:
            text.append("Choices: " + ", ".join(code(choice) for choice in field["choices"]))
        if "default" in field:
            text.append(f"Default: {code(field['default'])}")
        if "aliases" in field:
            text.append("Aliases: " + ", ".join(code(alias) for alias in field["aliases"]))
        if "returned" in field:
            text.append(f"Returned: {markup(field['returned'], plugin)}")
        if "sample" in field:
            text.append(f"Sample: {code(field['sample'])}")
        yield f"| {code(parent + name)}<br>{', '.join(notes)} | {'<br>'.join(text)} |"
        yield from rows(field.get(nested) or {}, plugin, nested, f"{parent}{name}.")


def see_also(entry, plugin):
    if "module" in entry:
        return markup(f"M({entry['module']})", plugin)
    if "plugin" in entry:
        return markup(f"P({entry['plugin']}#{entry['plugin_type']})", plugin)
    return f"[{md_escape(entry['name'])}]({entry['link']})" if "link" in entry else entry["name"]


def plugin_page(fqcn, plugin_type, data):
    doc = data["doc"]
    plugin = PluginIdentifier(fqcn, plugin_type)

    def bullets(items):
        return "\n".join(f"- {markup(item, plugin)}" for item in items)

    def table(fields, nested):
        return "\n".join(["| Name | Description |", "| --- | --- |", *rows(fields, plugin, nested)])

    sections = {
        "Requirements": bullets(doc.get("requirements", [])),
        "Options": table(doc["options"], "suboptions") if doc.get("options") else "",
        "Attributes": bullets(
            f"C({name}): {attribute['support']}"
            for name, attribute in doc.get("attributes", {}).items()
            if attribute["support"] != "N/A"
        ),
        "Notes": bullets(doc.get("notes", [])),
        "Examples": f"```yaml\n{data['examples'].strip()}\n```" if data.get("examples") else "",
        "Return values": table(data["return"], "contains") if data.get("return") else "",
        "See also": "\n".join(f"- {see_also(entry, plugin)}" for entry in doc.get("seealso", [])),
    }
    label = page_name(fqcn, plugin_type).split("/")[1]
    return "\n\n".join(
        [
            f"---\nlabel: {label}\n---\n\n# {fqcn}",
            f"{markup(doc['short_description'], plugin)}.",
            markup(doc["description"], plugin),
            *(f"## {title}\n\n{body}" for title, body in sections.items() if body),
        ]
    )


def readme(directory):
    """Return a README whose relative links lead to this site or else to GitHub."""

    def link(match):
        target = (directory / match[1]).resolve()
        if target.parent == NAMESPACE:
            return f"]({target.name}/index.md)"
        if target.parent.parent == directory / "roles":
            return f"]({target.parent.name}_role.md)"
        if not target.exists():
            raise SystemExit(f"{directory / 'README.md'}: there is no {match[1]}")
        return f"]({SOURCE}/{target.relative_to(ROOT)})"

    return re.sub(r"\]\((?!https?:|#)([^)]+)\)", link, (directory / "README.md").read_text())


def write(name, text):
    path = PAGES / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n")


def main():
    write("index", "---\nlabel: Overview\nicon: home\n---\n\n" + readme(ROOT))
    collections = sorted(path.parent for path in NAMESPACE.glob("*/galaxy.yml"))
    for directory in collections:
        galaxy = yaml.safe_load((directory / "galaxy.yml").read_text())
        name = f"{galaxy['namespace']}.{galaxy['name']}"
        front = f"---\nlabel: {name}\nexpanded: true\n---\n\n"
        write(f"{directory.name}/index", front + readme(directory))
        for role in sorted(path.parent for path in directory.glob("roles/*/README.md")):
            page = page_name(f"{name}.{role.name}", "role")
            write(page, f"---\nlabel: {role.name} (role)\n---\n\n" + readme(role))

    # antsibull-docs reads the documentation with the same command.
    command = ["ansible-doc", "--metadata-dump", *(f"zollo.{path.name}" for path in collections)]
    dump = json.loads(subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout)
    for plugin_type, plugins in dump["all"].items():
        if plugin_type not in ("keyword", "role"):
            for fqcn, data in plugins.items():
                write(page_name(fqcn, plugin_type), plugin_page(fqcn, plugin_type, data))


if __name__ == "__main__":
    main()
