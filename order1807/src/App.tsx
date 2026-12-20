import { useEffect, useRef, useState } from 'react';

type Step = 'entry' | 'consent' | 'profile' | 'policy' | 'station' | 'booking' | 'result' | 'me' | 'withdrawn';

interface AppState {
  sessionId: string;
  sourceChannel: string;
  step: Step;
  consent: { accepted: boolean; version: string; agreed_at: string } | null;
  profile: Record<string, unknown> | null;
  station: { id: string; name: string; distance_km: number; openings: number; slots: string[] } | null;
  slot: string;
  booking: { result_code: string; station_id: string; slot: string } | null;
  policyAnswer: string;
  citations: { source: string; section: string }[];
}

const KEY = 'order1807_state';
const SESSION_KEY = 'order1807_session';

const initialState = (): AppState => {
  const params = new URLSearchParams(window.location.search);
  const channel = params.get('source_channel') || 'direct';
  const saved = localStorage.getItem(KEY);
  if (saved) {
    try {
      const parsed = JSON.parse(saved) as AppState;
      if (parsed && parsed.sourceChannel) return parsed;
    } catch {
      localStorage.removeItem(KEY);
    }
  }
  return {
    sessionId: '',
    sourceChannel: channel,
    step: 'entry',
    consent: null,
    profile: null,
    station: null,
    slot: '',
    booking: null,
    policyAnswer: '',
    citations: [],
  };
};

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  });
  if (!response.ok) throw new Error(`${path} -> HTTP ${response.status}`);
  return (await response.json()) as T;
}

