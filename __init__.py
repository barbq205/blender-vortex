bl_info = {
    "name": "Vortex Loader",
    "author": "barbq",
    "version": (0, 0, 2),
    "blender": (3, 6, 0),
    "location": "File > Import/Export and 3D View > Sidebar > Vortex Loader",
    "description": "Import and export Vortex places and download user avatars",
    "category": "Import-Export",
}

from . import auto_load

auto_load.init()


def register():
    auto_load.register()


def unregister():
    auto_load.unregister()
