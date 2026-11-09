extends CanvasLayer

signal closed

var guard = null

@onready var flag_input: LineEdit = $Root/Center/Panel/Margin/VBox/FlagInput
@onready var status_label: Label = $Root/Center/Panel/Margin/VBox/StatusLabel
@onready var submit_button: Button = $Root/Center/Panel/Margin/VBox/SubmitButton


func _ready() -> void:
	visible = false


func open() -> void:
	visible = true
	flag_input.text = ""
	flag_input.editable = true
	submit_button.disabled = false
	_set_status("", Color.WHITE)
	flag_input.grab_focus()


func close() -> void:
	visible = false


func _on_flag_submitted(_text: String) -> void:
	_submit()


func _on_submit_pressed() -> void:
	_submit()


func _on_close_pressed() -> void:
	visible = false
	closed.emit()


func _submit() -> void:
	var value := flag_input.text.strip_edges()
	if value.is_empty():
		_set_status("Enter a flag.", Color(1.0, 0.8, 0.3))
		return

	if _validate_flag(value):
		_set_status("Correct!", Color(0.3, 1.0, 0.5))
		flag_input.editable = false
		submit_button.disabled = true
	else:
		_set_status("Incorrect flag.", Color(1.0, 0.35, 0.35))


func _set_status(text: String, color: Color) -> void:
	status_label.text = text
	status_label.add_theme_color_override("font_color", color)


func set_guard(g) -> void:
	guard = g


# The flag is validated by the native GDExtension.
func _validate_flag(value: String) -> bool:
	if guard != null:
		return bool(guard.call("check_flag", value))

	return false
