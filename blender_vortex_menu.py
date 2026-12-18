import bpy

from .vortex_avatar_downloader import spawn_user
from .import_json import IMPORT_OT_vortex_json
from .export_json import EXPORT_OT_vortex_json


class VORTEXLOADER_OT_load_user_avatar(bpy.types.Operator):
    bl_idname = "vortex_loader.load_user_avatar"
    bl_label = "Load User Avatar"
    bl_description = "Load an avatar using its Vortex User ID"

    def execute(self, context):
        user_id = context.scene.vortex_user_id
        try:
            spawn_user(user_id)
        except Exception as error:
            self.report({"ERROR"}, "Failed to load avatar: " + str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Loaded avatar for User ID " + str(user_id))
        return {"FINISHED"}


class VORTEXLOADER_PT_avatar_downloader(bpy.types.Panel):
    bl_idname = "VORTEXLOADER_PT_avatar_downloader"
    bl_label = "Avatar Downloader"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Vortex Loader"

    def draw(self, context):
        layout = self.layout
        layout.prop(context.scene, "vortex_user_id", text="User ID")
        layout.operator(
            VORTEXLOADER_OT_load_user_avatar.bl_idname,
            text="Load User Avatar",
            icon="USER",
        )


classes = (
    VORTEXLOADER_OT_load_user_avatar,
    VORTEXLOADER_PT_avatar_downloader,
)


def menu_func_import(self, context):
    self.layout.operator(
        IMPORT_OT_vortex_json.bl_idname,
        text="Vortex Place (.json, .vrtx)",
    )


def menu_func_export(self, context):
    self.layout.operator(
        EXPORT_OT_vortex_json.bl_idname,
        text="Vortex Place (.json, .vrtx)",
    )


def register():
    bpy.types.Scene.vortex_user_id = bpy.props.IntProperty(
        name="User ID",
        description="Vortex User ID",
        default=95964,
        min=1,
    )
    bpy.types.TOPBAR_MT_file_import.append(menu_func_import)
    bpy.types.TOPBAR_MT_file_export.append(menu_func_export)


def unregister():
    del bpy.types.Scene.vortex_user_id
    bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
    bpy.types.TOPBAR_MT_file_export.remove(menu_func_export)