export default function App() {
  const [state, setState] = useState<AppState>(initialState);
  const [checked, setChecked] = useState(false);
  const [declined, setDeclined] = useState(false);
  const [consentMeta, setConsentMeta] = useState<{ version: string; text: string } | null>(null);
  const [policyQuestion, setPolicyQuestion] = useState('');
  const [stations, setStations] = useState<{ id: string; name: string; distance_km: number; openings: number; slots: string[] }[]>([]);
  const [notice, setNotice] = useState('');
  const withdrawnRef = useRef(false);

  useEffect(() => {
    if (withdrawnRef.current) return;
    localStorage.setItem(KEY, JSON.stringify(state));
    sessionStorage.setItem(SESSION_KEY, state.sessionId);
  }, [state]);

  useEffect(() => {
    api<{ version: string; text: string }>('/api/v1/consent/version')
      .then(setConsentMeta)
      .catch(() => setConsentMeta({ version: 'v1.0-2026-11-02', text: 'AI 助手协助收集求职信息。' }));
  }, []);

  const patch = (p: Partial<AppState>) => setState((s) => ({ ...s, ...p }));

  const start = async () => {
    const data = await api<{ session_id: string }>('/api/v1/sessions', {
      method: 'POST',
      body: JSON.stringify({ source_channel: state.sourceChannel }),
    });
    patch({ sessionId: data.session_id, step: 'consent' });
  };

  const agree = async () => {
    if (!checked) return;
    const agreed_at = new Date().toISOString();
    await api('/api/v1/consent', {
      method: 'POST',
      body: JSON.stringify({
        session_id: state.sessionId,
        accepted: true,
        version: consentMeta?.version || 'v1.0-2026-11-02',
        agreed_at,
      }),
    });
    patch({ consent: { accepted: true, version: consentMeta?.version || 'v1.0-2026-11-02', agreed_at }, step: 'profile' });
  };

  const submitProfile = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = {
      session_id: state.sessionId,
      name: String(form.get('name') || ''),
      phone: String(form.get('phone') || ''),
      city: String(form.get('city') || ''),
      desired_role: String(form.get('desired_role') || ''),
      available_time: String(form.get('available_time') || ''),
      has_vehicle: form.get('has_vehicle') === 'on',
      emergency_contact: String(form.get('emergency_contact') || ''),
    };
    const data = await api<Record<string, unknown>>('/api/v1/candidate/profile', {
      method: 'POST',
      body: JSON.stringify(body),
    });
    patch({ profile: data, step: 'policy' });
  };

  const askPolicy = async () => {
    const data = await api<{ answer: string; citations: { source: string; section: string }[] }>(
      `/api/v1/policies?q=${encodeURIComponent(policyQuestion)}`,
    );
    patch({ policyAnswer: data.answer, citations: data.citations });
  };

  const loadStations = async () => {
    const data = await api<{ items: typeof stations }>(`/api/v1/stations?city=${encodeURIComponent('武汉')}`);
    setStations(data.items);
    patch({ step: 'station' });
  };

  const book = async () => {
    if (!state.station || !state.slot) return;
    const data = await api<{ result_code: string; station_id: string; slot: string }>('/api/v1/bookings', {
      method: 'POST',
      body: JSON.stringify({ session_id: state.sessionId, station_id: state.station.id, slot: state.slot }),
    });
    patch({ booking: data, step: 'result' });
  };

  const withdraw = async () => {
    if (state.sessionId) {
      await api('/api/v1/me/withdraw', {
        method: 'POST',
        body: JSON.stringify({ session_id: state.sessionId }),
      }).catch(() => undefined);
    }
    withdrawnRef.current = true;
    localStorage.clear();
    sessionStorage.clear();
    setState({
      sessionId: '', sourceChannel: state.sourceChannel, step: 'withdrawn',
      consent: null, profile: null, station: null, slot: '', booking: null,
      policyAnswer: '', citations: [],
    });
  };

  const exportProfile = () => {
    const blob = new Blob([JSON.stringify(state.profile || {}, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'my-profile.json';
    a.click();
    URL.revokeObjectURL(url);
    setNotice('已导出个人信息副本');
  };

  const correctProfile = async () => {
    if (!state.profile) return;
    await api('/api/v1/me/profile', {
      method: 'PUT',
      body: JSON.stringify({ session_id: state.sessionId, fields: { desired_role: '站点骑手（已更正）' } }),
    });
    setNotice('已更正：期望岗位 = 站点骑手（已更正）');
  };

  const deleteProfile = async () => {
    await api(`/api/v1/me/profile?session_id=${state.sessionId}`, { method: 'DELETE' });
    patch({ profile: null, booking: null });
    setNotice('个人信息已删除');
  };

  const backToFlow = () => patch({ step: state.booking ? 'result' : state.profile ? 'policy' : 'entry' });

  return (
    <div className="app">
      <header className="ai-badge" data-testid="ai-badge">
        <span className="dot" /> AI 助手协助填写 · 信息仅用于本次招募 · 可随时撤回
      </header>
      <nav className="topbar">
        <span className="brand">骑手招聘 · 自助登记</span>
        <div className="nav-actions">
          <button data-testid="open-me" onClick={() => patch({ step: 'me' })}>个人信息中心</button>
          <button data-testid="logout-btn" onClick={withdraw}>退出并撤回</button>
        </div>
      </nav>

      <main className="card">
        {state.step === 'entry' && (
          <section>
            <h1 data-testid="entry-title">欢迎，开始自助登记</h1>
            <p className="muted">来源渠道：<b data-testid="source-channel">{state.sourceChannel}</b></p>
            <p>预计 3 分钟完成。全部数据为演示用合成数据。</p>
            <button data-testid="start-btn" className="primary" onClick={start}>开始登记</button>
          </section>
        )}

        {state.step === 'consent' && (
          <section>
            <h1 data-testid="consent-title">告知与同意</h1>
            <p className="muted">同意版本：<span data-testid="consent-version">{consentMeta?.version || '加载中'}</span></p>
            <p className="consent-text">{consentMeta?.text || '加载中…'}</p>
            <label className="checkline">
              <input type="checkbox" data-testid="consent-checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
              我已阅读并同意上述信息收集范围与权利说明
            </label>
            <div className="row">
              <button data-testid="agree-btn" className="primary" disabled={!checked} onClick={agree}>同意并开始</button>
              <button data-testid="decline-btn" onClick={() => setDeclined(true)}>不同意</button>
            </div>
            {declined && (
              <p className="exit" data-testid="phone-exit">如需人工协助，请致电 400-000-0000（电话咨询出口）</p>
            )}
          </section>
        )}

        {state.step === 'profile' && (
          <section>
            <h1 data-testid="profile-title">填写报名信息（7 项）</h1>
            <form onSubmit={submitProfile} className="form">
              <label>姓名<input name="name" data-testid="f-name" required defaultValue="测试用户" /></label>
              <label>手机号<input name="phone" data-testid="f-phone" required defaultValue="13800000000" /></label>
              <label>所在城市<input name="city" data-testid="f-city" required defaultValue="武汉" /></label>
              <label>意向岗位<input name="desired_role" data-testid="f-role" required defaultValue="配送骑手" /></label>
              <label>可工作时段<input name="available_time" data-testid="f-time" required defaultValue="全天" /></label>
              <label className="checkline"><input type="checkbox" name="has_vehicle" data-testid="f-vehicle" defaultChecked /> 有电动车</label>
              <label>紧急联系人<input name="emergency_contact" data-testid="f-emergency" required defaultValue="联系人甲" /></label>
              <button data-testid="profile-submit" className="primary" type="submit">提交并继续</button>
            </form>
            {state.profile && (
              <p className="token" data-testid="profile-token">name_token: {String(state.profile.name_token)}</p>
            )}
          </section>
        )}

        {state.step === 'policy' && (
          <section>
            <h1 data-testid="policy-title">政策问答</h1>
            <div className="row">
              <input data-testid="policy-input" value={policyQuestion} onChange={(e) => setPolicyQuestion(e.target.value)} placeholder="输入政策问题" />
              <button data-testid="policy-ask" onClick={askPolicy}>提问</button>
            </div>
            {state.policyAnswer && (
              <div className="answer" data-testid="policy-answer">
                <p>{state.policyAnswer}</p>
                <ul>
                  {state.citations.map((c, i) => (
                    <li key={i} data-testid="citation">出处：{c.source} · {c.section}</li>
                  ))}
                </ul>
              </div>
            )}
            <button data-testid="policy-next" className="primary" onClick={loadStations}>查看推荐站点</button>
          </section>
        )}

        {state.step === 'station' && (
          <section>
            <h1 data-testid="station-title">推荐站点</h1>
            {stations.map((s) => (
              <div className="station" key={s.id} data-testid={`station-${s.id}`}>
                <b>{s.name}</b>
                <span data-testid={`distance-${s.id}`}>距您 {s.distance_km} km</span>
                <span data-testid={`openings-${s.id}`}>在招 {s.openings} 人</span>
                <span data-testid={`slots-${s.id}`}>可约时段：{s.slots.join(' / ')}</span>
                <button data-testid={`select-${s.id}`} onClick={() => patch({ station: s, slot: s.slots[0], step: 'booking' })}>
                  选择并预约
                </button>
              </div>
            ))}
            <button className="ghost" onClick={() => patch({ step: 'policy' })}>返回</button>
          </section>
        )}

        {state.step === 'booking' && state.station && (
          <section>
            <h1 data-testid="booking-title">预约到站时间</h1>
            <p className="muted">站点：{state.station.name}</p>
            {state.station.slots.map((slot) => (
              <label className="slot" key={slot}>
                <input type="radio" name="slot" data-testid={`slot-${slot}`} checked={state.slot === slot} onChange={() => patch({ slot })} />
                {slot}
              </label>
            ))}
            <button data-testid="book-btn" className="primary" onClick={book}>确认预约</button>
          </section>
        )}

        {state.step === 'result' && (
          <section>
            <h1 data-testid="result-title">预约成功</h1>
            <p>结果码：<b data-testid="result-code">{state.booking?.result_code}</b></p>
            <p className="muted">站点：{state.booking?.station_id} · 时间：{state.booking?.slot}</p>
            <div className="row">
              <button data-testid="reschedule-btn" onClick={() => patch({ step: 'booking' })}>改约</button>
              <button data-testid="cancel-btn" onClick={() => patch({ booking: null, step: 'station' })}>取消预约</button>
            </div>
          </section>
        )}

        {state.step === 'me' && (
          <section>
            <h1 data-testid="me-title">个人信息中心</h1>
            <p className="muted">四项自助权利：查看 / 导出 / 更正 / 删除</p>
            <div className="grid">
              <button data-testid="me-view" onClick={() => setNotice(JSON.stringify(state.profile || {}))}>查看</button>
              <button data-testid="me-export" onClick={exportProfile}>导出</button>
              <button data-testid="me-correct" onClick={correctProfile}>更正</button>
              <button data-testid="me-delete" onClick={deleteProfile}>删除</button>
            </div>
            {notice && <p className="notice" data-testid="me-notice">{notice}</p>}
            <button className="ghost" data-testid="me-back" onClick={backToFlow}>返回流程</button>
          </section>
        )}

        {state.step === 'withdrawn' && (
          <section>
            <h1 data-testid="withdrawn-title">已撤回授权</h1>
            <p data-testid="withdrawn-notice">本地缓存与会话已清空，个人信息已删除。</p>
          </section>
        )}
      </main>
      <footer className="footer">演示环境 · 合成数据 · 共用接口契约 v1</footer>
    </div>
  );
}
