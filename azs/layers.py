"""The layer registry: each layers/<name>/layer.yaml says how that layer fits with the others."""

from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter

from azs.documents import Issue, read


@dataclass(frozen=True)
class Layer:
    name: str
    scope: str
    needs: tuple
    implemented: bool
    manual: bool
    config: str | None


def load_layers(layers_dir):
    """Return ({name: Layer} ordered so that needs come first, issues)."""
    layers, issues = {}, []
    for path in sorted(layers_dir.glob("*/layer.yaml")):
        label = f"layers/{path.parent.name}/layer.yaml"
        document, problems = read(path, label, "layer")
        issues += problems
        if not document:
            continue
        if document["name"] != path.parent.name:
            issues.append(Issue(label, "name", "does not match the folder name"))
            continue
        layers[document["name"]] = Layer(
            name=document["name"],
            scope=document["scope"],
            needs=tuple(document["needs"]),
            implemented=document["implemented"],
            manual=document.get("manual", False),
            config=document.get("config"),
        )

    for layer in layers.values():
        for need in layer.needs:
            if need not in layers:
                issues.append(Issue(f"layers/{layer.name}/layer.yaml", "needs", f"there is no layer {need!r}"))
    try:
        graph = {name: [n for n in layer.needs if n in layers] for name, layer in layers.items()}
        order = list(TopologicalSorter(graph).static_order())
    except CycleError as error:
        issues.append(Issue("layers", "needs", f"layers need each other in a circle: {' -> '.join(error.args[1])}"))
        order = list(layers)
    return {name: layers[name] for name in order}, issues
