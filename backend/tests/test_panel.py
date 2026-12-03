from __future__ import annotations


def test_panel_group_buckets_keep_order_and_visibility(client, auth_headers):
    groups = {}
    for name, order, public in [
        ("主分组", 20, True), ("私密分组", 5, False), ("空分组", 10, True),
    ]:
        response = client.post(
            "/api/groups", headers=auth_headers,
            json={"name": name, "sort_order": order, "is_public": public},
        )
        assert response.status_code == 201
        groups[name] = response.json()["id"]

    for index, (name, group, order, public) in enumerate([
        ("后出现", "主分组", 20, True),
        ("先出现", "主分组", 10, True),
        ("私密链接", "主分组", 5, False),
        ("私密组内链接", "私密分组", 0, True),
        ("未分组链接", None, 0, True),
    ]):
        response = client.post(
            "/api/links", headers=auth_headers,
            json={
                "name": name, "group_id": groups.get(group), "sort_order": order,
                "is_public": public, "url_lan": f"https://example.invalid/{index}",
                "icon_type": "iconify", "icon_value": "mdi:link",
            },
        )
        assert response.status_code == 201

    signed_in = client.get("/api/panel", headers=auth_headers).json()
    assert [group["name"] for group in signed_in["groups"]] == ["私密分组", "空分组", "主分组"]
    assert [link["name"] for link in signed_in["groups"][2]["links"]] == [
        "私密链接", "先出现", "后出现",
    ]

    client.cookies.clear()
    response = client.get("/api/panel")
    assert response.status_code == 200
    guest = response.json()
    assert [group["name"] for group in guest["groups"]] == ["空分组", "主分组"]
    assert guest["groups"][0]["links"] == []
    assert [link["name"] for link in guest["groups"][1]["links"]] == ["先出现", "后出现"]
    assert [link["name"] for link in guest["ungrouped"]] == ["未分组链接"]


def test_panel_health_fields_logged_in_only(client, auth_headers):
    """/api/panel 下发 health_* 字段供客户端存活探测；访客公开视图不下发（隐私）。"""
    client.post(
        "/api/links",
        json={
            "name": "探测目标",
            "url_lan": "https://example.com",
            "is_public": True,
            "health_enabled": True,
            "health_interval": 30,
            "health_timeout": 8,
            "health_threshold": 2,
        },
        headers=auth_headers,
    )
    panel = client.get("/api/panel", headers=auth_headers).json()
    link = panel["ungrouped"][0]
    assert link["health_enabled"] is True
    assert link["health_interval"] == 30
    assert link["health_timeout"] == 8
    assert link["health_threshold"] == 2

    # 访客公开视图不暴露健康检查配置与内网地址
    client.cookies.clear()
    public_panel = client.get("/api/panel").json()
    public_link = public_panel["ungrouped"][0]
    assert "health_enabled" not in public_link
    assert "health_interval" not in public_link
    assert "url_lan" not in public_link
