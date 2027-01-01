"""Windows model selection and current-user protected provider credentials."""
from contextvars import ContextVar
import ctypes
import hashlib
import json
import os
from pathlib import Path
import tempfile
import urllib.request
from ctypes import wintypes
from fccore import storage

APP = "organizer"
MODELS = ("DeepSeek-V4.1-Flash-1214-UNCENSORED", "Qwen-4-35B-A3B-Abliterated", "Qwen-3.6-35B-A3B-Abliterated")
LOCAL = "http://127.0.0.1:18234/v1"
ONLINE = "https://api.blackrock.build/v1"


translation_progress = ContextVar("translation_progress", default=None)


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def protect(data, encrypt):
    buf = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buf, ctypes.c_void_p))
    output = Blob()
    api = ctypes.windll.crypt32
    fn = api.CryptProtectData if encrypt else api.CryptUnprotectData
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise OSError("Windows credential protection unavailable")
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(output.data))


def credential(provider, account, value=""):
    identity = hashlib.sha256(json.dumps([provider, account]).encode()).hexdigest()
    file = Path(os.environ["LOCALAPPDATA"]) / APP / "model-credentials" / identity
    if value.strip():
        encrypted = protect(value.strip().encode(), True)
        file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as out:
            out.write(encrypted)
        os.replace(out.name, file)
    return protect(file.read_bytes(), False).decode() if file.exists() else ""


def config(feature="model"):
    model = storage.get("vscode." + feature, storage.get("vscode.model", "auto"))
    if storage.get("vscode." + feature) is None and storage.get("vscode.model") is None and (storage.get("ai") or {}).get("provider"):
        return None
    if model == "auto":
        model = MODELS[1] if feature == "photo" else MODELS[0]
    if feature == "photo" and model in MODELS and not model.startswith("Qwen"):
        model = MODELS[1]
    if model not in (*MODELS, "vscode-local"):
        return None
    return {"provider":"vscode", "model":model}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def complete(messages, visual=False, feature="model", allow_online=True, required_local=None):
    model = required_local or config(feature)["model"]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    def post(base, name, key=""):
        notify = translation_progress.get() if feature == "translation" else None
        if notify:
            notify("VS Code · " + name + (" · online" if base == ONLINE else " · offline"))
        headers = {"Content-Type":"application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        body = {"model": name, "messages": messages, "max_tokens": 900}
        if base == LOCAL and name == "qwen3.5-9b":
            body["chat_template_kwargs"] = {"enable_thinking": False}
        req = urllib.request.Request(base + "/chat/completions", json.dumps(body).encode(), headers)
        with opener.open(req, timeout=35) as response:
            data = json.load(response)
            if required_local and data.get("model", name) != required_local:
                raise ValueError("Unexpected local model")
            choice = data["choices"][0]
            if feature == "translation" and choice.get("finish_reason") == "length":
                raise ValueError("Incomplete translation")
            answer = choice["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Empty model response")
        storage.set("vscode.lastModel", ("VS Code · " + base + " · " + name))
        return answer
    saved = storage.get("vscode." + feature, storage.get("vscode.model"))
    consent = saved == "auto" or saved in (MODELS[1:] if visual else MODELS)
    if required_local is None and allow_online and consent and model in MODELS and (not visual or model.startswith("Qwen")) and not storage.get("update.localOnly", False):
        try:
            account = storage.get("vscode.account","default")
            key = credential("api.blackrock.build", account)
            if key:
                answer = post(ONLINE,model,key)
                if feature != "translation" or (
                    not storage.get("update.localOnly", False)
                    and storage.get("vscode.account", "default") == account
                    and storage.get("vscode." + feature, storage.get("vscode.model")) == saved
                ):
                    return answer
        except (OSError, KeyError, ValueError, IndexError):
            pass
    with opener.open(LOCAL + "/models",timeout=3) as response:
        models = json.load(response)["data"]
    models.sort(key=lambda entry: entry.get("status", {}).get("value") != "loaded")
    if not visual:
        models.sort(key=lambda entry: entry["id"] != "qwen3.5-9b")
    for entry in models:
        name = entry["id"]
        if required_local and name != required_local:
            continue
        modalities = entry.get("architecture", {}).get("input_modalities", [])
        if "embed" in name.lower() or "rerank" in name.lower():
            continue
        if not visual or "image" in modalities or (not modalities and any(word in name.lower() for word in ("-vl","vision"))):
            return post(LOCAL,name)
    raise OSError("Compatible local model unavailable")


def card():
    from PySide6.QtWidgets import QComboBox, QLineEdit, QPushButton
    from fccore import widgets as W
    c = W.Card("vscode-model","VS Code · DeepSeek / Qwen","sparkles",
               "Çevrimiçi model seçimi bu işlev için veri gönderimine izin verir. DeepSeek ve Qwen 4 için WireGuard tünelini açın.")
    selectors = {}
    for feature, title in (("model", "Asistan"), ("translation", "Çeviri"), ("photo", "Fotoğraftan doldurma")):
        select = QComboBox()
        select.addItem("Otomatik · " + (MODELS[1] if feature == "photo" else MODELS[0]), "auto")
        select.addItem("Cihaz araçları", "")
        select.addItem("VS Code · 127.0.0.1:18234", "vscode-local")
        for model in MODELS:
            if feature != "photo" or model.startswith("Qwen"):
                select.addItem(model, model)
        saved = storage.get("vscode." + feature, storage.get("vscode.model", "auto"))
        select.setCurrentIndex(max(0, select.findData(saved)))
        c.add(W.field(title, select))
        selectors[feature] = select
    account = QLineEdit(storage.get("vscode.account","default"))
    key = QLineEdit()
    key.setEchoMode(QLineEdit.Password)
    def changed(*_):
        key.clear()
        key.setEnabled(any(box.currentData() in (*MODELS, "auto") for box in selectors.values()))
    changed()
    for box in selectors.values():
        box.currentIndexChanged.connect(changed)
    account.textChanged.connect(lambda _: key.clear())
    status = W.label(storage.get("vscode.lastModel", ""), "muted", wrap=True)
    def save():
        user = account.text().strip() or "default"
        try:
            if key.text().strip() and any(box.currentData() in (*MODELS, "auto") for box in selectors.values()):
                credential("api.blackrock.build",user,key.text())
            storage.set("vscode.account",user)
            for feature, box in selectors.items():
                storage.set("vscode." + feature, box.currentData())
            key.clear()
            status.setText("✓")
        except OSError:
            status.setText("Windows anahtarı kaydedemedi.")
    for title, widget in (("Hesap",account),("API key",key)):
        c.add(W.field(title,widget))
    button = QPushButton("Kaydet")
    button.clicked.connect(save)
    c.add(button)
    c.add(status)
    return c
