"""Exercise authenticated loopback with disposable stores, including restart delivery."""
import pytest

from organizer import lan
from organizer.db import Database


def test_paired_tls_delivery(tmp_path, monkeypatch):
    listener = Database(tmp_path / "listener")
    sender_dir = tmp_path / "sender"
    sender = Database(sender_dir)
    monkeypatch.setattr(lan, "HTTP_PORT", 0)
    monkeypatch.setattr(lan.LanServer, "_udp_loop", lambda self: None)
    original = lan.ThreadingHTTPServer
    monkeypatch.setattr(lan, "ThreadingHTTPServer",
                        lambda addr, handler: original(("127.0.0.1", 0), handler))
    server = lan.LanServer(listener)
    server.start()
    host = "127.0.0.1"
    port = server.httpd.server_port
    try:
        sender.add_node("locations", "QA1")
        sender.conn.close()
        sender = Database(sender_dir)
        assert any(row["name"] == "QA1" for row in sender.dirty_records()["locations"])
        with pytest.raises(lan.LanError):
            lan.sync_with(sender, host, port, server.code())
        setting = f"lan_cert_{host}:{port}"
        _, foreign = lan.server_identity(sender_dir)
        sender.set_setting(setting, foreign)
        with pytest.raises(lan.LanError):
            lan.sync_with(sender, host, port, server.code())
        assert all(row["name"] != "QA1" for row in listener.all_records()["locations"])
        sender.set_setting(setting, server.identity)
        def exchange():
            lan.sync_with(sender, host, port, server.code())
        exchange()
        row = listener.conn.execute("SELECT id FROM locations WHERE name=?", ("QA1",)).fetchone()
        listener.rename_node("locations", row[0], "QA2")
        exchange()
        assert any(row["name"] == "QA2" for row in sender.all_records()["locations"])
        assert lan.server_identity(listener.data_dir)[1] == server.identity
    finally:
        server.stop()
        listener.conn.close()
        sender.conn.close()
