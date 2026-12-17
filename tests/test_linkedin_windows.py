import sys
from types import SimpleNamespace

import pytest

from tests.test_app import schema, clean, client
from server import config, windows_keys


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI is Windows-only")
def test_locked_then_available(client, monkeypatch, tmp_path):
    encrypted = tmp_path / "test.dpapi"
    encrypted.write_bytes(b"synthetic fixture")
    monkeypatch.setattr(windows_keys, "path", lambda org=False: encrypted)
    monkeypatch.setenv("LINKEDIN_CLIENT_ID","")
    monkeypatch.setenv("LINKEDIN_CLIENT_SECRET","")
    class DecryptionError(Exception):
        pass
    def locked(*args):
        raise DecryptionError()
    crypt = SimpleNamespace(CryptUnprotectData=locked)
    monkeypatch.setitem(sys.modules, "win32crypt", crypt)
    monkeypatch.setitem(sys.modules, "pywintypes", SimpleNamespace(error=DecryptionError))
    assert client.get("/api/health").json()["linkedin_configured"] is False
    r = client.post("/api/auth/linkedin/start",json={})
    assert r.status_code==503 and "Porneste.cmd" in r.json()["detail"]
    assert client.get("/api/me").json()["linkedin_notice"]==r.json()["detail"]
    crypt.CryptUnprotectData=lambda *args: ("", b'["test-id","test-secret"]')
    assert client.get("/api/health").json()["linkedin_configured"] is True
    assert client.get("/api/me").json()["linkedin_notice"] is None
    r=client.post("/api/auth/linkedin/start",json={})
    assert r.status_code==200 and "client_id=test-id" in r.json()["url"]
    assert "test-secret" not in r.text


def test_partial_configuration_does_not_mix_pairs(monkeypatch):
    monkeypatch.setenv("LINKEDIN_CLIENT_ID","new-id")
    monkeypatch.setenv("LINKEDIN_CLIENT_SECRET","")
    monkeypatch.setattr(windows_keys, "read_configuration",lambda org=False: (("other-id","test-secret"),"ready"))
    assert config.linkedin_configuration()==((None,None),"incomplete")


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI is Windows-only")
def test_separate_windows_apps(client, monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    for prefix in ("LINKEDIN_", "LINKEDIN_ORG_"):
        monkeypatch.setenv(prefix+"CLIENT_ID", "")
        monkeypatch.setenv(prefix+"CLIENT_SECRET", "")
    crypt = SimpleNamespace(CryptUnprotectData=lambda data,*args: ("", data))
    monkeypatch.setitem(sys.modules, "win32crypt", crypt)
    monkeypatch.setitem(sys.modules, "pywintypes", SimpleNamespace(error=OSError))
    windows_keys.path().parent.mkdir(parents=True)
    windows_keys.path().write_bytes(b'["personal","test-secret"]')
    assert config.linkedin_configuration(True)[1] == "missing"
    windows_keys.path(True).write_bytes(b'["company","page-secret"]')
    assert config.linkedin_keys(True) == ("company","page-secret")
    assert config.linkedin_keys() == ("personal","test-secret")
    assert client.get("/api/health").json()["linkedin_pages_configured"]
