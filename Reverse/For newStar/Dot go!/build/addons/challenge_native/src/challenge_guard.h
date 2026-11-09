#pragma once

#include <godot_cpp/classes/ref_counted.hpp>

namespace godot {

class ChallengeGuard : public RefCounted {
	GDCLASS(ChallengeGuard, RefCounted)

	int score = 0;
	bool trigger_pending = false;
	bool trigger_consumed = false;

protected:
	static void _bind_methods();

public:
	void reset();
	int add_point();
	bool consume_trigger();
	int get_score() const;
	bool check_flag(const String &p_input) const;
};

} // namespace godot
