(() => {
  const dialog = document.createElement('dialog');
  dialog.id = 'marketAssistant';
  dialog.setAttribute('aria-labelledby', 'assistantTitle');
  const options = values => values.map(v => '<option>'+esc(v)+'</option>').join('');
  dialog.innerHTML = `
    <header><h2 id="assistantTitle">集市助手</h2><button class="quiet" id="assistantClose">关闭</button></header>
    <form id="assistantQuestion">
      <label>想找什么？<input name="question" maxlength="240" required placeholder="东校区有30元以内的数据库教材吗？"></label>
      <button class="publish">帮我找</button>
    </form>
    <form id="assistantFilters">
      <label>商品关键词<input name="keyword" maxlength="100"></label>
      <label>分类<select name="category"><option value="">全部分类</option>${options(cats.slice(1))}</select></label>
      <label>校区<select name="campus"><option value="">全部校区</option>${options(['东校区','西校区','南校区'])}</select></label>
      <label>最高预算（元）<input name="max_price" type="number" min="0" max="999999" step="0.01"></label>
      <button class="quiet">按条件查找</button>
    </form>
    <p id="assistantStatus" role="status">可以输入一句话，也可以直接选择条件。</p>
    <div id="assistantResults"></div>
    <details id="assistantSeller"><summary>我的在售商品可以应征哪些求购？</summary><div></div></details>`;
  document.body.append(dialog);
  const get = id => dialog.querySelector('#'+id);
  const question = get('assistantQuestion');
  const filters = get('assistantFilters');
  const status = get('assistantStatus');
  const results = get('assistantResults');
  const seller = get('assistantSeller');
  let revision = 0;

  $('#assistantButton').onclick = () => {
    revision++;
    question.reset();
    filters.reset();
    results.replaceChildren();
    seller.open = false;
    seller.querySelector('div').replaceChildren();
    status.textContent = '可以输入一句话，也可以直接选择条件。';
    dialog.showModal();
  };
  get('assistantClose').onclick = () => dialog.close();
  dialog.addEventListener('close', () => { revision++; });

  async function search(ticket, note) {
    results.replaceChildren();
    status.textContent = '正在查询在售商品…';
    const f = Object.fromEntries(new FormData(filters));
    const params = new URLSearchParams();
    for (const [field, value] of Object.entries(f)) {
      if (value !== '') params.set(field === 'keyword' ? 'q' : field, value);
    }
    const rows = (await api('/products?' + params)).filter(p => p.owner_id !== currentUser.id);
    if (ticket !== revision) return;
    status.textContent = note + (rows.length ? '找到 '+rows.length+' 件在售商品。' : '没有找到符合条件的在售商品。');
    if (rows.length) {
      results.innerHTML = rows.map(p => '<article><div><strong>'+esc(p.title)+'</strong>'+browseOnlyBadge(p.owner_id,p.status)+'<small>'+
        esc(p.campus)+' · '+esc(p.category)+' · ¥'+Number(p.price).toFixed(2)+'</small></div>'+
        '<button class="quiet" data-product="'+p.id+'">查看商品</button></article>').join('');
    } else {
      if (f.campus) results.insertAdjacentHTML('beforeend','<button class="quiet" data-wider>查全部校区</button> ');
      results.insertAdjacentHTML('beforeend','<button class="publish" data-draft>填写求购</button>');
    }
  }
  function reportError(ticket) {
    if (ticket === revision) status.textContent = '查询失败，请确认本地服务已启动后重试。';
  }
  question.onsubmit = async e => {
    e.preventDefault();
    const ticket = ++revision;
    results.replaceChildren();
    status.textContent = '正在提取找物条件…';
    try {
      const request = {text:question.elements.question.value.trim()};
      if (!request.text) { status.textContent = '请输入想找的物品。'; return; }
      const parsed = await api('/assistant/parse',{method:'POST',body:JSON.stringify(request)});
      if (ticket !== revision) return;
      for (const [field,value] of Object.entries(parsed.filters)) filters.elements[field].value = value ?? '';
      const source = {local:'本地规则解析。',fallback:'在线解析暂不可用，已使用本地规则。',deepseek:'DeepSeek 已提取条件。'};
      await search(ticket, source[parsed.mode]);
    } catch { reportError(ticket); }
  };
  filters.onsubmit = e => {
    e.preventDefault();
    const ticket = ++revision;
    search(ticket, '').catch(() => reportError(ticket));
  };
  filters.oninput = () => {
    revision++;
    results.replaceChildren();
    status.textContent = '点击“按条件查找”查看结果。';
  };
  results.onclick = async e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.hasAttribute('data-wider')) {
      filters.elements.campus.value = '';
      filters.requestSubmit();
    } else if (b.hasAttribute('data-draft')) {
      dialog.close();
      navigate('#wanted');
      $('#newWanted').click();
      const draft = $('#wantedForm').elements;
      const f = filters.elements;
      draft.title.value = ('求购'+f.keyword.value).slice(0,80);
      draft.campus.value = f.campus.value;
      draft.category.value = f.category.value;
      draft.budget.value = f.max_price.value;
      draft.description.value = question.elements.question.value;
      draft.title.focus();
    } else if (b.dataset.product) {
      const ticket = revision;
      try {
        await refreshProducts();
        if (ticket === revision) { dialog.close(); detail(Number(b.dataset.product)); }
      } catch { reportError(ticket); }
    }
  };
  seller.ontoggle = async () => {
    if (!seller.open) return;
    const box = seller.querySelector('div');
    box.textContent = '正在查找自己的在售商品…';
    const user = currentUser.id;
    try {
      const own = (await api('/products?mine=true')).filter(p => p.status === 'on_sale');
      if (!dialog.open || currentUser.id !== user) return;
      box.innerHTML = own.length ? own.map(p => '<article><strong>'+esc(p.title)+'</strong>'+
        '<button class="quiet" data-match="'+p.id+'">查看匹配求购</button></article>').join('')
        : '<p>发布一件在售商品后，就能查看匹配求购。</p>';
    } catch { box.textContent = '商品加载失败，请重新展开。'; }
  };
  seller.onclick = async e => {
    const b = e.target.closest('[data-match]');
    if (!b) return;
    const ticket = revision;
    try {
      await refreshProducts();
      if (ticket !== revision) return;
      dialog.close(); detail(Number(b.dataset.match));
      document.querySelector('#wantedMatches')?.scrollIntoView({block:'start'});
    } catch { reportError(ticket); }
  };
})();
