import bpy
from bpy_extras.io_utils import ImportHelper

from . import constants
from .vortex_avatar_downloader import (
    load_catalog_accessory,
    load_catalog_texture,
    load_custom_accessory,
    load_custom_texture,
    spawn_user,
)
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


class VORTEXLOADER_OT_load_catalog_accessory(bpy.types.Operator):
    bl_idname = "vortex_loader.load_catalog_accessory"
    bl_label = "Load Catalog Accessory"
    bl_description = "Download a catalog accessory by Asset ID and attach it to the avatar"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        asset_id = context.scene.vortex_asset_id
        try:
            _, bone_name = load_catalog_accessory(asset_id)
        except Exception as error:
            self.report({"ERROR"}, "Failed to load accessory: " + str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Attached accessory " + str(asset_id) + " to " + bone_name)
        return {"FINISHED"}


class VORTEXLOADER_OT_load_custom_accessory(bpy.types.Operator, ImportHelper):
    bl_idname = "vortex_loader.load_custom_accessory"
    bl_label = "Load Custom Accessory"
    bl_description = "Import a local 3D model and attach it on top of the avatar's head"
    bl_options = {"REGISTER", "UNDO"}

    filter_glob: bpy.props.StringProperty(default="*.glb;*.gltf;*.obj;*.fbx", options={"HIDDEN"})

    def execute(self, context):
        try:
            load_custom_accessory(self.filepath)
        except Exception as error:
            self.report({"ERROR"}, "Failed to load accessory: " + str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Attached custom accessory to Head")
        return {"FINISHED"}


class VORTEXLOADER_OT_load_catalog_texture(bpy.types.Operator):
    bl_idname = "vortex_loader.load_catalog_texture"
    bl_label = "Load Catalog Texture"
    bl_description = "Download a face, shirt or pants texture by ID and apply it to the avatar"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        texture_id = context.scene.vortex_texture_id
        slot_name = context.scene.vortex_texture_slot
        try:
            load_catalog_texture(texture_id, slot_name)
        except Exception as error:
            self.report({"ERROR"}, "Failed to load texture: " + str(error))
            return {"CANCELLED"}
        label = constants.TEXTURE_SLOT_LABELS[slot_name]
        self.report({"INFO"}, "Applied texture " + str(texture_id) + " to " + label)
        return {"FINISHED"}


class VORTEXLOADER_OT_load_custom_texture(bpy.types.Operator, ImportHelper):
    bl_idname = "vortex_loader.load_custom_texture"
    bl_label = "Load Custom Texture"
    bl_description = "Apply a local image to the selected target slot of the avatar"
    bl_options = {"REGISTER", "UNDO"}

    filter_glob: bpy.props.StringProperty(default="*.png;*.jpg;*.jpeg;*.webp", options={"HIDDEN"})

    def execute(self, context):
        slot_name = context.scene.vortex_texture_slot
        try:
            load_custom_texture(self.filepath, slot_name)
        except Exception as error:
            self.report({"ERROR"}, "Failed to load texture: " + str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Applied custom texture to " + constants.TEXTURE_SLOT_LABELS[slot_name])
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


class VORTEXLOADER_PT_accessory_importer(bpy.types.Panel):
    bl_idname = "VORTEXLOADER_PT_accessory_importer"
    bl_label = "Accessory Importer"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Vortex Loader"
    bl_order = 1

    def draw(self, context):
        layout = self.layout
        layout.prop(context.scene, "vortex_asset_id", text="Asset ID")
        layout.operator(
            VORTEXLOADER_OT_load_catalog_accessory.bl_idname,
            text="Load Catalog Accessory",
            icon="IMPORT",
        )
        layout.separator()
        layout.operator(
            VORTEXLOADER_OT_load_custom_accessory.bl_idname,
            text="Load Custom Accessory",
            icon="FILE_FOLDER",
        )


class VORTEXLOADER_PT_texture_loader(bpy.types.Panel):
    bl_idname = "VORTEXLOADER_PT_texture_loader"
    bl_label = "Face & Clothing Loader"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Vortex Loader"
    bl_order = 2

    def draw(self, context):
        layout = self.layout
        layout.prop(context.scene, "vortex_texture_slot", text="Target Slot")
        layout.prop(context.scene, "vortex_texture_id", text="Clothing / Face ID")
        layout.operator(
            VORTEXLOADER_OT_load_catalog_texture.bl_idname,
            text="Load Catalog Texture",
            icon="IMPORT",
        )
        layout.separator()
        layout.operator(
            VORTEXLOADER_OT_load_custom_texture.bl_idname,
            text="Load Custom Texture",
            icon="FILE_IMAGE",
        )


classes = (
    VORTEXLOADER_OT_load_user_avatar,
    VORTEXLOADER_PT_avatar_downloader,
    VORTEXLOADER_OT_load_catalog_accessory,
    VORTEXLOADER_OT_load_custom_accessory,
    VORTEXLOADER_PT_accessory_importer,
    VORTEXLOADER_OT_load_catalog_texture,
    VORTEXLOADER_OT_load_custom_texture,
    VORTEXLOADER_PT_texture_loader,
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
    bpy.types.Scene.vortex_asset_id = bpy.props.IntProperty(
        name="Asset ID",
        description="Vortex catalog Asset ID",
        default=1,
        min=1,
    )
    bpy.types.Scene.vortex_texture_slot = bpy.props.EnumProperty(
        name="Target Slot",
        description="Texture slot of the avatar to replace",
        items=constants.TEXTURE_SLOT_ITEMS,
        default="FACE_TEXTURE",
    )
    bpy.types.Scene.vortex_texture_id = bpy.props.IntProperty(
        name="Clothing / Face ID",
        description="Vortex clothing or face ID",
        default=1,
        min=1,
    )
    bpy.types.TOPBAR_MT_file_import.append(menu_func_import)
    bpy.types.TOPBAR_MT_file_export.append(menu_func_export)


def unregister():
    del bpy.types.Scene.vortex_user_id
    del bpy.types.Scene.vortex_asset_id
    del bpy.types.Scene.vortex_texture_slot
    del bpy.types.Scene.vortex_texture_id
    bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
    bpy.types.TOPBAR_MT_file_export.remove(menu_func_export)
