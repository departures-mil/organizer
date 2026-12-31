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
  function selection() {
    return models.find(m => m.id === localStorage.getItem('mobileModel.selection'));
  }
  function available(visual) {
    const model = selection();
    return !!(model && native() && native().modelKeyHas && native().modelKeyHas(account()) && navigator.onLine && (!visual || model.vision) &&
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
    select.value = (selection() || {}).id || '';
    const input = FC.ui.el('input', {type:'password', autocomplete:'off', placeholder:'API key', dir:'ltr'});
    input.disabled = !select.value;
    select.onchange = () => {
      input.value = ''; input.disabled = !select.value;
      localStorage.setItem('mobileModel.selection', select.value);
    };
    input.onchange = () => { if (input.value.trim() && native().modelKeySave(account(), input.value.trim())) input.value = ''; };
    box.append(select, login, input);
    return box;
  }
  async function request(messages, visual) {
    if (!available(visual)) throw new Error('OFFLINE');
    const body = JSON.stringify({model:selection().id, messages, temperature:0});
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
    return JSON.parse(response).choices[0].message.content;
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
  window.MobileModel = {available, card, request, agent, selection};
})();
