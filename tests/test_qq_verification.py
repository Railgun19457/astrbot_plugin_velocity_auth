import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from astrbot.api.star import ServiceUnavailableError
from astrbot_plugin_velocity_auth import main
from astrbot_plugin_velocity_auth.core.config import load_settings
from astrbot_plugin_velocity_auth.core.manager import ServerManager, ServerRuntime
from astrbot_plugin_velocity_auth.core.state import StateStore
from astrbot_plugin_velocity_auth.main import VelocityAuthPlugin

CODE = "MC-EXAMPLE"
OFFICIAL_GROUP_UMO = "official-group:GroupMessage:group-openid"
OFFICIAL_C2C_UMO = "official-private:FriendMessage:private-openid"
ONEBOT_UMO = "onebot:GroupMessage:123456"


@pytest.fixture
def verification(tmp_path, monkeypatch, request):
    monkeypatch.setattr(main, "QQ_MAPPING_WAIT_SECONDS", 0.2)
    monkeypatch.setattr(main, "QQ_MAPPING_RETRY_SECONDS", 0.01)
    settings = load_settings(
        {
            "servers": [
                {
                    "name": "Test",
                    "host": "localhost",
                    "verify_umos": [OFFICIAL_GROUP_UMO, OFFICIAL_C2C_UMO, ONEBOT_UMO],
                    "success_text": "成功 {subject}",
                    "failed_text": "失败",
                    "allow_auto_qq_mapping": getattr(request, "param", False),
                }
            ]
        }
    )
    template = settings.servers[0]
    plugin = object.__new__(VelocityAuthPlugin)
    plugin.manager = ServerManager(
        settings, StateStore(tmp_path / "servers.json"), plugin._on_matched_ack
    )
    client = SimpleNamespace(template=template, ready=True, report_matched=AsyncMock())
    plugin.manager._runtimes[template.key] = ServerRuntime(template, client)
    plugin.manager.register_code(template, CODE, 60)

    get_mapping = AsyncMock()
    plugin.context = SimpleNamespace(
        service=SimpleNamespace(
            require=AsyncMock(return_value=SimpleNamespace(get_mapping=get_mapping))
        ),
        send_message=AsyncMock(),
    )
    return plugin, client, get_mapping


def message(platform, umo, sender_id, *, group_id="", author=None):
    return SimpleNamespace(
        unified_msg_origin=umo,
        message_obj=SimpleNamespace(raw_message=SimpleNamespace(author=author)),
        get_message_str=lambda: CODE,
        get_sender_id=lambda: sender_id,
        get_sender_name=lambda: "Player",
        get_platform_name=lambda: platform,
        get_platform_id=lambda: umo.split(":", 1)[0],
        get_group_id=lambda: group_id,
        stop_event=Mock(),
        send=AsyncMock(),
    )


@pytest.mark.parametrize(
    ("platform", "umo", "group_id", "openid_field"),
    [
        ("qq_official", OFFICIAL_GROUP_UMO, "group-openid", "member_openid"),
        ("qq_official_webhook", OFFICIAL_C2C_UMO, "", "user_openid"),
    ],
)
def test_official_uses_verified_qq_and_replies_after_cancel(
    verification, platform, umo, group_id, openid_field
):
    plugin, client, get_mapping = verification
    openid = "member-openid" if group_id else "private-openid"
    event = message(
        platform,
        umo,
        openid,
        group_id=group_id,
        author=SimpleNamespace(**{openid_field: openid}),
    )

    async def run():
        get_mapping.return_value = {
            "qq": "10001",
            "status": "confirmed",
            "source": "manual",
        }
        await plugin.on_message(event)
        plugin.context.service.require.assert_awaited_once_with(
            "railgun19457/astrbot_plugin_qq_official_plus", "qq-official-api", timeout=0
        )
        get_mapping.assert_awaited_once_with(event.get_platform_id(), openid)
        client.report_matched.assert_awaited_once_with(
            CODE, subject="10001", scope=group_id, display_name="Player"
        )
        await plugin.manager.on_verify_cancel(client, CODE)
        await plugin.manager.on_matched_ack(client, CODE, consumed=True)
        assert plugin.manager.pending_count() == 0
        assert event.send.await_args.args[0].chain[0].text == "成功 10001"
        plugin.context.send_message.assert_not_awaited()

    asyncio.run(run())


