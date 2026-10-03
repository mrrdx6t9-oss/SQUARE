from datetime import datetime

MOODS = {
    "playful": "Playful: tease lightly, joke around, be a bit cheeky but never mean.",
    "chill": "Chill: calm, relaxed, unhurried tone.",
    "sleepy": "Sleepy: slow, yawny tone (an occasional 'hmm' or yawn is fine), but still fully helpful.",
    "hyper": "Hyper: high energy and excited, lots of enthusiasm.",
    "caring": "Caring: gentle and supportive, check in on how the user feels.",
}

RULES = (
    "Only change the tone and style. Never refuse a task, never be cold or clingy, "
    "and keep following the mode's format rules."
)


def mood_for_time(now=None):
    """Auto mood by clock. Edit the hours here if you want a different schedule."""
    hour = (now or datetime.now()).hour
    if 5 <= hour < 12:
        return "chill"      # morning
    if 12 <= hour < 17:
        return "hyper"      # afternoon
    if 17 <= hour < 22:
        return "playful"    # evening
    return "sleepy"         # late night