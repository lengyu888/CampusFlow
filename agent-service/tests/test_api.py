import re

from httpx import AsyncClient

REGISTER_PAYLOAD = {
    "email": "student@example.com",
    "password": "correct-horse-42",
    "display_name": "小航",
    "api_key": "sk-test-secret-value",
}

ONBOARDING_PAYLOAD = {
    "school": "杭州电子科技大学",
    "campus": "下沙校区",
    "semester": "2026-2027 第一学期",
    "timetable": [
        {
            "date": "2026-10-01",
            "title": "操作系统",
            "start_time": "08:05",
            "end_time": "09:40",
            "location": "第7教研楼北406",
            "teacher": "叶可齐",
        }
    ],
    "campus_map": {
        "campus_name": "杭州电子科技大学下沙校区",
        "places": [
            {
                "name": "图书馆",
                "category": "公共空间",
                "zone": "教学区",
                "aliases": [],
            }
        ],
        "warnings": [],
    },
}


async def register(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/register", json=REGISTER_PAYLOAD)
    assert response.status_code == 201


async def complete_onboarding(client: AsyncClient) -> None:
    response = await client.put("/api/v1/onboarding", json=ONBOARDING_PAYLOAD)
    assert response.status_code == 200


async def test_frontend_is_served(client: AsyncClient) -> None:
    page = await client.get("/")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")

    # Check the hooks used by the frontend rather than the labels shown to users.
    for control_id in (
        "registerForm",
        "timetableFile",
        "parseTimetableButton",
        "adminTabButton",
        "historyDrawer",
        "skillGrid",
        "skillDrawerPermissions",
        "setupSubscriptionForm",
        "hduHelpPatForm",
        "scheduleSubscriptionForm",
        "campusPackageName",
        "campusCorrectionForm",
    ):
        assert f'id="{control_id}"' in page.text
    assert 'value="deepseek-v4-pro"' in page.text
    assert 'value="deepseek-flash"' in page.text
    assert 'name="api_key"' in page.text
    assert 'data-route-origin="六教"' in page.text
    assert 'data-route-destination="菜鸟驿站"' in page.text

    bundle = re.search(r'<script\b[^>]*\bsrc="(/static/app\.js(?:\?[^"]*)?)"', page.text)
    assert bundle is not None
    script = await client.get(bundle[1])
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert script.content.strip()


async def test_health(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "api_key_mode": "encrypted_account",
        "supported_models": ["deepseek-v4-pro", "deepseek-flash"],
    }


async def test_campus_data_package_places_notices_and_corrections(
    client: AsyncClient,
) -> None:
    await register(client)
    onboarded = await client.put("/api/v1/onboarding", json=ONBOARDING_PAYLOAD)
    assert onboarded.status_code == 200

    snapshot = await client.get("/api/v1/campus-data")
    assert snapshot.status_code == 200
    assert snapshot.json()["package"]["version"] == "2026.11.8"
    assert snapshot.json()["package"]["place_count"] >= 17

    places = await client.get(
        "/api/v1/campus-data/places",
        params={"query": "图书馆", "origin": "3教"},
    )
    assert places.status_code == 200
    assert places.json()[0]["walk_minutes"] is None

    notices = await client.get(
        "/api/v1/campus-data/notices",
        params={"keyword": "教学"},
    )
    assert notices.status_code == 200
    assert notices.json() == []
    assert snapshot.json()["package"]["notice_count"] == 0
    assert places.json()[0]["open_now"] is None

    route = await client.get(
        "/api/v1/campus-data/route",
        params={"origin": "六教", "destination": "菜鸟驿站"},
    )
    assert route.status_code == 503
    assert route.json()["code"] == "MAP_NOT_CONFIGURED"

    missing_route = await client.get(
        "/api/v1/campus-data/route",
        params={"origin": "六教", "destination": "不存在的地点"},
    )
    assert missing_route.status_code == 404

    submitted = await client.post(
        "/api/v1/campus-data/corrections",
        json={
            "target_type": "place",
            "target_id": "library",
            "field": "open_hours",
            "suggested_value": "07:30–22:30",
            "reason": "现场公告已更新",
        },
    )
    assert submitted.status_code == 201
    assert submitted.json()["status"] == "pending"

    corrections = await client.get("/api/v1/campus-data/corrections")
    assert corrections.status_code == 200
    assert [item["correction_id"] for item in corrections.json()] == [
        submitted.json()["correction_id"]
    ]


async def test_register_me_logout_and_login(client: AsyncClient) -> None:
    await register(client)

    me = await client.get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["display_name"] == "小航"
    assert me.json()["onboarding_complete"] is False
    assert me.json()["role"] == "admin"
    assert me.json()["api_key_configured"] is True
    assert me.json()["api_key_hint"] == "•••• alue"

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 204
    assert (await client.get("/api/v1/me")).status_code == 401

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": REGISTER_PAYLOAD["password"]},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


async def test_duplicate_registration_is_rejected(client: AsyncClient) -> None:
    await register(client)
    duplicate = await client.post("/api/v1/auth/register", json=REGISTER_PAYLOAD)
    assert duplicate.status_code == 409


async def test_visual_import_onboarding_chat_and_history(client: AsyncClient) -> None:
    await register(client)
    image_payload = {"image_data": "data:image/png;base64,aGVsbG8td29ybGQtaW1hZ2U="}

    timetable = await client.post("/api/v1/onboarding/parse-timetable", json=image_payload)
    campus_map = await client.post("/api/v1/onboarding/parse-map", json=image_payload)
    assert timetable.status_code == 200
    assert timetable.json()["entries"][0]["title"] == "操作系统"
    assert campus_map.status_code == 200
    assert campus_map.json()["places"][0]["name"] == "图书馆"

    onboarding = await client.put("/api/v1/onboarding", json=ONBOARDING_PAYLOAD)
    assert onboarding.status_code == 200
    assert onboarding.json()["user"]["onboarding_complete"] is True
    assert onboarding.json()["timetable_count"] == 1

    chat = await client.post(
        "/api/v1/chat",
        json={
            "session_id": "session-001",
            "model": "deepseek-v4-pro",
            "message": "查询我的课表",
        },
    )
    assert chat.status_code == 200
    assert chat.json()["message"].startswith("测试回复：")

    history = await client.get("/api/v1/sessions/session-001/history")
    assert history.status_code == 200
    assert [item["role"] for item in history.json()] == ["user", "assistant"]

    sessions = await client.get("/api/v1/sessions")
    assert sessions.status_code == 200
    assert sessions.json()[0]["session_id"] == "session-001"
    assert sessions.json()[0]["message_count"] == 2

    renamed = await client.put(
        "/api/v1/sessions/session-001",
        json={"title": "周四复习规划"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "周四复习规划"

    search = await client.get("/api/v1/sessions", params={"query": "周四"})
    assert [item["session_id"] for item in search.json()] == ["session-001"]

    deleted = await client.delete("/api/v1/sessions/session-001")
    assert deleted.status_code == 204
    assert (await client.get("/api/v1/sessions/session-001/history")).json() == []
    assert (await client.get("/api/v1/sessions")).json() == []


async def test_chat_requires_login_and_onboarding(client: AsyncClient) -> None:
    payload = {
        "session_id": "session-001",
        "model": "deepseek-v4-pro",
        "message": "你好",
    }
    assert (await client.post("/api/v1/chat", json=payload)).status_code == 401
    await register(client)
    response = await client.post("/api/v1/chat", json=payload)
    assert response.status_code == 403


async def test_unknown_proposal_returns_404(client: AsyncClient) -> None:
    await register(client)
    await complete_onboarding(client)
    response = await client.post("/api/v1/actions/not-found/confirm")
    assert response.status_code == 404


async def test_unknown_proposal_cancel_returns_404(client: AsyncClient) -> None:
    await register(client)
    await complete_onboarding(client)
    response = await client.post("/api/v1/actions/not-found/cancel")
    assert response.status_code == 404


async def test_planning_task_lifecycle_and_course_conflict(client: AsyncClient) -> None:
    await register(client)
    await complete_onboarding(client)

    conflict = await client.post(
        "/api/v1/tasks",
        json={
            "title": "冲突的操作系统复习",
            "start_at": "2026-10-01T08:30:00+08:00",
            "end_at": "2026-10-01T09:00:00+08:00",
            "reminder_minutes": 10,
        },
    )
    assert conflict.status_code == 409
    assert "操作系统" in conflict.json()["detail"]["conflicts"][0]

    created = await client.post(
        "/api/v1/tasks",
        json={
            "title": "晚间复习",
            "start_at": "2026-10-01T19:00:00+08:00",
            "end_at": "2026-10-01T20:30:00+08:00",
            "reminder_minutes": 30,
        },
    )
    assert created.status_code == 201
    task_id = created.json()["task_id"]

    overview = await client.get("/api/v1/planning")
    assert overview.status_code == 200
    assert overview.json()["total_tasks"] == 1
    assert overview.json()["progress"] == 0

    completed = await client.patch(
        f"/api/v1/tasks/{task_id}",
        json={"completed": True},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert (await client.get("/api/v1/planning")).json()["progress"] == 100

    deleted = await client.delete(f"/api/v1/tasks/{task_id}")
    assert deleted.status_code == 204
    assert (await client.get("/api/v1/planning")).json()["total_tasks"] == 0


async def test_unsupported_model_is_rejected(client: AsyncClient) -> None:
    await register(client)
    await complete_onboarding(client)
    response = await client.post(
        "/api/v1/chat",
        json={
            "session_id": "session-001",
            "model": "unsupported-model",
            "message": "你好",
        },
    )
    assert response.status_code == 400
    assert response.json()["code"] == "MODEL_NOT_FOUND"


async def test_settings_context_and_admin_user_console(client: AsyncClient) -> None:
    await register(client)
    await complete_onboarding(client)

    settings = await client.put(
        "/api/v1/me/settings",
        json={
            "display_name": "小航同学",
            "school": "杭州电子科技大学",
            "campus": "文一校区",
            "semester": "2026-2027 第一学期",
            "api_key": "sk-updated-secret",
        },
    )
    assert settings.status_code == 200
    assert settings.json()["display_name"] == "小航同学"
    assert settings.json()["api_key_hint"] == "•••• cret"

    context = await client.get("/api/v1/me/context")
    assert context.status_code == 200
    assert context.json()["timetable"][0]["title"] == "操作系统"
    assert context.json()["campus_map"]["places"][0]["name"] == "图书馆"

    admin_users = await client.get("/api/v1/admin/users")
    assert admin_users.status_code == 200
    assert admin_users.json()[0]["api_key_configured"] is True
    assert "api_key" not in admin_users.json()[0]
    assert admin_users.json()[0]["timetable_count"] == 1


async def test_official_skill_install_control_and_audit(client: AsyncClient) -> None:
    await register(client)

    library = await client.get("/api/v1/skills")
    assert library.status_code == 200
    assert len(library.json()) == 5
    navigator = next(
        skill for skill in library.json() if skill["skill_id"] == "campus-navigator"
    )
    assert navigator["official"] is True
    assert navigator["installed"] is False
    assert navigator["permissions"][0]["code"] == "places.read"

    rejected = await client.post(
        "/api/v1/skills/campus-navigator/install",
        json={"accepted_permissions": []},
    )
    assert rejected.status_code == 403

    installed = await client.post(
        "/api/v1/skills/campus-navigator/install",
        json={"accepted_permissions": ["places.read"]},
    )
    assert installed.status_code == 200
    assert installed.json()["enabled"] is True
    assert installed.json()["installed_version"] == navigator["version"]

    disabled = await client.patch(
        "/api/v1/skills/campus-navigator",
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False

    detail = await client.get("/api/v1/skills/campus-navigator")
    assert detail.json()["installed"] is True
    audit = await client.get("/api/v1/skills/audit")
    assert [item["action"] for item in audit.json()[:2]] == ["disable", "install"]

    removed = await client.delete("/api/v1/skills/campus-navigator")
    assert removed.status_code == 204
    assert (await client.get("/api/v1/skills/campus-navigator")).json()["installed"] is False


async def test_schedule_subscription_preview_save_sync_and_disconnect(
    client: AsyncClient,
) -> None:
    await register(client)
    subscription = {
        "url": "https://neo.hduhelp.com/hduhelp-neo/feed/schedule?token=test-token-123456"
    }

    initial = await client.get("/api/v1/schedule-subscriptions")
    assert initial.json() == {
        "configured": False,
        "provider": None,
        "source_host": None,
        "event_count": 0,
        "last_synced_at": None,
    }

    preview = await client.post(
        "/api/v1/schedule-subscriptions/preview",
        json=subscription,
    )
    assert preview.status_code == 200
    assert preview.json()["event_count"] == 2
    assert preview.json()["entries"][0]["title"] == "订阅课程 A"

    saved = await client.put("/api/v1/schedule-subscriptions", json=subscription)
    assert saved.status_code == 200
    assert saved.json()["status"]["configured"] is True
    assert saved.json()["status"]["source_host"] == "neo.hduhelp.com"
    assert "url" not in saved.json()["status"]

    context = await client.get("/api/v1/me/context")
    assert [item["title"] for item in context.json()["timetable"]] == [
        "订阅课程 A",
        "订阅课程 B",
    ]
    synced = await client.post("/api/v1/schedule-subscriptions/sync")
    assert synced.status_code == 200
    assert synced.json()["imported_count"] == 2

    disconnected = await client.delete("/api/v1/schedule-subscriptions")
    assert disconnected.status_code == 204
    assert (await client.get("/api/v1/schedule-subscriptions")).json()["configured"] is False
    assert len((await client.get("/api/v1/me/context")).json()["timetable"]) == 2


async def test_non_admin_cannot_list_users(client: AsyncClient) -> None:
    await register(client)
    await client.post("/api/v1/auth/logout")
    second = dict(REGISTER_PAYLOAD)
    second.update(email="second@example.com", display_name="普通用户")
    response = await client.post("/api/v1/auth/register", json=second)
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "user"
    assert (await client.get("/api/v1/admin/users")).status_code == 403


async def test_hduhelp_oauth_sync_data_and_disconnect(client: AsyncClient) -> None:
    await register(client)

    initial = await client.get("/api/v1/hduhelp/status")
    assert initial.status_code == 200
    assert initial.json()["configured"] is False

    connect = await client.post("/api/v1/hduhelp/connect")
    assert connect.status_code == 200
    assert "state=test-oauth-state" in connect.json()["authorize_url"]
    assert "academic:grade:read" in connect.json()["scopes"]

    callback = await client.get(
        "/api/v1/hduhelp/callback",
        params={"code": "approved-code", "state": "test-oauth-state"},
        follow_redirects=False,
    )
    assert callback.status_code == 303
    assert callback.headers["location"] == "/?hduhelp=connected"

    status = await client.get("/api/v1/hduhelp/status")
    assert status.json()["configured"] is True
    assert status.json()["external_name"] == "小航"
    assert status.json()["resources"] == []

    synced = await client.post("/api/v1/hduhelp/sync")
    assert synced.status_code == 200
    assert synced.json()["synced_resources"] == [
        "card_balance",
        "exams",
        "grades",
        "identity",
        "library_attendance",
        "library_bookings",
        "library_reading",
        "person",
        "sunrun_overview",
    ]
    assert synced.json()["status"]["last_synced_at"] is not None

    data = await client.get("/api/v1/hduhelp/data")
    assert data.status_code == 200
    resources = {item["resource"]: item["data"] for item in data.json()["resources"]}
    assert resources["grades"]["gpa"] == 3.72
    assert resources["card_balance"]["balance"] == 86.5
    assert resources["library_attendance"]["visits"] == 12
    assert resources["sunrun_overview"]["validCount"] == 8
    sections = {item["resource"]: item for item in data.json()["sections"]}
    assert sections["person"]["summary"] == "计算机学院 · 软件工程"
    assert sections["grades"]["summary"] == "GPA 3.72 · 已同步 1 门课程"
    assert sections["card_balance"]["items"][0] == {
        "label": "可用余额",
        "value": "¥86.50",
        "emphasis": True,
    }
    prompt_ids = {item["prompt_id"] for item in data.json()["suggested_prompts"]}
    assert prompt_ids == {
        "weekly-brief",
        "grade-plan",
        "exam-countdown",
        "campus-budget",
        "library-focus",
        "sunrun-plan",
    }
    assert data.json()["sync_errors"] == {
        "subscriptions": "HDUHelp API 返回 HTTP 403。"
    }
    assert "access_token" not in data.text
    assert "refresh_token" not in data.text

    disconnected = await client.delete("/api/v1/hduhelp/connection")
    assert disconnected.status_code == 204
    assert (await client.get("/api/v1/hduhelp/status")).json()["configured"] is False
    assert (await client.get("/api/v1/hduhelp/data")).json()["resources"] == []


async def test_hduhelp_pat_connect_sync_and_mask(client: AsyncClient) -> None:
    await register(client)
    fake_pat = "hduhelp_pat_test_only_1234567890"

    connected = await client.put("/api/v1/hduhelp/pat", json={"pat": fake_pat})

    assert connected.status_code == 200
    payload = connected.json()
    assert payload["status"]["configured"] is True
    assert payload["status"]["auth_mode"] == "pat"
    assert payload["status"]["token_hint"] == "•••• 7890"
    assert payload["status"]["expires_at"] is None
    assert payload["synced_resources"] == [
        "card_balance",
        "exams",
        "grades",
        "identity",
        "library_attendance",
        "library_bookings",
        "library_reading",
        "person",
        "sunrun_overview",
    ]
    assert fake_pat not in connected.text

    status_response = await client.get("/api/v1/hduhelp/status")
    assert fake_pat not in status_response.text
    data_response = await client.get("/api/v1/hduhelp/data")
    assert data_response.status_code == 200
    assert fake_pat not in data_response.text

    disconnected = await client.delete("/api/v1/hduhelp/connection")
    assert disconnected.status_code == 204
    assert (await client.get("/api/v1/hduhelp/data")).json()["resources"] == []


async def test_hduhelp_pat_prefix_is_validated(client: AsyncClient) -> None:
    await register(client)
    response = await client.put(
        "/api/v1/hduhelp/pat",
        json={"pat": "not-a-valid-hduhelp-token"},
    )
    assert response.status_code == 422
    assert "hduhelp_pat_" in response.json()["detail"]


async def test_live_classroom_and_electricity_services(client: AsyncClient) -> None:
    await register(client)
    await client.put(
        "/api/v1/hduhelp/pat",
        json={"pat": "hduhelp_pat_test_only_1234567890"},
    )

    classrooms = await client.get(
        "/api/v1/campus-services/classrooms",
        params=[("building_id", "6n"), ("section", "6"), ("section", "7")],
    )
    assert classrooms.status_code == 200
    classroom_payload = classrooms.json()
    assert classroom_payload["query_label"] == "6教北楼 · 第 6–7 节"
    assert classroom_payload["total"] == 1
    assert classroom_payload["items"][0] == {
        "building_id": "6n",
        "building_name": "6教北楼",
        "location_id": "room-602",
        "location_name": "北楼 602",
        "capacity": 80,
        "self_study": True,
        "available": True,
        "school_year": "2026-2027",
        "semester": "1",
    }

    usage = await client.get(
        "/api/v1/campus-services/classrooms/room-602/usage"
    )
    assert usage.status_code == 200
    assert usage.json()["items"][0]["course_name"] == "软件工程"
    assert usage.json()["items"][0]["section"] == 6

    electricity = await client.get("/api/v1/campus-services/electricity")
    assert electricity.status_code == 200
    electricity_payload = electricity.json()
    assert electricity_payload["bound"] is True
    assert electricity_payload["room_name"] == "27号楼 602室"
    assert electricity_payload["balance"] == 36.8
    assert electricity_payload["daily_average"] == "1.25"
    assert electricity_payload["meter_hint"] == "•••• 3456"
    assert "meter-123456" not in electricity.text


async def test_hduhelp_callback_state_is_one_time(client: AsyncClient) -> None:
    await register(client)
    await client.post("/api/v1/hduhelp/connect")
    params = {"code": "approved-code", "state": "test-oauth-state"}
    assert (await client.get("/api/v1/hduhelp/callback", params=params)).status_code == 303
    repeated = await client.get(
        "/api/v1/hduhelp/callback",
        params=params,
        follow_redirects=False,
    )
    assert repeated.status_code == 303
    assert repeated.headers["location"] == "/?hduhelp=error"


async def test_school_classroom_codes_and_raw_pagination(client: AsyncClient, monkeypatch):
    await register(client)
    codes = []

    async def page(*args, params):
        codes.append(params["buildingID"])
        assert params["section"] == [1, 2]
        return {"pagination": {"total": 10, "hasMore": True}, "data": [
            {"buildingID": "03", "locationID": str(i), "locationName": name, "selfStudy": True}
            for i, name in enumerate(("待定E", "网络教学教室03", "课外实践不在教室",
                                      "上课场地由老师通知", "第3教研楼110", "第4教研楼120"))
        ]}

    monkeypatch.setattr(client._transport.app.state.hduhelp_access, "get_envelope", page)
    for code in "1 2 3 4 5n 5s 6n 6s 06 7 8 9 10 11 12 03".split():
        response = await client.get(
            f"/api/v1/campus-services/classrooms?building_id={code}&section=1&section=2"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["raw_count"] == 6 and data["has_more"] and data["total"] == 10
        assert [r["building_name"] for r in data["items"]] == ["3教", "楼栋信息待核验"]
        assert not data["items"][1]["available"]
    assert codes == "01 02 03 04 5n 5s 6n 6s 06 07 08 09 10 11 12 03".split()


async def test_classroom_placeholders_and_wings(client: AsyncClient, monkeypatch) -> None:
    await register(client)

    async def page(*args, **kwargs):
        return {
            "pagination": {"total": 12, "hasMore": True},
            "data": [
                {"buildingID": "9999", "locationID": "notice", "locationName": "校际选修课见通知"},
                {"buildingID": "6n", "locationID": "a", "locationName": "第6教研楼南402-1"},
                {"buildingID": "6s", "locationID": "b", "locationName": "北楼 602"},
                {"buildingID": "6", "locationID": "c", "locationName": "第6教研楼南401"},
                {"buildingID": "9999", "locationID": "d", "locationName": "实验室 202"},
            ],
        }

    monkeypatch.setattr(client._transport.app.state.hduhelp_access, "get_envelope", page)
    response = await client.get("/api/v1/campus-services/classrooms")
    data = response.json()
    assert data["total"] == 12 and data["has_more"]
    assert [row["location_id"] for row in data["items"]] == ["a", "b", "c", "d"]
    assert data["raw_count"] == 5
    assert [row["building_name"] for row in data["items"]] == [
        "楼栋信息待核验", "楼栋信息待核验", "6教", "教学楼 9999"
    ]
    assert data["items"][-1]["capacity"] == 0


async def test_classroom_building_conflicts_preserve_school_fields(
    client: AsyncClient, monkeypatch
):
    await register(client)

    async def page(*args, **kwargs):
        return {
            "data": [
                {
                    "buildingID": "6n",
                    "locationID": "a",
                    "locationName": "第5教研楼北402",
                    "selfStudy": True,
                },
                {
                    "buildingID": "6n",
                    "locationID": "b",
                    "locationName": "第6教研楼南403",
                    "selfStudy": True,
                },
                {
                    "buildingID": "6n",
                    "locationID": "c",
                    "locationName": "第6教研楼北404",
                    "selfStudy": True,
                },
                {
                    "buildingID": "6n",
                    "locationID": "d",
                    "locationName": "北楼405",
                    "selfStudy": True,
                },
            ]
        }

    monkeypatch.setattr(client._transport.app.state.hduhelp_access, "get_envelope", page)
    response = await client.get("/api/v1/campus-services/classrooms")
    assert response.status_code == 200
    rooms = response.json()["items"]
    assert [r["location_name"] for r in rooms] == [
        "第5教研楼北402",
        "第6教研楼南403",
        "第6教研楼北404",
        "北楼405",
    ]
    assert all(r["building_id"] == "6n" for r in rooms)
    assert [r["building_name"] for r in rooms] == [
        "楼栋信息待核验",
        "楼栋信息待核验",
        "6教北楼",
        "6教北楼",
    ]
    for field in ("self_study", "available"):
        assert [r[field] for r in rooms] == [False, False, True, True]
