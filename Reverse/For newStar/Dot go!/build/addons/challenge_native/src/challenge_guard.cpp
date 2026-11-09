#include "challenge_guard.h"

#include <cstddef>

#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/variant/packed_byte_array.hpp>
#include <godot_cpp/variant/string.hpp>
#include <godot_cpp/variant/string_name.hpp>

#include "obf_strings.h"
#include "payload_loader.h"

namespace godot {

namespace {
constexpr int TARGET_SCORE = 999999;
}

void ChallengeGuard::_bind_methods() {
	char *check_name = ctf_str(CTF_STR_CHECK_FLAG);
	char *check_arg = ctf_str(CTF_STR_INPUT);
	if (check_name != nullptr && check_arg != nullptr) {
		MethodDefinition method;
		method.name = StringName(check_name);
		method.args.push_back(StringName(check_arg));
		ClassDB::bind_method(method, &ChallengeGuard::check_flag);
	}
	ctf_str_free(check_name);
	ctf_str_free(check_arg);

	char *name = ctf_str(CTF_STR_RESET);
	if (name != nullptr) {
		ClassDB::bind_method(MethodDefinition(StringName(name)), &ChallengeGuard::reset);
	}
	ctf_str_free(name);

	name = ctf_str(CTF_STR_ADD_POINT);
	if (name != nullptr) {
		ClassDB::bind_method(MethodDefinition(StringName(name)), &ChallengeGuard::add_point);
	}
	ctf_str_free(name);

	name = ctf_str(CTF_STR_CONSUME_TRIGGER);
	if (name != nullptr) {
		ClassDB::bind_method(MethodDefinition(StringName(name)), &ChallengeGuard::consume_trigger);
	}
	ctf_str_free(name);

	name = ctf_str(CTF_STR_GET_SCORE);
	if (name != nullptr) {
		ClassDB::bind_method(MethodDefinition(StringName(name)), &ChallengeGuard::get_score);
	}
	ctf_str_free(name);
}

void ChallengeGuard::reset() {
	score = 0;
	trigger_pending = false;
	trigger_consumed = false;
}

int ChallengeGuard::add_point() {
	if (score < TARGET_SCORE) {
		++score;
	}
	if (score >= TARGET_SCORE && !trigger_consumed) {
		trigger_pending = true;
	}
	return score;
}

bool ChallengeGuard::consume_trigger() {
	if (!trigger_pending || trigger_consumed) {
		return false;
	}
	trigger_pending = false;
	trigger_consumed = true;
	return true;
}

int ChallengeGuard::get_score() const {
	return score;
}

bool ChallengeGuard::check_flag(const String &p_input) const {
	if (score < TARGET_SCORE) {
		return false;
	}
	const PackedByteArray input = p_input.to_utf8_buffer();
	return ctf_payload_check(input.ptr(), static_cast<size_t>(input.size())) != 0;
}

} // namespace godot
