"""Integration at the real SDK RPC boundary; no live Host/account needed."""
import asyncio
import json
import re

import pytest
from maibot_sdk.context import PluginContext, PluginPaths
from maibot_sdk.config import generate_plugin_config_schema

from maibot_plugin_apis.plugin import create_plugin
from maibot_plugin_apis.config import ApisConfig
from maibot_plugin_apis.api_aggregator.model import DataResource, DataType


@pytest.mark.asyncio
async def test_real_sdk_lifecycle_and_account_route_with_host_envelope(tmp_path):
    calls = []
    async def rpc(method, plugin_id, payload, **kwargs):
        calls.append((method, plugin_id, payload))
        if payload['capability'] == 'chat.open_session':
            return {'success': True, 'stream_id': 'host-real-route', 'session_id': 'host-real-route'}
        return {'success': True, 'sent': True, 'message_id': 'receipt'}

    p = create_plugin()
    p.set_plugin_config({})
    p._ctx = PluginContext('github.sora-maru.apis', rpc_call=rpc,
        paths=PluginPaths(data_dir=tmp_path/'data', runtime_dir=tmp_path/'runtime'))
    await p.on_load()
    try:
        p.core.api_mgr.add_entries([{'name':'SDK测试','url':'https://example.com','keywords':['^上下文$']}])
        async def fetch(*args, **kwargs):
            return DataResource(DataType.TEXT, 'SDK测试', text='接口结果')
        p.core.data_service.fetch = fetch
        message = {'message_id':'ctx-1','platform':'qq','account_id':'bot-2','scope':'account-B',
            'raw_message':[{'type':'text','data':'/上下文'}],
            'message_info':{'user_info':{'user_id':'user-1','user_nickname':'用户'},'group_info':{'group_id':'group-1'}}}
        hook = next(component for component in p.get_components() if component['name']=='apis_trigger')
        result = await getattr(p, hook['metadata']['handler_name'])(message=message)
        assert result['action'] == 'abort' and result['custom_result']['reason']
        await asyncio.gather(*list(p.tasks))
        request = next(payload for _,_,payload in calls if payload['capability'] == 'chat.open_session')
        assert request['args']['account_id']=='bot-2' and request['args']['scope']=='account-B'
        assert any(payload['args'].get('stream_id')=='host-real-route' and payload['args'].get('text')=='接口结果'
                   for _,_,payload in calls)
        assert all(plugin_id=='github.sora-maru.apis' for _,plugin_id,_ in calls)
        await p.on_config_update('self', p.config.model_dump(), '1.0.0')
        assert p.ready
    finally:
        await p.on_unload()
    assert not p.ready and not p.tasks


@pytest.mark.asyncio
@pytest.mark.parametrize('kind', list(DataType))
async def test_real_sdk_send_result_and_single_media_payload(tmp_path, kind):
    recorded=[]
    async def rpc(method, plugin_id, payload, **kwargs):
        recorded.append(payload)
        # The Host reports success plus final platform ID; SDK unwraps details.
        return {'success': True, 'sent': True, 'message_id':'receipt'}
    p=create_plugin()
    p.set_plugin_config({})
    p._ctx=PluginContext('github.sora-maru.apis', rpc_call=rpc,
        paths=PluginPaths(data_dir=tmp_path/'data',runtime_dir=tmp_path/'runtime'))
    await p.on_load()
    try:
        await p.send_resource(DataResource(kind, 'sdk-media', text='正文' if kind==DataType.TEXT else None,
            binary=b'media' if kind!=DataType.TEXT else None),'stream')
        assert len(recorded)==1
        payload=recorded[0]
        assert payload['args']['return_details'] is True
        if kind in {DataType.AUDIO, DataType.VIDEO}:
            assert payload['capability']=='send.custom'
            assert payload['args']['message_type']==('voice' if kind==DataType.AUDIO else 'video')
            assert 'data' not in payload['args']
            assert json.dumps(payload).count('bWVkaWE=')==1
    finally:
        await p.on_unload()


def test_chinese_configuration_schema_and_existing_values():
    p=create_plugin()
    p.set_plugin_config({'plugin':{'config_version':'1.0.0'},'trigger':{'admin_users':['123456'],
        'need_prefix':False},'data':{'max_media_mb':5}})
    assert p.config.trigger.admin_users==['123456'] and not p.config.trigger.need_prefix
    assert p.config.data.max_media_mb==5
    schema=generate_plugin_config_schema(ApisConfig)
    assert len(schema['sections'])==3
    assert sum(len(section['fields']) for section in schema['sections'].values())==14
    for section in schema['sections'].values():
        assert re.search(r'[\u4e00-\u9fff]',section['title'])
        assert all(re.search(r'[\u4e00-\u9fff]',field['label']) for field in section['fields'].values())
        assert all(re.search(r'[\u4e00-\u9fff]',field['description']) for field in section['fields'].values())


