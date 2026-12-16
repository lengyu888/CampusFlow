from __future__ import annotations

from campusflow_agent.campus_services import classroom_building_label, classroom_items


def _room(location_id: str, name: str, building: str) -> dict[str, object]:
    return {"locationID": location_id, "locationName": name, "buildingID": building, "capacity": 60}


def test_placeholder_locations_are_not_offered_as_free_classrooms() -> None:
    items = classroom_items(
        [
            _room("room-1", "第6教研楼北301", "6n"),
            _room("elective", "校际选修课见通知", "9999"),
            _room("odd-building", "临时教室", "99999"),
        ]
    )
    assert [item["location_id"] for item in items] == ["room-1"]


def test_matching_north_south_keeps_the_mapped_building_name() -> None:
    assert classroom_building_label("6n", "第6教研楼北301") == "6教北楼"
    assert classroom_building_label("6s", "南楼 402") == "6教南楼"
    assert classroom_building_label("6n", "北楼 602") == "6教北楼"


def test_conflicting_north_south_is_marked_for_review_without_guessing() -> None:
    label = classroom_building_label("6n", "第6教研楼南402-1")
    assert label == "6教（南北楼待核对）"
    assert classroom_items([_room("r", "第6教研楼南402-1", "6n")])[0]["building_name"] == label


def test_rooms_without_a_side_or_buildings_without_halves_are_unchanged() -> None:
    assert classroom_building_label("6n", "602") == "6教北楼"
    assert classroom_building_label("7", "第7教研楼南406") == "7教"
    assert classroom_building_label("", "南楼 101") == "教学楼 "
