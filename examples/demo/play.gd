extends SceneTree

# Select a material by name so a static scan cannot see the complete path.
func _init() -> void:
    var args = OS.get_cmdline_user_args()
    var skin = args[0] if not args.is_empty() else "red"
    if skin not in ["red", "blue", "gold"]:
        printerr("Choose red, blue or gold")
        quit(2)
        return
    var material = load("res://skins/%s.tres" % skin)
    if material == null:
        quit(1)
        return
    print("Selected ", skin, " skin ", material.albedo_color)
    quit()
