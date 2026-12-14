"""A model's reach followed by placement must become an actual, validated pickup."""
import json
import pytest
from history_of_x.core import ROOT, PipelineError
from history_of_x.rig_repair import explicit_pickups
from history_of_x.rig_scene import Scene, compile_scene


def source():
    return json.loads((ROOT / "assets/style/rig-demo.json").read_text())


def test_missing_transfer_is_repaired_at_real_contact_without_changing_timing():
    spec = source()
    transfer = next(a for a in spec["actions"] if a["type"] == "take" and a["node"] == "taytu")
    transfer["type"] = "reach"
    with pytest.raises(PipelineError, match="actor='taytu'.*object='treaty'"):
        compile_scene(spec, 15)
    repaired, changes = explicit_pickups(spec)
    assert changes and changes[0]["actor"] == "taytu"
    assert transfer["type"] == "reach"
    assert [(a["time"], a["duration"]) for a in repaired["actions"]] == [
        (a["time"], a["duration"]) for a in spec["actions"]]
    scene = Scene(repaired, 15, []).execute()
    assert scene.prop_segment("treaty", 7)["parent"] == "taytu__forearm_front"
    compile_scene(repaired, 15)


def test_a_placement_without_a_prior_contact_cannot_create_a_pickup():
    spec = source()
    spec["actions"] = [a for a in spec["actions"] if not (a["type"] == "take" and a["node"] == "taytu")]
    repaired, changes = explicit_pickups(spec)
    assert not changes and repaired == spec
    with pytest.raises(PipelineError, match="must hold the object"):
        compile_scene(repaired, 15)


def test_a_competing_later_owner_is_not_overridden():
    spec = source()
    transfer = next(a for a in spec["actions"] if a["type"] == "take" and a["node"] == "taytu")
    transfer["type"] = "reach"
    spec["actions"].append({"type": "take", "time": 8., "duration": .5,
        "node": "envoy", "hand": "front", "target": "treaty",
        "description": "The envoy retrieves the document before its supposed placement."})
    repaired, changes = explicit_pickups(spec)
    assert not changes and repaired == spec


# Untouched props out of reach are moved locally instead of spending a model request.
import json as _json
import pytest as _pytest
from history_of_x.core import ROOT as _ROOT, PipelineError as _PipelineError
from history_of_x.rig_repair import reachable_props
from history_of_x.rig_scene import compile_scene, ReachError


def _demo():
    return _json.loads((_ROOT / "assets/style/rig-demo.json").read_text())


def _compile(plan):
    return compile_scene(plan, 15, scene_id="reach")


def test_untouched_floor_prop_is_moved_into_reach_and_recorded():
    plan = _demo()
    treaty = next(n for n in plan["nodes"] if n["id"] == "treaty")
    treaty["x"] = 1300  # left on the far side of the desk, beyond the envoy's arm
    with _pytest.raises(ReachError):
        _compile(plan)
    repaired, repairs, program = reachable_props(plan, _compile)
    assert program["scene_id"] == "reach"
    assert [r["repair"] for r in repairs] == ["untouched_prop_moved_into_reach"]
    assert repairs[0]["object"] == "treaty" and repairs[0]["actor"] == "envoy"
    assert repairs[0]["from"] == [1300, 740]
    moved = next(n for n in repaired["nodes"] if n["id"] == "treaty")
    assert [moved["x"], moved["y"]] == repairs[0]["to"] and moved["x"] < 1300
    # The input plan is not mutated.
    assert treaty["x"] == 1300


def test_a_move_that_breaks_a_later_handoff_still_fails_for_the_model_to_fix():
    plan = _demo()
    next(n for n in plan["nodes"] if n["id"] == "treaty")["y"] = 1040
    with _pytest.raises(ReachError, match="taytu"):
        reachable_props(plan, _compile)


def test_a_prop_already_moved_by_the_plan_is_not_teleported():
    plan = _demo()
    plan["actions"].insert(0, {"type": "move", "time": 0, "duration": .2, "node": "treaty",
                               "x": 1750, "y": 740, "description": "The treaty slides away."})
    with _pytest.raises(ReachError):
        reachable_props(plan, _compile)


def test_non_reach_errors_are_not_repaired():
    plan = _demo()
    plan["actions"][0]["type"] = "dance"
    with _pytest.raises(_PipelineError) as raised:
        reachable_props(plan, _compile)
    assert not isinstance(raised.value, ReachError)


def test_repair_attempts_are_bounded():
    plan = _demo()
    next(n for n in plan["nodes"] if n["id"] == "treaty")["x"] = 1300
    with _pytest.raises(ReachError):
        reachable_props(plan, _compile, attempts=0)
