// 저장한 공고를 계정과 맞춘다. 공고(url)마다 더 나중에 바뀐 쪽을 쓴다.
(root => {
  const LIB = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.121.0/dist/umd/supabase.js';
  const SRI = 'sha384-8iyj9fdzaHyaEbnrpV+/XO7DfQDpyCLUCXjvf8ZUSCdo2V6Tl2aFEkgp+PKsaN+p';
  const FIELDS = ['c', 't', 'l', 'd', 'k', 'y', 's', 'v', 'w', 'a'];

  // star: [{u, g(단계), m(바꾼 시각), ...공고}], del: {url: 지운 시각}, rows: 서버의 행
  function merge(star, del, rows) {
    const mine = new Map(star.map(s => [s.u, s])), theirs = new Map(rows.map(r => [r.url, r]));
    const out = [], left = {}, push = [];
    for (const u of new Set([...mine.keys(), ...Object.keys(del), ...theirs.keys()])) {
      const s = mine.get(u), r = theirs.get(u), m = s ? s.m || 1 : del[u] || 0;
      if (r && r.changed_at >= m) {
        if (!r.deleted) out.push({ ...r.job, ...(s || {}), u, g: r.stage, m: r.changed_at });
      } else if (s) {
        out.push({ ...s, m });
        push.push({ url: u, stage: s.g || 0, job: Object.fromEntries(FIELDS.filter(f => s[f] !== undefined).map(f => [f, s[f]])), deleted: false, changed_at: m });
      } else if (r && !r.deleted) {
        left[u] = m;
        push.push({ url: u, stage: r.stage, job: {}, deleted: true, changed_at: m });
      }
    }
    return { star: out, del: left, push };
  }

  const script = () => root.supabase ? Promise.resolve() : new Promise((ok, no) => {
    const s = document.createElement('script');
    Object.assign(s, { src: LIB, integrity: SRI, crossOrigin: 'anonymous', onload: ok, onerror: () => no(new Error('library')) });
    document.head.append(s);
  });

  // io.get() -> {star, del, owner}, io.set({star, del, owner}), io.status(state, name)
  // state: off(설정 없음) out(로그아웃) busy ok error
  async function start(cfg, io) {
    const api = { signIn() {}, async signOut() {}, changed() {} };
    if (!cfg?.url || !cfg?.key) { io.status('off'); return api; }
    let db, user = null, running = null, again = false, timer;
    const say = s => io.status(s, user?.user_metadata?.user_name || user?.email || '');

    async function pull() {
      const rows = [];
      for (let i = 0; ; i += 500) {
        const { data, error } = await db.from('applications').select('url,stage,job,deleted,changed_at').order('url').range(i, i + 499);
        if (error) throw error;
        rows.push(...data);
        if (data.length < 500) return rows;
      }
    }
    async function once(id) {
      const rows = await pull();
      if (user?.id !== id) return;
      const now = io.get(), other = now.owner && now.owner !== id; // 다른 계정이 남긴 목록은 섞지 않는다
      const r = merge(other ? [] : now.star, other ? {} : now.del, rows);
      io.set({ star: r.star, del: r.del, owner: id });
      for (let i = 0; i < r.push.length; i += 200) {
        const { error } = await db.from('applications').upsert(r.push.slice(i, i + 200).map(x => ({ ...x, user_id: id })), { onConflict: 'user_id,url' });
        if (error) throw error;
      }
      if (user?.id !== id) return;
      const after = io.get(), del = { ...after.del };
      for (const p of r.push) if (p.deleted && del[p.url] === p.changed_at) delete del[p.url];
      io.set({ ...after, del });
    }
    function sync() {
      if (!user) return Promise.resolve(false);
      if (running) { again = true; return running; }
      say('busy');
      running = (async () => {
        try {
          do { again = false; await once(user.id); } while (again && user);
          if (user) say('ok');
          return true;
        } catch (e) { console.error('sync', e?.message || e); if (user) say('error'); return false; }
        finally { running = null; }
      })();
      return running;
    }
    api.changed = () => { if (user) { clearTimeout(timer); timer = setTimeout(sync, 500); } };
    api.retry = sync;
    try { await script(); } catch { io.status('error'); return api; }
    db = root.supabase.createClient(cfg.url, cfg.key, { auth: { flowType: 'pkce' } }); // 주소의 #는 화면 이동에 쓰므로 pkce
    api.signIn = async () => {
      const { error } = await db.auth.signInWithOAuth({ provider: 'github', options: { redirectTo: location.origin + location.pathname } });
      if (error) io.status('error');
    };
    // 이 브라우저의 목록은 계정에 다 올린 뒤에만 지운다
    api.signOut = async () => {
      clearTimeout(timer);
      if (!await sync()) return false;
      const { error } = await db.auth.signOut({ scope: 'local' });
      if (error) { say('error'); return false; }
      user = null; io.set({ star: [], del: {}, owner: '' }); io.status('out');
      return true;
    };
    db.auth.onAuthStateChange((event, session) => {
      const next = session?.user || null, changed = next?.id !== user?.id;
      user = next;
      if (!user) io.status('out'); else if (changed) setTimeout(sync, 0); // 이 콜백 안에서 바로 요청하면 멈출 수 있다
    });
    addEventListener('online', sync);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) sync(); });
    return api;
  }
  root.Sync = { merge, start };
})(globalThis);