@pytest.mark.asyncio
async def test_host_1_4_10_hook_payload_without_binary_and_unmodified_kwargs(tmp_path):
    """Host 1.4.10 omits binary_data_base64 on chat.receive.after_process and tracks modified kwargs."""
    calls = []

    async def rpc(method, plugin_id, payload, **kwargs):
        calls.append(payload)
        return {'success': True, 'sent': True, 'message_id': 'receipt-1410'}

    p = create_plugin()
    p.set_plugin_config({})
    p._ctx = PluginContext(
        'github.sora-maru.apis',
        rpc_call=rpc,
        paths=PluginPaths(data_dir=tmp_path / 'data', runtime_dir=tmp_path / 'runtime'),
    )
    await p.on_load()
    try:
        captured_params = {}
        p.core.api_mgr.add_entries([
            {
                'name': '图文引用测试',
                'url': 'https://example.com/1410',
                'params': {'q': ''},
                'keywords': ['^图文测试$'],
            }
        ])

        async def fetch(entry, **kwargs):
            captured_params.update(entry.updated_params or {})
            return DataResource(DataType.TEXT, '图文引用测试', text='1.4.10-ok')

        p.core.data_service.fetch = fetch
        # Matches PluginMessageUtils._session_message_to_dict(message, include_binary_data=False)
        message = {
            'message_id': 'ctx-1410',
            'timestamp': '1765330000.0',
            'platform': 'qq',
            'account_id': 'bot-1410',
            'scope': 'account-1410',
            'session_id': 'session-1410',
            'is_mentioned': True,
            'is_at': True,
            'is_emoji': False,
            'is_picture': True,
            'is_command': False,
            'is_notify': False,
            'processed_plain_text': '图文测试',
            'raw_message': [
                {'type': 'image', 'data': '图', 'hash': 'deadbeef'},
                {'type': 'reply', 'data': {'target_message_id': 'r1', 'target_message_content': '引用内容'}},
                {'type': 'at', 'data': {'target_user_id': 'bot-1410', 'target_user_nickname': '麦麦', 'target_user_cardname': ''}},
                {'type': 'text', 'data': ' 图文测试 '},
            ],
            'message_info': {
                'user_info': {'user_id': 'user-1410', 'user_nickname': '测试用户'},
                'group_info': {'group_id': 'group-1410'},
            },
        }
        result = await p.on_message(message=message)
        assert result == {'action': 'abort', 'custom_result': {'reason': '消息已由 API 聚合插件接管'}}
        assert 'modified_kwargs' not in result
        await asyncio.gather(*list(p.tasks))
        assert captured_params == {'q': '引用内容'}
        assert any(
            payload['capability'] == 'send.text'
            and payload['args'].get('stream_id') == 'session-1410'
            and payload['args'].get('text') == '1.4.10-ok'
            for payload in calls
        )
    finally:
        await p.on_unload()


@pytest.mark.asyncio
@pytest.mark.parametrize('kind', list(DataType))
async def test_host_1_5_0_send_receipt_with_post_delivery_errors_does_not_fail(tmp_path, kind):
    """Host 1.5.0 keeps sent=True alongside post_delivery_errors when delivery succeeded."""
    recorded = []

    async def rpc(method, plugin_id, payload, **kwargs):
        recorded.append(payload)
        return {
            'success': True,
            'sent': True,
            'message_id': 'receipt-1500',
            'post_delivery_errors': ['storage_write_failed'],
        }

    p = create_plugin()
    p.set_plugin_config({})
    p._ctx = PluginContext(
        'github.sora-maru.apis',
        rpc_call=rpc,
        paths=PluginPaths(data_dir=tmp_path / 'data', runtime_dir=tmp_path / 'runtime'),
    )
    await p.on_load()
    try:
        await p.send_resource(
            DataResource(
                kind,
                'sdk-1500',
                text='1.5.0 正文' if kind == DataType.TEXT else None,
                binary=b'media-1500' if kind != DataType.TEXT else None,
            ),
            'stream-1500',
        )
        assert len(recorded) == 1
        assert recorded[0]['args']['return_details'] is True
    finally:
        await p.on_unload()
