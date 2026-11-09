"""
	Copyright 2020 Google LLC
	
	Licensed under the Apache License, Version 2.0 (the "License");
	you may not use this file except in compliance with the License.
	You may obtain a copy of the License at
	
		https://www.apache.org/licenses/LICENSE-2.0
	
	Unless required by applicable law or agreed to in writing, software
	distributed under the License is distributed on an "AS IS" BASIS,
	WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
	See the License for the specific language governing permissions and
	limitations under the License.
"""

extends Node2D

const ChallengeDialogScene = preload("res://src/ui/ChallengeDialog.tscn")

var score = 0
var player_node
var canvas_node
var level_select_node = null
var camera_node
var player_init_position
var is_story_mode = false
var score_timer
var challenge_dialog
var challenge_guard

var current_level = 'Level_1_1'
var current_level_instance
var tile_factory_instance = null

var instantiated_obstacles = []

var level_name_map = { 'Level_1_1': 'level 1-1', 'Level_1_2': 'level 1-2',}
var level_name_reverse_map = { 'level 1-1': 'Level_1_1', 
							'level 1-2': 'Level_1_2',}

func load_level(level_name):
	# we can't have duplicate or overlapping levels
	unload_current_level()
	var level_full_path = 'res://levels/' + level_name + '.tscn'
	var level_to_load = load(level_full_path).instantiate()
	current_level_instance = level_to_load
	add_child(level_to_load)


func unload_current_level():
	if current_level_instance != null:
		current_level_instance.queue_free()
		current_level_instance = null


# iterate throught all the instantiated obstacles during game play for
# endless mode, and free them
func unload_instantiated_obstacles():
	for obstacle in instantiated_obstacles:
		obstacle.queue_free()
	instantiated_obstacles = []
	
	
func start_game():
	randomize()
	if challenge_guard != null:
		challenge_guard.call("reset")
	if challenge_dialog != null:
		challenge_dialog.visible = false
	if is_story_mode:
		unload_instantiated_obstacles()
		load_level(current_level)
	else:
		unload_current_level()
		unload_instantiated_obstacles()
		if tile_factory_instance != null:
			tile_factory_instance.queue_free()
			tile_factory_instance = null
		camera_node.reset_smoothing()
		tile_factory_instance = load('res://tiles/TileFactory.tscn').instantiate()
		tile_factory_instance.instantiated = true
		add_child(tile_factory_instance)
		tile_factory_instance.randomly_load_next_tile()

	canvas_node.show_score_counter()
	score = 0
	canvas_node.hide_start_screen()
	canvas_node.show_in_game_screen()
	canvas_node.set_score(score)
	score_timer.start()
	player_node.start_game()


func end_game():
	score_timer.stop()
	player_node.end_game()
	canvas_node.hide_in_game_screen()
	canvas_node.set_end_screen_score(score)
	canvas_node.show_end_screen()


func finished_level():
	camera_node.unlock_camera()
	canvas_node.show_level_complete_screen()


func proceed_to_next_level():
	camera_node.lock_camera()
	canvas_node.hide_level_complete_screen()
	player_node.end_game()
	canvas_node.hide_in_game_screen()
	to_main_screen()


func restart_game():
	player_node.reset_dot_position()
	canvas_node.hide_end_screen()
	start_game()


func to_main_screen():
	if challenge_dialog != null:
		challenge_dialog.visible = false
	player_node.reset_dot_position()
	canvas_node.hide_end_screen()
	canvas_node.show_start_screen()


func load_level_select_screen():
	level_select_node = load('res://levels/LevelSelector.tscn').instantiate()
	level_select_node.init()
	add_child(level_select_node)
	unload_current_level()
	unload_instantiated_obstacles()
	canvas_node.hide_start_screen()
	# now move camera to the level select scene
	player_node.hide()
	player_node.position.y = 20


func set_level(level_name):
	current_level = level_name_reverse_map[level_name.to_lower()]
	level_select_node.queue_free()
	player_node.show()
	player_node.position.y = 892
	canvas_node.show_start_screen()
	enable_story_mode()
	

func enable_story_mode():
	is_story_mode = true
	$CanvasLayer/story_mode_label.text = '[u]' + \
		level_name_map[current_level] + '[/u]'
	$CanvasLayer/endless_mode_label.text = 'endless'


func enable_endless_mode():
	is_story_mode = false
	$CanvasLayer/story_mode_label.text = level_name_map[current_level]
	$CanvasLayer/endless_mode_label.text = '[u]endless[/u]'


# since our camera is locked on the player, we also need to move the
# background along with the player to make the map seem infinite
func sync_player_background_y():
	var y_delta = player_node.position.y - player_init_position.y

func _ensure_input_action():
	if InputMap.has_action("switch_direction"):
		return
	InputMap.add_action("switch_direction")
	var event := InputEventKey.new()
	event.physical_keycode = KEY_SPACE
	InputMap.action_add_event("switch_direction", event)


func _ready():
	_ensure_input_action()
	# to save time, find node is only executed once
	player_node = $Player
	canvas_node = $CanvasLayer
	camera_node = player_node.find_child('Camera2D')

	challenge_dialog = ChallengeDialogScene.instantiate()
	add_child(challenge_dialog)
	challenge_dialog.closed.connect(to_main_screen)

	challenge_guard = ClassDB.instantiate("ChallengeGuard")
	if challenge_guard == null:
		push_error("native module is not loaded")
	else:
		challenge_dialog.set_guard(challenge_guard)

	score_timer = $Timer
	
	player_init_position = player_node.position
	
	# we need to initialize the UI elements to reflect the current mode
	if is_story_mode: 
		enable_story_mode() 
	else: 
		enable_endless_mode()

func _process(delta):
	sync_player_background_y()

func _on_Timer_timeout():
	if challenge_guard == null:
		return
	score = int(challenge_guard.call("add_point"))
	canvas_node.set_score(score)
	if bool(challenge_guard.call("consume_trigger")):
		_trigger_hidden_challenge()


func _trigger_hidden_challenge():
	score_timer.stop()
	player_node.end_game()
	canvas_node.hide_in_game_screen()
	challenge_dialog.open()

