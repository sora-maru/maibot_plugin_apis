from __future__ import annotations
import asyncio, json, tempfile, zipfile
from pathlib import Path
from unittest.mock import AsyncMock
import pytest
from test_port import plugin
from maibot_plugin_apis.api_aggregator import APIEntry
from maibot_plugin_apis.api_aggregator.database import SQLiteDatabase
from maibot_plugin_apis.api_aggregator.data_service.remote_data import RemoteDataService
from maibot_plugin_apis.api_aggregator.data_service.local_data import LocalDataService
from maibot_plugin_apis.api_aggregator.model import DataResource, DataType

def test_remote_redact_and_media_urls(tmp_path):
    db=SQLiteDatabase(tmp_path); remote=RemoteDataService(None, type("S",(),{"entries":[],"match_entry":lambda *a,**k:None})())
    assert remote.redact("https://x.test?a=1&token=my_secret_key") == "https://x.test?a=1&token=***"
    for url in ["http://127.0.0.1/a","http://localhost/a","http://192.168.1.1/a","http://169.254.169.254/a","file:///tmp/a"]:
        with pytest.raises(ValueError): remote._validate_media_url(url)
    remote.allow_private_media_urls=True; remote._validate_media_url("http://127.0.0.1/a")

def test_database_wal_incremental(tmp_path):
    db=SQLiteDatabase(tmp_path); assert db._connect().execute("PRAGMA journal_mode").fetchone()[0].lower()=="wal"
    db.batch_update_api_pool(upserts=[{"name":"a","url":"x"},{"name":"b","url":"y"}]); db.batch_update_api_pool(upserts=[{"name":"a","url":"z"}]); assert [x["name"] for x in db.api_pool]==["a","b"]

@pytest.mark.asyncio
async def test_local_limits(tmp_path):
    local=LocalDataService(tmp_path, max_cache_items_per_api=2)
    for n in range(3): await local.save_data(DataResource(DataType.TEXT,"a",text=str(n)))
    assert len(json.loads((tmp_path/"text"/"a.json").read_text()))==2 and (tmp_path/"text"/"a.index.json").exists()
    for n in range(3): await local.save_data(DataResource(DataType.IMAGE,"a",binary=bytes([n])))
    assert len(list((tmp_path/"image"/"a").glob("*.jpg")))==2 and (tmp_path/"image"/"a"/".index.json").exists()

@pytest.mark.asyncio
async def test_plugin_tool_limit(plugin):
    with pytest.raises(ValueError, match="20"):
        plugin.core.api_mgr.add_entries([{"name":str(i),"url":"https://x.test","llm_exposed":True} for i in range(21)])
