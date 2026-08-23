"""
Architect agent - Stage 2 (generalized).

Reads the Planner's actual spec (spec["entities"]) instead of always
returning a fixed Todo schema. Scope: single-entity CRUD apps - takes
the FIRST entity in the spec and builds a generic architecture around
it. Multi-entity/relational apps are explicitly deferred (Stage 5 of
the roadmap).

Falls back to a Todo-shaped default if the spec is missing or malformed,
so the pipeline never crashes outright on unexpected Planner output.
"""

TYPE_MAP = {
    "string": "string",
    "text": "string",
    "select": "string",
    "integer": "integer",
    "number": "integer",
    "boolean": "boolean",
    "date": "date",
    "datetime": "datetime",
}


def _pluralize(word: str) -> str:
    word = word.lower()
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        return word[:-1] + "ies"
    if word.endswith(("s", "x", "ch", "sh")):
        return word + "es"
    return word + "s"


def run_architect(spec: dict) -> dict:
    entities = spec.get("entities") or []

    if not entities:
        entity_name = "Todo"
        fields = [
            {"name": "title", "type": "string"},
            {"name": "done", "type": "boolean"},
        ]
    else:
        primary = entities[0]
        entity_name = primary.get("name", "Item").strip().capitalize()
        raw_fields = primary.get("fields") or []
        fields = []
        for f in raw_fields:
            fname = f.get("name", "").strip()
            if not fname or fname.lower() == "id":
                continue
            ftype = TYPE_MAP.get(f.get("type", "string"), "string")
            fields.append({"name": fname, "type": ftype})

        if not fields:
            fields = [{"name": "title", "type": "string"}]

    collection_path = _pluralize(entity_name.lower())

    schema_summary = {entity_name: {"id": "integer, primary key"}}
    for f in fields:
        schema_summary[entity_name][f["name"]] = f["type"]

    return {
        "app_name": spec.get("app_name", f"{entity_name.lower()}_app"),
        "stack": {"backend": "fastapi", "frontend": "html_js", "db": "sqlite"},
        "entity_name": entity_name,
        "collection_path": collection_path,
        "fields": fields,
        "schema": schema_summary,
        "files_to_generate": [
            "generated_app/main.py",
            "generated_app/models.py",
            "generated_app/static/index.html",
        ],
    }