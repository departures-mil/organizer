"""Masaüstü kabuğu (offscreen Qt): fccore üst çubuk sırası, tam ekran açılış, ayarlar sırası, klasik şema, dil değişimi."""
import json
import os
from hashlib import sha256
from io import BytesIO
from threading import Event

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="module")
def ctl(tmp_path_factory):
    d = tmp_path_factory.mktemp("veri")
    os.environ["ORGANIZER_DATA"] = str(d)
    os.makedirs(d / "fccore")
    (d / "fccore" / "fccore.json").write_text(json.dumps({"onboarding.done": True, "lang": "tr"}))
    from fccore import updater as U
    U.default_open = lambda url, timeout=30: (_ for _ in ()).throw(U.UpdateError("HTTP_404"))
    from fccore import announcements as AN
    AN.Announcements.refresh = lambda self: None
    import organizer.app as A
    box = {}
    orig = A.Controller.build_window

    def bw(self):
        orig(self)
        box["ctl"] = self
        QTimer.singleShot(300, QApplication.instance().quit)
    A.Controller.build_window = bw
    A.run()
    return box["ctl"]


def test_tam_ekran_ve_ust_cubuk(ctl):
    w = ctl.win
    assert w.isFullScreen()
    tb = w.tb
    order = [tb.sync_btn, tb.lan_btn, tb.upd_btn, tb.theme_btn]
    xs = [b.mapTo(tb, b.rect().topLeft()).x() for b in order]
    assert xs == sorted(xs), "Eşitle · Wi-Fi · Güncelle · Tema sırası"
    wc = [tb.b_min, tb.b_half, tb.b_full, tb.b_close]
    xw = [b.mapTo(tb, b.rect().topLeft()).x() for b in wc]
    assert xw == sorted(xw) and xw[0] > xs[-1], "Küçült · Orta · Tam ekran · Kapat en sağda"


def test_orta_ve_tam_ekran(ctl):
    w = ctl.win
    w.toggle_half()
    assert w.half and not w.isFullScreen()
    w.toggle_half()
    assert w.isFullScreen()


def test_ayarlar_iletisim_en_son(ctl):
    sp = ctl.win.settings_page
    items = sp.grid.items
    keys = [c.property("fcCard") for c in items]
    for k in ("look", "usage", "crash", "about"):
        assert k in keys, k
    assert items[-1] is sp.grid.contact, "Admin ile iletişim EN SONDA"


def test_klasik_sema(ctl):
    from fccore import style
    assert "klasik" in style.schemes()
    style.set_scheme("klasik")
    assert style.tok("accent") == "#2a9d8f" or style.tok("accent") == "#7fd1c5"
    style.set_scheme("falcon")


def test_dil_degisimi_arapca(ctl):
    from fccore import i18n as fci
    from organizer import i18n
    fci.set("ar")
    assert i18n.LANG == "ar" and QApplication.instance().layoutDirection().name == "RightToLeft"
    assert ctl.win.items_page is not None
    fci.set("tr")
    assert i18n.LANG == "tr"


def test_guncelle_dugmesi_ilk_tikta_indirir(ctl, monkeypatch, tmp_path):
    tb = ctl.win.tb
    updater = tb.ctl.u
    payload = b"Organizer update"
    asset = {"file": "Organizer.zip", "size": len(payload), "sha256": sha256(payload).hexdigest()}
    manifest = {"schema": 1, "app": "organizer", "version": "99.0.0", "assets": {"win-app": asset}}
    requests = []
    installed = Event()
    result = []

    def open_url(url):
        requests.append(url)
        return BytesIO(json.dumps(manifest).encode() if url.endswith("/latest.json") else payload)

    def install(plan, path, channel):
        with open(path, "rb") as package:
            result.append((plan["version"], channel, package.read(), updater._deferred))
        installed.set()

    monkeypatch.setattr(updater, "opener", open_url)
    monkeypatch.setattr(updater, "staging", str(tmp_path))
    monkeypatch.setattr(updater, "_can", True)
    monkeypatch.setattr(updater, "_install", install)

    tb.upd_btn.click()
    assert installed.wait(3)
    assert requests == [
        "https://github.com/departures-mil/organizer/releases/latest/download/latest.json",
        "https://github.com/departures-mil/organizer/releases/download/v99.0.0/Organizer.zip",
    ]
    assert result == [("99.0.0", "win-app", payload, False)]


