import json
import math
import os
import uuid
import zipfile

import bpy
from mathutils import Matrix, Quaternion


AXIS_CONVERSION = Matrix((
    (-1, 0, 0),
    (0, 0, 1),
    (0, 1, 0),
))


def convert_position(location):
    return AXIS_CONVERSION @ location


def convert_rotation(quaternion):
    blender_rotation = quaternion.to_matrix()
    target_rotation = AXIS_CONVERSION @ blender_rotation @ AXIS_CONVERSION.inverted()
    return target_rotation.to_quaternion()


def get_color(obj):
    if "object_color" in obj:
        color = obj["object_color"]
        return {
            "r": float(color[0]),
            "g": float(color[1]),
            "b": float(color[2]),
            "a": float(color[3]) if len(color) > 3 else 1.0,
        }
    if obj.data is not None and hasattr(obj.data, "materials") and obj.data.materials:
        color = obj.data.materials[0].diffuse_color
        return {
            "r": float(color[0]),
            "g": float(color[1]),
            "b": float(color[2]),
            "a": float(color[3]),
        }
    color = obj.color
    return {
        "r": float(color[0]),
        "g": float(color[1]),
        "b": float(color[2]),
        "a": float(color[3]),
    }


def get_material_name(obj):
    keywords = ("Plastic", "Paint", "Metal", "Wood", "Grass", "Smooth")
    for slot in obj.material_slots:
        if slot.material is None:
            continue
        name = slot.material.name.lower()
        for keyword in keywords:
            if name == keyword.lower() or name.startswith(keyword.lower()) or keyword.lower() in name:
                return keyword
    return "Plastic"


def export_object(obj):
    position = convert_position(obj.matrix_world.translation)
    rotation = convert_rotation(obj.matrix_world.to_quaternion())
    dimensions = obj.dimensions
    return {
        "name": obj.name,
        "position": {
            "x": float(position.x),
            "y": float(position.y),
            "z": float(position.z),
        },
        "rotation": {
            "x": float(rotation.x),
            "y": float(rotation.y),
            "z": float(rotation.z),
            "w": float(rotation.w),
        },
        "scale": {
            "x": float(dimensions.x),
            "y": float(dimensions.z),
            "z": float(dimensions.y),
        },
        "color": get_color(obj),
        "material": get_material_name(obj),
        "group": obj.parent.name if obj.parent and obj.parent.type == "EMPTY" else None,
        "cast_shadow": bool(obj.visible_shadow),
        "anchored": bool(obj.get("anchored", True)),
        "can_collide": bool(obj.get("can_collide", True)),
        "spawn_location": bool(obj.get("spawn_location", False)),
        "baseplate": bool(obj.get("baseplate", False)),
        "custom_appearance": bool(obj.get("custom_appearance", obj.get("custom_appearence", False))),
        "truss": bool(obj.get("truss", False)),
        "textures": obj.get("textures", []),
    }


def find_export_sun():
    first_sun = None
    for obj in bpy.context.scene.objects:
        if obj.type != "LIGHT" or obj.data.type != "SUN":
            continue
        if first_sun is None:
            first_sun = obj
        if bool(obj.get("vortex_main_sun", False)):
            return obj
    return first_sun


def color_to_rgba(color):
    return {
        "r": float(color[0]),
        "g": float(color[1]),
        "b": float(color[2]),
        "a": 1.0,
    }


def get_sun_info():
    result = {
        "ambient_color": {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0},
        "brightness": 2000,
        "sun_color": {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0},
        "sun_illuminance": 8000,
        "sun_shadow_maps_enabled": True,
        "sun_rotation": {"x": -0.39447272, "y": 0.43916786, "z": 0.22334667, "w": 0.775654},
    }
    sun = find_export_sun()
    if sun is None:
        return result
    sun_data = sun.data
    result["sun_color"] = color_to_rgba(sun_data.color)
    result["sun_shadow_maps_enabled"] = bool(sun_data.use_shadow)
    rotation = convert_rotation(sun.matrix_world.to_quaternion()) @ Quaternion((1, 0, 0), math.radians(-90))
    result["sun_rotation"] = {
        "x": float(rotation.x),
        "y": float(rotation.y),
        "z": float(rotation.z),
        "w": float(rotation.w),
    }
    result["sun_illuminance"] = float(sun_data.energy * 1000.0)
    result["brightness"] = float(sun_data.energy * 125.0)
    return result


def export_group(obj):
    position = convert_position(obj.matrix_world.translation)
    rotation = convert_rotation(obj.matrix_world.to_quaternion())
    group_id = str(obj.get("vortex_group_id", obj.name))
    result = {
        "id": group_id,
        "name": obj.name,
        "position": {"x": float(position.x), "y": float(position.y), "z": float(position.z)},
        "rotation": {
            "x": float(rotation.x),
            "y": float(rotation.y),
            "z": float(rotation.z),
            "w": float(rotation.w),
        },
    }
    if obj.parent and obj.parent.type == "EMPTY":
        result["parent"] = str(obj.parent.get("vortex_group_id", obj.parent.name))
    if "group" in obj:
        value = obj["group"]
        if hasattr(value, "to_dict"):
            result.update(value.to_dict())
    return result


def write_vrtx(filepath, export_data):
    with zipfile.ZipFile(filepath, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "project.json",
            json.dumps(export_data, indent=2, ensure_ascii=False),
        )


class EXPORT_OT_vortex_json(bpy.types.Operator):
    bl_idname = "export_scene.vortex_json"
    bl_label = "Export Vortex Place"
    bl_description = "Export the scene to Vortex JSON or VRTX format"
    bl_options = {"REGISTER"}

    filepath: bpy.props.StringProperty(name="File Path", description="Path to export file", subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default="*.json;*.vrtx", options={"HIDDEN"})
    selected_only: bpy.props.BoolProperty(
        name="Selected Objects Only",
        description="Only export selected mesh objects",
        default=False,
    )

    def execute(self, context):
        if self.selected_only:
            objects = [obj for obj in context.selected_objects if obj.type == "MESH"]
        else:
            objects = [obj for obj in context.scene.objects if obj.type == "MESH"]

        groups = [
            export_group(obj)
            for obj in context.scene.objects
            if obj.type == "EMPTY"
        ]
        try:
            export_data = {
                "project_version": 1,
                "project_id": uuid.uuid4().hex,
                "parts": [export_object(obj) for obj in objects],
                "lighting": get_sun_info(),
                "groups": groups,
            }
            if self.filepath.lower().endswith(".vrtx"):
                write_vrtx(self.filepath, export_data)
            else:
                with open(self.filepath, "w", encoding="utf-8") as file:
                    json.dump(export_data, file, indent=2, ensure_ascii=False)
        except Exception as error:
            self.report({"ERROR"}, "Export failed: " + str(error))
            return {"CANCELLED"}

        self.report({"INFO"}, "Exported " + str(len(objects)) + " objects")
        return {"FINISHED"}

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = "export.json"
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}


def menu_export(self, context):
    self.layout.operator(
        EXPORT_OT_vortex_json.bl_idname,
        text="Vortex Place (.json, .vrtx)",
    )




