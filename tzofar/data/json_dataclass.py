from dataclasses import dataclass, field, fields
from typing import TypeVar, get_origin, get_args

T = TypeVar("T")
type JsonKey = str | int

type JSONObject = str | int | float | bool | None | list[JSONObject] | dict[str, JSONObject]

JSON_DESERIALIZATION_PATH = "json_deserialization_path"
JSON_SERIALIZATION_PATH = "json_serialization_path"
JSON_DESERIALIZATION_NAME = "json_deserialization_name"
JSON_SERIALIZATION_NAME = "json_serialization_name"
FORCE_SERIALIZE = "force_serialize"


class TopLevelObject:
    instance = None

    def __new__(cls):
        if cls.instance is None:
            cls.instance = super().__new__(cls)
        return cls.instance


class JSONDataclassNamespace(dict):
    """
    A custom dictionary used during class definition to track
    the 'path' state without global variables.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.current_serialization_path = []
        self.current_deserialization_path = []

    def set_serialization_path(self, path: list[str | int]):
        self.current_serialization_path = path

    def set_deserialization_path(self, path: list[str | int]):
        self.current_deserialization_path = path


class JSONDataclassMeta(type):
    """Metaclass that intercepts the class definition process."""

    @classmethod
    def __prepare__(metacls, name, bases):
        # This creates the namespace (locals()) for the class body
        return JSONDataclassNamespace()

    def __new__(metacls, name, bases, classdict):
        # We extract the current_path logic from the current_path
        # before creating the final class object
        cls = super().__new__(metacls, name, bases, classdict)
        return dataclass(cls, kw_only=True)


def _get_json_dataclass_namespace() -> JSONDataclassNamespace:
    import inspect
    # Look back at the frame where the class is being defined
    frame = inspect.currentframe().f_back.f_back
    if isinstance(frame.f_locals, JSONDataclassNamespace):
        return frame.f_locals

    raise TypeError(f"Called from a wrong frame. See JSONDataclass")


def set_serialization_path(path: list[JsonKey]):
    """
    This finds the 'current_serialization_path' currently being used by the
    Python interpreter to define the class and updates its path.
    """
    _get_json_dataclass_namespace().set_serialization_path(path)


def set_deserialization_path(path: list[JsonKey]):
    """
    This finds the 'current_deserialization_path' currently being used by the
    Python interpreter to define the class and updates its path.
    """
    _get_json_dataclass_namespace().set_deserialization_path(path)


def mapped_field(deserialization_name: JsonKey | TopLevelObject = None, serialization_name: str = None,
                 force_serialize=False, **kwargs):
    """Captures the path from the local class-definition namespace."""
    namespace = _get_json_dataclass_namespace()
    serialization_path = list(namespace.current_serialization_path)
    deserialization_path = list(namespace.current_deserialization_path)

    return field(
        metadata={
            JSON_DESERIALIZATION_PATH: deserialization_path,
            JSON_SERIALIZATION_PATH: serialization_path,
            JSON_DESERIALIZATION_NAME: deserialization_name,
            JSON_SERIALIZATION_NAME: serialization_name,
            FORCE_SERIALIZE: force_serialize
        },
        **kwargs
    )


class JSONDataclass(metaclass=JSONDataclassMeta):
    @classmethod
    def from_data(cls: T, data: JSONObject) -> T:
        init_args = {}
        for f in fields(cls):
            if not f.init:
                continue

            path = f.metadata.get(JSON_DESERIALIZATION_PATH, [])
            json_key = f.metadata.get(JSON_DESERIALIZATION_NAME, f.name)

            # 1. Navigate to the correct level in the JSON
            val = data
            raw_value = val
            if json_key is not TopLevelObject():
                try:
                    for step in path:
                        val = val[step]
                    raw_value = val[json_key]
                except (KeyError, TypeError, IndexError):
                    if f.default is not f.default_factory:
                        init_args[f.name] = f.default
                        continue

                    # This is for when (integer) indexes are used when parsing lists
                    full_path = path + [json_key]
                    full_path = [str(step) for step in full_path]
                    raise KeyError(f"Missing key: {'->'.join(full_path)}\nIn data {data}")

            # 2. Handle Recursion for JSONDataclass types
            field_type = f.type

            # Check if it's a direct JSONDataclass subclass
            if isinstance(field_type, type) and issubclass(field_type, JSONDataclass):
                init_args[f.name] = field_type.from_data(raw_value)
            # Check if it's a List[JSONDataclass]
            elif get_origin(field_type) is list:
                inner_type = get_args(field_type)[0]
                if isinstance(inner_type, type) and issubclass(inner_type, JSONDataclass):
                    init_args[f.name] = [inner_type.from_data(i) for i in raw_value]
                else:
                    init_args[f.name] = [inner_type(v) for v in raw_value]
            elif get_origin(field_type) is dict:
                key_type, value_type = get_args(field_type)
                if isinstance(value_type, type) and issubclass(value_type, JSONDataclass):
                    init_args[f.name] = {key_type(k): value_type.from_data(v) for k, v in raw_value.items()}
                else:
                    init_args[f.name] = {key_type(k): value_type(v) for k, v in raw_value.items()}
            else:
                init_args[f.name] = field_type(raw_value)

        return cls(**init_args)

    def to_dict(self) -> JSONObject:
        data = {}
        for f in fields(self):
            path = f.metadata.get(JSON_SERIALIZATION_PATH, [])
            serialization_name = f.metadata.get(JSON_SERIALIZATION_NAME)

            # Serialize if force_serialize is set or serialization_name is explicitly set
            if serialization_name is None:
                if f.metadata.get(FORCE_SERIALIZE):
                    serialization_name = f.name
                else:
                    continue

            value = getattr(self, f.name)

            # Handle JSONDataclass, lists and dicts
            if isinstance(value, JSONDataclass):
                value = value.to_dict()
            elif isinstance(value, list):
                value = [v.to_dict() if isinstance(v, JSONDataclass) else v for v in value]
            elif isinstance(value, dict):
                value = {
                    key: raw_value.to_dict() if isinstance(value, JSONDataclass) else raw_value
                    for key, raw_value in value.items()
                }

            # Build the nested dictionary structure
            current_level = data
            for step in path:
                current_level[step] = current_level.get(step, {})
                current_level = current_level[step]

            current_level[serialization_name] = value

        return data
