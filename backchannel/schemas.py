"""The small JSON Schema subset shared by both CLIs and our local validator."""

TEXT = {"type": "string"}
INT = {"type": "integer"}


def obj(**fields):
    return dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )


def array(item):
    return dict(type="array", items=item)


def keyed(ids, item):
    return obj(**dict.fromkeys(ids, item))


def shares(cat):
    return keyed([*cat, "none"], INT)


def page(cat):
    return obj(best=dict(type="string", enum=[*cat, "none"]), shares=shares(cat))


def full_post(cat):
    need = array(obj(options=array(TEXT), quote=TEXT))
    return obj(
        shares=shares(cat),
        level=dict(type="string", enum=["student", "experienced"]),
        duties=need,
        required=need,
        preferred=need,
        gates=array(obj(type=TEXT, quote=TEXT)),
        tools=array(TEXT),
    )


SUPPORT = array(
    obj(
        id=TEXT,
        need=INT,
        bullet=INT,
        grade=dict(type="integer", enum=[2, 3]),
        quote=TEXT,
    )
)
ORDER = array(obj(id=TEXT, reason=TEXT, bullet=INT))
SWAPS = array(obj(current=TEXT, replacement=TEXT))
ALTERNATIVES = obj(focused=ORDER, swaps=SWAPS, unproved=array(TEXT))
ADVICE = obj(
    pulls=TEXT, drop=array(TEXT), move_up=array(TEXT), swaps=SWAPS, order=array(TEXT)
)
EVIDENCE = array(
    obj(
        title=TEXT,
        section=dict(type="string", enum=["projects", "experience", "skills"]),
        need=INT,
        grade=dict(type="integer", enum=[0, 1, 2, 3]),
        quote=TEXT,
    )
)


def validate(value, schema, path="$"):
    kind = schema["type"]
    expected = {"integer": int, "string": str, "object": dict, "array": list}[kind]
    if type(value) is not expected:
        raise ValueError(f"{path}: expected {kind}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{path}: expected one of {schema['enum']}")
    if kind == "object":
        fields = schema["properties"]
        for k, sub in fields.items():
            if k not in value:
                raise ValueError(f"{path}: missing key {k!r}")
            validate(value[k], sub, f"{path}.{k}")
        if value.keys() - fields.keys():
            raise ValueError(
                f"{path}: unexpected keys {sorted(value.keys() - fields.keys())}"
            )
    if kind == "array":
        for n, item in enumerate(value):
            validate(item, schema["items"], f"{path}[{n}]")


def rows(items, schema):
    """Project named fields onto the existing internal row order, independent of JSON order."""
    return [[item[k] for k in schema["items"]["properties"]] for item in items]
