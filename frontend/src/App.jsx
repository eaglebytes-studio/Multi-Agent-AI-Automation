import { useCallback, useEffect, useState } from 'react';

const API = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '')).replace(/\/+$/, '');

const LABELS = {
  'trend-research': 'Trend research',
  'content-script': 'Content script',
  optimization: 'Optimization',
  'n8n-publish': 'Send to n8n',
};
const NEEDS_ITEM = ['optimization', 'n8n-publish'];

function readToken() {
  try { return sessionStorage.getItem('token') || ''; } catch { return ''; }
}

async function request(path, token, body) {
  if (!API) throw new Error('VITE_API_BASE_URL is not set for this build');
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  if (body) headers['Content-Type'] = 'application/json';
  const res = await fetch(API + path, {
    method: body ? 'POST' : 'GET',
    headers,
    body: body && JSON.stringify(body),
  }).catch(() => { throw new Error('Cannot reach the backend'); });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === 'string' ? detail : `Request failed (HTTP ${res.status})`);
  }
  return data;
}

const when = (iso) => new Date(iso).toLocaleString();
const show = (value, unit = '') => (value === null || value === undefined ? '—' : `${value}${unit}`);

export default function App() {
  const [token, setToken] = useState(readToken);
  const [draftToken, setDraftToken] = useState(token);
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [agent, setAgent] = useState('trend-research');
  const [topic, setTopic] = useState('');
  const [platform, setPlatform] = useState('Instagram Reels');
  const [itemId, setItemId] = useState('');
  const [busy, setBusy] = useState(false);
  const [runError, setRunError] = useState('');

  const load = useCallback(async () => {
    try {
      const [agents, stats, runs, items] = await Promise.all(
        ['/api/agents', '/api/dashboard/stats', '/api/runs', '/api/content'].map((p) => request(p, token)),
      );
      setData({ agents, stats, runs, items });
      setLoadError('');
    } catch (err) {
      setData(null);
      setLoadError(err.message);
    }
  }, [token]);

  useEffect(() => { load(); }, [load]);

  function saveToken(event) {
    event.preventDefault();
    try { sessionStorage.setItem('token', draftToken); } catch { /* kept in memory only */ }
    if (draftToken === token) load();
    else setToken(draftToken);
  }

  async function run(event) {
    event.preventDefault();
    setBusy(true);
    setRunError('');
    try {
      await request(`/api/agents/${agent}/run`, token, {
        topic,
        platform,
        content_item_id: NEEDS_ITEM.includes(agent) ? Number(itemId) : null,
      });
    } catch (err) {
      setRunError(err.message);
    }
    await load();
    setBusy(false);
  }

  const needsItem = NEEDS_ITEM.includes(agent);
  const configured = data?.agents.find((a) => a.name === agent)?.configured;
  const ready = configured && (needsItem ? data.items.some((i) => String(i.id) === itemId) : topic.trim());

  return (
    <main>
      <header>
        <h1>Agent Dashboard</h1>
        <form onSubmit={saveToken}>
          <label>
            Access token
            <input type="password" value={draftToken} onChange={(e) => setDraftToken(e.target.value)} autoComplete="current-password" />
          </label>
          <button type="submit">Connect</button>
        </form>
      </header>

      {loadError && <p role="alert" className="error">{loadError}</p>}
      {!data && !loadError && <p role="status">Loading… a sleeping server can take a minute to wake.</p>}

      {data && (
        <>
          <dl className="stats">
            <div><dt>Total runs</dt><dd>{data.stats.total_runs}</dd></div>
            <div><dt>Success rate</dt><dd>{show(data.stats.success_rate, '%')}</dd></div>
            <div><dt>Average latency</dt><dd>{show(data.stats.avg_latency_ms, ' ms')}</dd></div>
            <div><dt>Content items</dt><dd>{data.stats.content_items}</dd></div>
          </dl>

          <section>
            <h2>Run an agent</h2>
            <form className="runner" onSubmit={run}>
              <label>
                Agent
                <select value={agent} onChange={(e) => { setAgent(e.target.value); setRunError(''); }}>
                  {data.agents.map((a) => <option key={a.name} value={a.name}>{LABELS[a.name] || a.name}</option>)}
                </select>
              </label>
              {needsItem ? (
                <label>
                  Content item
                  <select value={itemId} onChange={(e) => setItemId(e.target.value)}>
                    <option value="">{data.items.length ? 'Choose one' : 'Create a content script first'}</option>
                    {data.items.map((i) => <option key={i.id} value={i.id}>#{i.id} {i.title}</option>)}
                  </select>
                </label>
              ) : (
                <label>
                  Platform
                  <input value={platform} onChange={(e) => setPlatform(e.target.value)} maxLength={40} required />
                </label>
              )}
              {agent !== 'n8n-publish' && (
                <label className="wide">
                  {agent === 'optimization' ? 'Goal (optional)' : 'Topic'}
                  <textarea value={topic} onChange={(e) => setTopic(e.target.value)} maxLength={1000} rows={3} />
                </label>
              )}
              <button type="submit" disabled={!ready || busy}>{busy ? 'Running…' : 'Run Agent'}</button>
            </form>
            {!configured && <p className="error">This agent is not configured. Add its key or webhook URL on the backend.</p>}
            {runError && <p role="alert" className="error">{runError}</p>}
          </section>

          <section>
            <h2>Runs</h2>
            {data.runs.length === 0 && <p>No runs yet — click Run Agent to start.</p>}
            {data.runs.map((r) => (
              <details key={r.id}>
                <summary>
                  <strong>{LABELS[r.agent_name] || r.agent_name}</strong>
                  <span className={r.status}>{r.status}</span>
                  <span>{show(r.latency_ms, ' ms')}</span>
                  <time>{when(r.created_at)}</time>
                </summary>
                {r.error_message && <p className="error">{r.error_message}</p>}
                <pre>{JSON.stringify({ input: r.input_payload, output: r.output_result }, null, 2)}</pre>
              </details>
            ))}
          </section>

          <section>
            <h2>Content</h2>
            {data.items.length === 0 && <p>No content yet — run the Content script agent.</p>}
            {data.items.map((i) => (
              <details key={i.id}>
                <summary>
                  <strong>#{i.id} {i.title}</strong>
                  <span>{i.platform}</span>
                  <span>{i.status}</span>
                  <time>{when(i.created_at)}</time>
                </summary>
                <pre>{JSON.stringify(i.script_json, null, 2)}</pre>
              </details>
            ))}
          </section>
        </>
      )}
    </main>
  );
}
