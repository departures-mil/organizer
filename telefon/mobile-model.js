/* Android model selection. Credentials are stored by the native bridge. */
(function () {
  'use strict';
  const models = [
    {id:'DeepSeek-V4.1-Flash-1214-UNCENSORED', vision:false},
    {id:'Qwen-4-35B-A3B-Abliterated', vision:true},
    {id:'Qwen-3.6-35B-A3B-Abliterated', vision:true}
  ];
  const native = () => window.Native;
  const account = () => localStorage.getItem('mobileModel.account') || 'default';
  const waiting = new Map();
  let sequence = 0;
  window.mobileModelResult = function (id, answer) {
    const finish = waiting.get(id);
    if (finish) finish(answer);
  };
  function selection(visual) {
    const saved = localStorage.getItem('mobileModel.selection');
    const selected = models.find(model => model.id === saved);
    if (saved != null && !selected) return undefined;
    if (visual && (!selected || !selected.vision)) return models[1];
    return selected || models[0];
  }
  function onlineAllowed(visual) {
    const saved = localStorage.getItem('mobileModel.selection');
    const consent = localStorage.getItem('mobileModel.allowOnline.mobileModel.selection');
    if (consent === 'yes' || consent === 'no') return consent === 'yes';
    return models.some(m => m.id === saved && m.id !== 'vscode-local' && (!visual || m.vision));
  }
  function available(visual) {
    const model = selection(visual);
    return !!(onlineAllowed(visual) && model && native() && native().modelKeyHas && native().modelKeyHas(account()) && navigator.onLine && (!visual || model.vision) &&
      !FC.storage.get('update.localOnly', false));
  }
  function card(description, visual) {
    const lang = FC.i18n.lang();
    const hint = {tr:'DeepSeek ve Qwen 4 için WireGuard tünelini açın.', en:'Enable the WireGuard tunnel for DeepSeek and Qwen 4.', ar:'فعّل نفق WireGuard لخدمتي DeepSeek وQwen 4.'};
    const box = FC.ui.card({title:'VS Code · api.blackrock.build', desc:description + ' ' + (hint[lang] || hint.en)});
    const login = FC.ui.el('input', {type:'text', value:account(), maxlength:200, placeholder:'Account'});
    login.onchange = () => { localStorage.setItem('mobileModel.account', login.value.trim() || 'default'); input.value = ''; };
    const select = document.createElement('select');
    const offline = {tr:'Cihazda işle', en:'Process on device', ar:'المعالجة على الجهاز'};
    select.add(new Option(offline[lang] || offline.en, ''));
    models.filter(m => !visual || m.vision).forEach(m => select.add(new Option(m.id, m.id)));
    select.value = (selection(visual) || {}).id || '';
    const input = FC.ui.el('input', {type:'password', autocomplete:'off', placeholder:'API key', dir:'ltr'});
    input.disabled = !select.value;
    select.onchange = () => {
      input.value = ''; input.disabled = !select.value;
      localStorage.setItem('mobileModel.selection', select.value);
      permission.onchange();
    };
    input.onchange = () => { if (input.value.trim() && native().modelKeySave(account(), input.value.trim())) input.value = ''; };
    const permission = FC.ui.el('input', {type:'checkbox'});
    permission.checked = onlineAllowed(visual);
    permission.onchange = () => localStorage.setItem('mobileModel.allowOnline.mobileModel.selection', permission.checked ? 'yes' : 'no');
    const labels = {tr:'Bu işlev için çevrimiçi işlemeye izin ver',en:'Allow online processing for this feature',ar:'السماح بالمعالجة عبر الإنترنت لهذه الميزة'};
    box.append(select, login, input, FC.ui.el('label', null, [permission, labels[lang] || labels.en]));
    if (!visual && typeof Lan !== 'undefined' && Lan.peer()) {
      const peer = Lan.peer();
      const checkbox = FC.ui.el('input', {type:'checkbox'});
      checkbox.checked = localStorage.getItem('mobileModel.translationPeer') === peer;
      checkbox.onchange = () => localStorage.setItem('mobileModel.translationPeer', checkbox.checked ? peer : '');
      const descriptions = {tr:'Çeviri için eşleştirilmiş bilgisayarı kullan', en:'Use paired computer for translation', ar:'استخدم الكمبيوتر المقترن للترجمة'};
      box.append(FC.ui.el('label', null, [checkbox, (descriptions[lang] || descriptions.en) + ' · ' + peer]));
    }
    return box;
  }
  async function request(messages, visual, onResult, model = selection(visual)?.id) {
    if (!available(visual)) throw new Error('OFFLINE');
    const body = JSON.stringify({model, messages, temperature:0});
    const id = String(++sequence);
    const response = await new Promise((resolve, reject) => {
      const timer = setTimeout(() => window.mobileModelResult(id, ''), 25000);
      waiting.set(id, answer => {
        clearTimeout(timer); waiting.delete(id);
        if (answer) resolve(answer); else reject(new Error('OFFLINE'));
      });
      try { native().modelRequest(id, account(), body); }
      catch (error) { window.mobileModelResult(id, ''); }
    });
    const data = JSON.parse(response);
    const choice = data.choices[0];
    if (!choice || typeof choice.message?.content !== "string" || !choice.message.content.trim()) throw Error("Empty response");
    if (onResult) {
      if (choice.finish_reason === 'length') throw Error('Incomplete translation');
      onResult(data.model || JSON.parse(body).model);
    }
    return choice.message.content;
  }
  async function translate(text, src, dst, progress) {
    const first = selection(false)?.id;
    const login = account();
    const allowed = () => available(false) && account() === login && selection(false)?.id === first;
    for (const model of new Set([first, models[1].id])) {
      if (!allowed()) break;
      progress('VS Code · ' + model + ' · online');
      let actual;
      try {
        const answer = await request([
          {role:'system', content:'Translate inventory text from ' + src + ' to ' + dst + '. Return only the translation.'},
          {role:'user', content:text}
        ], false, name => { actual = name; }, model);
        if (allowed()) return [answer, 'VS Code · ' + actual + ' · online'];
      } catch (_) { /* Try the next permitted model. */ }
    }
    const peer = Lan.peer();
    const localAllowed = () => peer && Lan.available() && Lan.peer() === peer && localStorage.getItem('mobileModel.translationPeer') === peer;
    if (localAllowed()) {
      const [host, port] = peer.split(':');
      const key = await Lan.keyFor(host);
      if (key && localAllowed()) {
        const label = 'VS Code · qwen3.5-9b · offline';
        progress(label);
        try {
          const reply = await Lan.post(host, port, '/organizer/lan/translate', {key, text, src, dst});
          if (localAllowed() && reply.model === 'qwen3.5-9b' && typeof reply.translation === 'string' && reply.translation.trim()) return [reply.translation, label];
        } catch (_) { /* The on-device dictionary can still be used. */ }
      }
    }
    return null;
  }
  function agent(app) {
    return {
      ai: () => available(false) ? {provider:'vscode', model:selection().id, key:'native'} : null,
      fetch: async (url, options) => {
        if (url !== 'https://api.openai.com/v1/chat/completions') return fetch(url, options);
        const own = FC.agent.summary().apps[app] || {};
        const counters = {minutes:Number(own.w)||0, sessions:Number(own.ses)||0, errors:Number(own.err)||0};
        const content = await request([{role:'user', content:'Give short productivity suggestions in ' + FC.i18n.lang() +
          ' as a JSON array of strings. App usage counts: ' + JSON.stringify(counters)}], false);
        return {ok:true, json:async () => ({choices:[{message:{content}}]})};
      }
    };
  }
  window.MobileModel = {available, card, request, agent, selection, translate};
})();