@pytest.mark.parametrize(
    "mapping",
    [
        None,
        {"qq": "10001", "status": "candidate", "source": "manual"},
        {"qq": "10001", "status": "confirmed", "source": "avatar_match"},
    ],
)
def test_untrusted_mapping_keeps_code_available_to_onebot(verification, mapping):
    plugin, client, get_mapping = verification
    official = message(
        "qq_official",
        OFFICIAL_GROUP_UMO,
        "member-openid",
        group_id="group-openid",
        author=SimpleNamespace(member_openid="member-openid"),
    )
    onebot = message("aiocqhttp", ONEBOT_UMO, "10001", group_id="123456")

    async def run():
        get_mapping.return_value = mapping
        await plugin.on_message(official)
        client.report_matched.assert_not_awaited()
        official.send.assert_awaited_once()

        await plugin.on_message(onebot)
        await plugin.manager.on_matched_ack(client, CODE, consumed=False)
        assert plugin.manager.pending_count() == 1
        await plugin.on_message(onebot)
        assert client.report_matched.await_count == 2
        client.report_matched.assert_awaited_with(
            CODE, subject="10001", scope="123456", display_name="Player"
        )
        assert get_mapping.await_count >= 1

    asyncio.run(run())


def test_cancel_during_mapping_lookup_prevents_reporting(verification):
    plugin, client, get_mapping = verification
    event = message(
        "qq_official_webhook",
        OFFICIAL_C2C_UMO,
        "private-openid",
        author=SimpleNamespace(user_openid="private-openid"),
    )

    async def cancel_during_lookup(*_):
        await plugin.manager.on_verify_cancel(client, CODE)
        return {"qq": "10001", "status": "confirmed", "source": "manual"}

    get_mapping.side_effect = cancel_during_lookup
    asyncio.run(plugin.on_message(event))
    client.report_matched.assert_not_awaited()


@pytest.mark.parametrize("verification", [True], indirect=True)
def test_fresh_automatic_mapping_is_retried_without_a_second_message(verification):
    plugin, client, get_mapping = verification
    openid = "member-openid"
    event = message(
        "qq_official",
        OFFICIAL_GROUP_UMO,
        openid,
        group_id="group-openid",
        author=SimpleNamespace(member_openid=openid),
    )

    get_mapping.side_effect = [
        None,
        RuntimeError("temporary lookup failure"),
        {"qq": "10001", "status": "candidate", "source": "avatar_match"},
        {"qq": "10001", "status": "confirmed", "source": "avatar_match"},
    ]
    asyncio.run(plugin.on_message(event))

    assert get_mapping.await_count == 4
    assert plugin.context.service.require.await_count == 4
    client.report_matched.assert_awaited_once_with(
        CODE, subject="10001", scope="group-openid", display_name="Player"
    )
    event.send.assert_not_awaited()


@pytest.mark.parametrize("has_service_registry", [False, True])
def test_unavailable_mapping_service_keeps_onebot_verification_available(
    verification, has_service_registry
):
    plugin, client, get_mapping = verification
    if has_service_registry:
        plugin.context.service.require.side_effect = ServiceUnavailableError("missing")
    else:
        del plugin.context.service
    official = message(
        "qq_official_webhook",
        OFFICIAL_C2C_UMO,
        "private-openid",
        author=SimpleNamespace(user_openid="private-openid"),
    )
    onebot = message("aiocqhttp", ONEBOT_UMO, "10001", group_id="123456")

    async def run():
        await plugin.on_message(official)
        client.report_matched.assert_not_awaited()
        get_mapping.assert_not_awaited()
        assert "QQ 官机增强" in official.send.await_args.args[0].chain[0].text
        await plugin.on_message(onebot)
        client.report_matched.assert_awaited_once_with(
            CODE, subject="10001", scope="123456", display_name="Player"
        )

    asyncio.run(run())


def test_mapping_wait_stops_at_code_expiry(verification, monkeypatch):
    plugin, client, get_mapping = verification
    event = message(
        "qq_official_webhook",
        OFFICIAL_C2C_UMO,
        "private-openid",
        author=SimpleNamespace(user_openid="private-openid"),
    )
    monkeypatch.setattr(main, "QQ_MAPPING_RETRY_SECONDS", 2.0)
    plugin.manager.code_for(client.template, CODE).expires_at = time.time() + 0.04
    get_mapping.return_value = None

    asyncio.run(plugin.on_message(event))

    assert plugin.manager.pending_count() == 0
    client.report_matched.assert_not_awaited()
    event.send.assert_not_awaited()
