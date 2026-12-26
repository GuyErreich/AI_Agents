# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Inspect one evaluated mesh at the current frame without writing any files.

Run in background mode with the command in the parent skill.
Only use a trusted file. Scripted drivers may be inactive with auto-execution off.
The dependency graph can differ from a final render. Excludes other objects and
unrealized instances. This checks connectivity and size, not self-intersection.
"""

import json
import sys

import bmesh
import bpy


def report(obj: bpy.types.Object) -> dict[str, str | int]:
    """Count topology and winding problems on an evaluated copy."""
    if obj.type != "MESH":
        raise TypeError("Choose a mesh object in the active scene")
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    temp = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(temp)
        temp.calc_loop_triangles()
        return dict(
            object=obj.name,
            frame=bpy.context.scene.frame_current,
            base_vertices=len(obj.data.vertices),
            vertices=len(bm.verts),
            triangles=len(temp.loop_triangles),
            quads=sum(len(f.verts) == 4 for f in bm.faces),
            other_faces=sum(len(f.verts) != 4 for f in bm.faces),
            boundaries=sum(e.is_boundary for e in bm.edges),
            wires=sum(e.is_wire for e in bm.edges),
            multi_face_edges=sum(len(e.link_faces) > 2 for e in bm.edges),
            inconsistent_winding=sum(
                e.is_manifold and not e.is_contiguous for e in bm.edges
            ),
            zero_area=sum(f.calc_area() == 0 for f in bm.faces),
            loose_vertices=sum(not v.link_edges for v in bm.verts),
            keys=len(obj.data.shape_keys.key_blocks) if obj.data.shape_keys else 0,
        )
    finally:
        bm.free()
        evaluated.to_mesh_clear()


if __name__ == "__main__":
    if not bpy.app.background:
        raise RuntimeError("Run this diagnostic in a background instance")
    (name,) = sys.argv[sys.argv.index("--") + 1 :]
    print("FORM_REPORT", json.dumps(report(bpy.context.scene.objects[name])))