def test_arama_ve_kutu_gorunumu(ctl):
    p = ctl.win.items_page
    root = p.db.add_node("locations", "Test Balkon")
    cabinet = p.db.add_node("locations", "Dolap", root)
    box = p.db.add_node("locations", "Mavi Kutu", cabinet)
    cat = p.db.add_node("categories", "Hırdavat Test")
    base = {"quantity": 1, "location_id": box, "currency": "TRY", "created_at": "2026-01-01 10:00:00", "notes": ""}
    drill = p.db.save_item({**base, "name": "Şarjlı matkap", "notes": "Yedek uç", "category_id": cat})
    other = p.db.save_item({**base, "name": "Tornavida"})
    p.loc_tree.reload()
    p.search.setText("s\u0327arjli, yedek hirdavat Dolap›Mavi")
    p.reload_items()
    assert [row["id"] for row in p.items] == [drill]
    assert p.table.item(0, 4).text() == "Test Balkon › Dolap › Mavi Kutu"
    p._open_cell(0, 4)
    assert p.loc_tree.selected_id() == box
    assert {row["id"] for row in p.items} == {drill, other}


def test_guncelleme_bildirimi_erteleme_ve_yeni_oturum(ctl, monkeypatch):
    tb = ctl.win.tb
    version = "98.0.0"
    monkeypatch.setattr(tb, "_prompted_versions", set())
    monkeypatch.setattr(tb, "isVisible", lambda: True)
    monkeypatch.setattr(tb.ctl, "state", {"status": "available", "plan": {"version": version}})
    applied = []
    monkeypatch.setattr(tb.ctl, "run", lambda: applied.append(version))
    tb._prompt_update()
    dialog = tb._update_prompt
    assert version in dialog.text()
    dialog.reject()
    tb._prompt_update()
    assert tb._update_prompt is None

    tb._prompted_versions.clear()  # yeniden açılışta yeni üst çubuk
    tb._prompt_update()
    dialog = tb._update_prompt
    accept = next(button for button in dialog.buttons() if dialog.buttonRole(button) == dialog.ButtonRole.AcceptRole)
    accept.click()
    assert applied == [version]
    assert tb._update_prompt is None


def test_dogrulanmis_yerel_guncelleme_tekrar_indirilmez(monkeypatch, tmp_path):
    from fccore import updater as U
    payload = b"Organizer offline package"
    filename = "Organizer.zip"
    asset = {"file": filename, "size": len(payload), "sha256": sha256(payload).hexdigest()}
    manifest = {"schema": 1, "app": "organizer", "version": "99.0.0", "assets": {"win-app": asset}}
    data = {}
    monkeypatch.setattr(U.storage, "get", data.get)
    monkeypatch.setattr(U.storage, "set", data.__setitem__)
    updater = U.Updater(repo="organizer", version="2.3.8", can_update=True, staging=str(tmp_path))
    updater.opener = lambda url: BytesIO(json.dumps(manifest).encode())
    assert updater.check()["version"] == "99.0.0"
    target = tmp_path / filename
    target.write_bytes(payload)

    def offline(url):
        raise U.UpdateError("OFFLINE")

    updater.opener = offline
    assert updater.check()["version"] == "99.0.0"
    assert updater.download(asset, str(target), "full") == str(target)
    target.write_bytes(b"x" * len(payload))
    assert updater.check() is None
