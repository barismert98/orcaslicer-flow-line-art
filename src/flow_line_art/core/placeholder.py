"""The base the user slices. Its top layers are replaced by the art."""
from __future__ import annotations

import io
import struct
from dataclasses import dataclass
import zipfile


def _prism(rim: list, bottom: float, top: float) -> list:
    triangles = []
    for a, b in zip(rim, rim[1:] + rim[:1]):
        triangles.append(((0.0, 0.0, bottom), (*b, bottom), (*a, bottom)))
        triangles.append(((0.0, 0.0, top), (*a, top), (*b, top)))
        triangles.append(((*a, bottom), (*b, bottom), (*b, top)))
        triangles.append(((*a, bottom), (*b, top), (*a, top)))
    return triangles


def base_stl(rim: list, height: float) -> bytes:
    """Binary STL of a closed prism standing on z = 0, for a print in one filament."""
    triangles = _prism(rim, 0.0, height)
    out = bytearray(b"Flow Line Art placeholder".ljust(80, b"\0"))
    out += struct.pack("<I", len(triangles))
    for triangle in triangles:
        out += struct.pack("<3f", 0.0, 0.0, 0.0)
        for vertex in triangle:
            out += struct.pack("<3f", *vertex)
        out += b"\0\0"
    return bytes(out)


def _shared_vertices(triangles: list) -> tuple:
    """Vertices without repeats, and the triangles as indices into them.

    OrcaSlicer's 3MF route keeps a mesh as written, and its slicer joins triangles through
    shared vertices. Loose triangles shorter than 2 mm are lost when it closes the outlines.
    """
    index = {}
    cells = [tuple(index.setdefault(vertex, len(index)) for vertex in triangle) for triangle in triangles]
    return list(index), cells


def _mesh_object(object_id: int, triangles: list) -> str:
    vertices, indexed = _shared_vertices(triangles)
    points = "".join(f'<vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in vertices)
    cells = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in indexed)
    return f'<object id="{object_id}" p:UUID="{_uuid(object_id)}" type="model"><mesh><vertices>{points}</vertices><triangles>{cells}</triangles></mesh></object>'


def _uuid(number: int) -> str:
    return f"{number:08x}-81cb-4c03-9d28-80fed5dfa1dc"


_HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n'
_NAMESPACES = (
    'unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
    'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
    'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"'
)
_OBJECTS_PATH = "/3D/Objects/flow_line_art_disc.model"
_PART = '<part id="{id}" subtype="normal_part"><metadata key="name" value="{name}"/><metadata key="extruder" value="{filament}"/></part>'


@dataclass(frozen=True)
class TwoPartObject:
    """One object on the plate: a base part and an art part stacked on it."""
    name: str
    rim: list
    base_height: float
    total_height: float
    position: tuple


def two_filament_3mf(
    rim: list,
    base_height: float,
    total_height: float,
    base_filament: int,
    art_filament: int,
    position: tuple,
    app_version: str,
) -> bytes:
    """A 3MF of one object in two stacked parts, each assigned to its own filament (1-based).

    It holds no project settings, so OrcaSlicer takes only its geometry and part filaments
    and keeps the current presets. `app_version` must be the running version: an older
    tag makes OrcaSlicer show a message about old project files.
    """
    disc = TwoPartObject("flow_line_art_disc", rim, base_height, total_height, position)
    return objects_3mf([disc], base_filament, art_filament, app_version)


def objects_3mf(objects: list, base_filament: int, art_filament: int, app_version: str) -> bytes:
    """A 3MF of several two-part objects, each placed where it asks, written as `two_filament_3mf` writes one."""
    meshes, components, items, settings = [], [], [], []
    for index, item in enumerate(objects):
        base_id, art_id, object_id = 2 * index + 1, 2 * index + 2, 2 * len(objects) + 1 + index
        meshes.append(_mesh_object(base_id, _prism(item.rim, 0.0, item.base_height)))
        meshes.append(_mesh_object(art_id, _prism(item.rim, item.base_height, item.total_height)))
        components.append(
            f'<object id="{object_id}" p:UUID="{_uuid(object_id)}" type="model"><components>'
            f'<component p:path="{_OBJECTS_PATH}" objectid="{base_id}" p:UUID="{_uuid(1000 + base_id)}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
            f'<component p:path="{_OBJECTS_PATH}" objectid="{art_id}" p:UUID="{_uuid(1000 + art_id)}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
            "</components></object>"
        )
        x, y = item.position
        items.append(f'<item objectid="{object_id}" p:UUID="{_uuid(2000 + index)}" transform="1 0 0 0 1 0 0 0 1 {x:.3f} {y:.3f} 0" printable="1"/>')
        settings.append(
            f'<object id="{object_id}"><metadata key="name" value="{item.name}"/><metadata key="extruder" value="{base_filament}"/>'
            + _PART.format(id=base_id, name="Base", filament=base_filament)
            + _PART.format(id=art_id, name="Art", filament=art_filament)
            + "</object>"
        )
    root = (
        f"{_HEADER}<model {_NAMESPACES}>"
        '<metadata name="Application">BambuStudio-02.08.01.55</metadata>'
        f'<metadata name="OrcaSlicer">{app_version}</metadata>'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>'
        f'<resources>{"".join(components)}</resources><build p:UUID="{_uuid(3000)}">{"".join(items)}</build></model>\n'
    )
    mesh_file = (
        f"{_HEADER}<model {_NAMESPACES}>"
        '<metadata name="BambuStudio:3mfVersion">1</metadata>'
        f"<resources>{''.join(meshes)}</resources><build/></model>\n"
    )
    files = {
        "[Content_Types].xml": (
            f'{_HEADER}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>\n'
        ),
        "_rels/.rels": (
            f'{_HEADER}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>\n'
        ),
        "3D/3dmodel.model": root,
        "3D/_rels/3dmodel.model.rels": (
            f'{_HEADER}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Target="{_OBJECTS_PATH}" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>\n'
        ),
        _OBJECTS_PATH[1:]: mesh_file,
        "Metadata/model_settings.config": f"{_HEADER}<config>{''.join(settings)}</config>\n",
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(path, content)
    return buffer.getvalue()
