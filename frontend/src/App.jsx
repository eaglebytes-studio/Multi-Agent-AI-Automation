import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

const API = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '')).replace(/\/+$/, '');
const DEMO_TOKEN = import.meta.env.VITE_DEMO_TOKEN || '';
const TOKEN_KEY = 'api_access_token';
const PRODUCTION_PLATFORMS = ['Instagram Reels', 'YouTube Shorts', 'Facebook'];
const PRODUCTION_STAGES = [
  { id: 'researching', label: 'Research' },
  { id: 'scripting', label: 'Script' },
  { id: 'tts', label: 'Voice' },
  { id: 'visuals', label: 'Visuals' },
  { id: 'ffmpeg', label: 'Render' },
  { id: 'upload', label: 'Upload' },
  { id: 'webhook', label: 'Handoff' },
  { id: 'completed', label: 'Complete' },
];
const PRODUCTION_WORKFLOW = [
  { id: 'trigger', label: 'Trigger', description: 'Submit a niche, platform, and safe run mode.' },
  { id: 'researching', label: 'Research', description: 'Find an original angle; sanitize provider text.' },
  { id: 'scripting', label: 'Script Writer', description: 'Build a high-retention hook, scenes, and CTA.' },
  { id: 'tts', label: 'Multi-Lang Voice', description: 'Speak the requested language with Edge neural TTS.' },
  { id: 'visuals', label: 'Visuals', description: 'Find portrait 9:16 stock imagery for each scene.' },
  { id: 'ffmpeg', label: 'FFmpeg + Watermark', description: 'Render H.264 with captions and Eaglebytes branding.' },
  { id: 'upload', label: 'Cloudinary', description: 'Upload the rendered MP4 to public storage.' },
  { id: 'webhook', label: 'Activepieces', description: 'Hand off only in explicit live mode.' },
  { id: 'completed', label: 'Results & Earnings', description: 'Track results only when synced by webhook or PATCH.' },
];
const PRODUCTION_LANGUAGES = ['en-US', 'hi-IN', 'bn-IN', 'es-ES', 'fr-FR', 'pt-BR'];

const AGENTS = [
  { name: 'trend-research', label: 'Trend Research', short: 'Research', description: 'Find the signal in what is trending.' },
  { name: 'content-script', label: 'Content Script', short: 'Script', description: 'Turn an idea into a ready-to-shoot script.' },
  { name: 'optimization', label: 'Optimization', short: 'Optimize', description: 'Tune a saved script for stronger retention.' },
  { name: 'n8n-publish', label: 'n8n Publish', short: 'Publish', description: 'Send approved content into your workflow.' },
];
const NEEDS_ITEM = new Set(['optimization', 'n8n-publish']);
const PLATFORMS = ['Instagram Reels', 'TikTok', 'YouTube Shorts', 'YouTube', 'LinkedIn'];
const isProductionTerminal = (status) => ['completed', 'failed', 'hook_failed'].includes(status);
const EMPTY_DATA = {
  agents: AGENTS.map(({ name }) => ({ name, configured: false })),
  platformFlags: {},
  stats: {
    total_runs: 0, success_rate: null, avg_latency_ms: null, content_items: 0,
    jobs: 0, published: 0, views: 0, likes: 0, shares: 0, comments: 0, estimated_earnings_usd: 0,
  },
  runs: [],
  items: [],
};

class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

function readToken() {
  try {
    const saved = window.localStorage.getItem(TOKEN_KEY) || window.localStorage.getItem('token');
    if (saved) return saved;
  } catch {
    // Continue with the previous-session and public-demo options.
  }
  try {
    return window.sessionStorage.getItem('token') || DEMO_TOKEN;
  } catch {
    return DEMO_TOKEN;
  }
}

async function request(path, token, body, signal, timeoutMs = 30000, method) {
  if (!API) throw new Error('VITE_API_BASE_URL is not set for this build.');
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  if (body) headers['Content-Type'] = 'application/json';

  let response;
  const controller = new AbortController();
  const abortRequest = () => controller.abort();
  if (signal?.aborted) controller.abort();
  else signal?.addEventListener('abort', abortRequest, { once: true });
  const timeout = window.setTimeout(abortRequest, timeoutMs);
  try {
    response = await fetch(API + path, {
      method: method || (body ? 'POST' : 'GET'),
      headers,
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch {
    throw new Error('Cannot reach the backend. It may be starting up or temporarily unavailable.');
  } finally {
    window.clearTimeout(timeout);
    signal?.removeEventListener('abort', abortRequest);
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new ApiError(
      typeof detail === 'string' ? detail : `Request failed (HTTP ${response.status}).`,
      response.status,
      data,
    );
  }
  return data;
}

function useCountUp(value, duration = 850) {
  const target = typeof value === 'number' && Number.isFinite(value) ? value : null;
  const previous = useRef(0);
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    if (target === null) return undefined;
    const from = previous.current;
    const start = performance.now();
    let frame;
    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

    if (reducedMotion) {
      setDisplay(target);
      previous.current = target;
      return undefined;
    }

    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - (1 - progress) ** 3;
      setDisplay(from + (target - from) * eased);
      if (progress < 1) frame = window.requestAnimationFrame(tick);
      else previous.current = target;
    };

    frame = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frame);
  }, [target, duration]);

  return target === null ? null : display;
}

function Icon({ name, size = 18 }) {
  const common = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true };
  const paths = {
    sparkles: <><path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3Z" /><path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z" /></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z" /><path d="m3 12 9 5 9-5" /><path d="m3 16 9 5 9-5" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    files: <><path d="M14 2H6a2 2 0 0 0-2 2v14" /><path d="M10 6h8a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2Z" /><path d="M12 11h4m-4 4h4" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.8 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.8-1l-1.7.7-1.4-2.4 1.4-1.1a7 7 0 0 1 0-2l-1.4-1.1 1.4-2.4 1.7.7a8 8 0 0 1 1.8-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.8 1l1.7-.7 1.4 2.4-1.4 1.1a7 7 0 0 1 0 2Z" transform="translate(-1 -1) scale(1.08)" /></>,
    copy: <><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    arrow: <><path d="M5 12h14" /><path d="m13 6 6 6-6 6" /></>,
    refresh: <><path d="M20 7v5h-5" /><path d="M4 17v-5h5" /><path d="M5.6 9a7 7 0 0 1 11.6-2L20 12M4 12l2.8 5a7 7 0 0 0 11.6-2" /></>,
    close: <><path d="m18 6-12 12M6 6l12 12" /></>,
  };
  return <svg {...common}>{paths[name] || paths.sparkles}</svg>;
}

function BrandLogo({ className = '' }) {
  const [unavailable, setUnavailable] = useState(false);
  return unavailable
    ? <span className={`${className} brand-logo-fallback`} aria-label="Eaglebytes">E</span>
    : <img className={className} src="/eaglebytes-logo-dark.png" alt="Eaglebytes" onError={() => setUnavailable(true)} />;
}

function ProductionWorkflow({ job }) {
  const [selectedNode, setSelectedNode] = useState('trigger');
  const failed = ['failed', 'hook_failed'].includes(job?.status);
  const failedStage = failed ? stageFromError(job?.error) : null;
  const activeStage = failed ? (failedStage || 'completed') : job?.current_stage;
  const activeIndex = PRODUCTION_WORKFLOW.findIndex(({ id }) => id === activeStage);

  useEffect(() => {
    setSelectedNode(activeStage || 'trigger');
  }, [job?.job_id, activeStage]);

  const selected = PRODUCTION_WORKFLOW.find(({ id }) => id === selectedNode) || PRODUCTION_WORKFLOW[0];
  return (
    <section className="panel workflow-panel" aria-labelledby="workflow-heading">
      <div className="section-heading">
        <div><p className="eyebrow">EAGLEBYTES VIDEO FACTORY</p><h2 id="workflow-heading">Production workflow</h2></div>
        <span className="pipeline-caption"><span className="tiny-live-dot" /> 9 connected stages</span>
      </div>
      <div className="workflow-canvas">
        <svg className="workflow-connectors" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
          {PRODUCTION_WORKFLOW.slice(0, -1).map((node, index) => {
            const start = 56 + index * 111;
            const active = Boolean(job) && (job.status === 'completed' || index < activeIndex);
            const flowing = Boolean(job) && !isProductionTerminal(job.status) && index === activeIndex;
            const path = `M ${start} 50 H ${start + 111}`;
            return (
              <g key={node.id}>
                <path className="workflow-track" d={path} />
                {active && <path className="workflow-complete-line" d={path} />}
                {flowing && <path className="workflow-flow-line" d={path} />}
              </g>
            );
          })}
        </svg>
        <div className="workflow-nodes">
          {PRODUCTION_WORKFLOW.map((node, index) => {
            const nodeIndex = index;
            const state = node.id === 'trigger' && job
              ? 'completed'
              : job?.status === 'completed'
                ? 'completed'
                : failed && node.id === (failedStage || 'completed')
                  ? 'error'
                  : activeIndex >= 0 && nodeIndex < activeIndex
                    ? 'completed'
                    : activeIndex >= 0 && nodeIndex === activeIndex
                      ? 'running'
                      : 'idle';
            return (
              <button
                type="button"
                key={node.id}
                className={`workflow-node workflow-${state} ${selectedNode === node.id ? 'is-selected' : ''}`}
                onClick={() => setSelectedNode(node.id)}
                aria-pressed={selectedNode === node.id}
              >
                <span className="workflow-node-index">{state === 'completed' ? <Icon name="check" size={12} /> : `0${index + 1}`}</span>
                <strong>{node.label}</strong>
                <small>{node.description}</small>
                {node.id === 'ffmpeg' && (
                  <span className="watermark-node-preview">
                    <BrandLogo className="watermark-node-logo" />
                    <span>{job?.script?.watermark_text || 'Eaglebytes'}</span>
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>
      <div className="workflow-selected-detail">
        <span className={`workflow-detail-dot ${job && selected.id === activeStage ? 'is-active' : ''}`} />
        <span><strong>{selected.label}</strong><small>{selected.description}</small></span>
        {job && <small className="workflow-job-context">Job #{job.job_id} · {job.current_stage || job.status}</small>}
      </div>
    </section>
  );
}

function Count({ value, prefix = '', suffix = '', decimals = 0 }) {
  const count = useCountUp(value);
  if (count === null) return <>{'—'}</>;
  return <>{prefix}{count.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}{suffix}</>;
}

function CopyButton({ value }) {
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');
  const timeout = useRef();

  useEffect(() => () => window.clearTimeout(timeout.current), []);

  async function copy(event) {
    event.preventDefault();
    event.stopPropagation();
    setError('');
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.clearTimeout(timeout.current);
      timeout.current = window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setError('Copy unavailable');
    }
  }

  return (
    <span className="copy-control">
      <button className="icon-button copy-button" type="button" onClick={copy} aria-label={copied ? 'Copied to clipboard' : 'Copy details'} title={copied ? 'Copied' : 'Copy details'}>
        {copied ? <Icon name="check" size={15} /> : <Icon name="copy" size={15} />}
      </button>
      {error && <span className="copy-error" role="status">{error}</span>}
    </span>
  );
}

function SettingsModal({ token, onClose, onSave }) {
  const [value, setValue] = useState(token);
  const [error, setError] = useState('');

  function submit(event) {
    event.preventDefault();
    try {
      if (value.trim()) window.localStorage.setItem(TOKEN_KEY, value.trim());
      else {
        window.localStorage.removeItem(TOKEN_KEY);
        window.localStorage.removeItem('token');
        window.sessionStorage.removeItem('token');
      }
      onSave(value.trim());
      onClose();
    } catch {
      onSave(value.trim());
      setError('Token is active for this session, but browser storage is unavailable.');
    }
  }

  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  return (
    <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="settings-modal" role="dialog" aria-modal="true" aria-labelledby="settings-title">
        <div className="modal-heading">
          <div className="modal-icon"><Icon name="settings" /></div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close settings"><Icon name="close" /></button>
        </div>
        <p className="eyebrow">WORKSPACE ACCESS</p>
        <h2 id="settings-title">Connect your command center</h2>
        <p className="modal-copy">Add your API access token to unlock live agent runs and private dashboard data.</p>
        <form onSubmit={submit}>
          <label className="field-label" htmlFor="access-token">API access token</label>
          <input id="access-token" className="text-input" type="password" autoComplete="current-password" placeholder="Paste your bearer token" value={value} onChange={(event) => setValue(event.target.value)} />
          {error && <p className="inline-error" role="alert">{error}</p>}
          <div className="modal-actions">
            {token && <button className="button button-quiet" type="button" onClick={() => setValue('')}>Clear token</button>}
            <button className="button button-primary" type="submit">{value.trim() ? 'Save & connect' : 'Continue in view mode'}</button>
          </div>
        </form>
        {DEMO_TOKEN && <p className="modal-footnote">A demo token is configured for this build. A saved token takes priority.</p>}
      </section>
    </div>
  );
}

function MetricUpdateModal({ job, token, onClose, onSave, onUnauthorized }) {
  const [values, setValues] = useState({
    views: String(job.views ?? 0),
    likes: String(job.likes ?? 0),
    shares: String(job.shares ?? 0),
    comments: String(job.comments ?? 0),
    estimated_earnings_usd: String(job.estimated_earnings_usd ?? 0),
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const fields = [
    ['views', 'Views'],
    ['likes', 'Likes'],
    ['shares', 'Shares'],
    ['comments', 'Comments'],
    ['estimated_earnings_usd', 'Estimated earnings (USD)'],
  ];

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const body = Object.fromEntries(fields.map(([key]) => [
        key,
        key === 'estimated_earnings_usd' ? Number(values[key]) : Number.parseInt(values[key], 10),
      ]));
      const response = await request(
        `/pipeline/auto-produce/${job.job_id}/metrics`,
        token,
        body,
        undefined,
        30000,
        'PATCH',
      );
      onSave(response.job);
      onClose();
    } catch (requestError) {
      if (requestError.status === 401) {
        onUnauthorized();
        return;
      }
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="settings-modal metrics-modal" role="dialog" aria-modal="true" aria-labelledby="metrics-title">
        <div className="modal-heading">
          <div className="modal-icon"><Icon name="layers" /></div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close metrics"><Icon name="close" /></button>
        </div>
        <p className="eyebrow">JOB #{job.job_id}</p>
        <h2 id="metrics-title">Sync verified results</h2>
        <p className="modal-copy">Enter values received from your publishing workflow or platform analytics. Nothing is estimated or populated automatically.</p>
        <form className="metrics-form" onSubmit={submit}>
          {fields.map(([key, label]) => (
            <label className="form-field" key={key}>
              <span className="field-label">{label}</span>
              <input
                className="text-input"
                type="number"
                min="0"
                step={key === 'estimated_earnings_usd' ? '0.01' : '1'}
                value={values[key]}
                onChange={(event) => setValues((current) => ({ ...current, [key]: event.target.value }))}
                required
              />
            </label>
          ))}
          {error && <p className="inline-error" role="alert">{error}</p>}
          <div className="modal-actions">
            <button className="button button-quiet" type="button" onClick={onClose}>Cancel</button>
            <button className="button button-primary" type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save metrics'}</button>
          </div>
        </form>
      </section>
    </div>
  );
}

function HealthPill({ status, onRefresh }) {
  const label = status === 'connected' ? 'Backend online' : status === 'offline' ? 'Backend offline' : 'Waking up';
  return (
    <button className={`health-pill health-${status}`} type="button" onClick={onRefresh} title="Check backend health">
      <span className="health-dot" />
      <span>{label}</span>
    </button>
  );
}

function AgentPipeline({ agent, onSelect, runs, runningAgent }) {
  const currentIndex = AGENTS.findIndex((entry) => entry.name === runningAgent);
  const latest = useMemo(() => {
    const byAgent = new Map();
    runs.forEach((run) => {
      if (!byAgent.has(run.agent_name)) byAgent.set(run.agent_name, run);
    });
    return byAgent;
  }, [runs]);

  function statusFor(name) {
    if (runningAgent === name) return 'running';
    const last = latest.get(name);
    if (last?.status === 'success') return 'completed';
    if (last?.status === 'error') return 'error';
    return 'idle';
  }

  return (
    <section className="panel pipeline-panel" aria-labelledby="pipeline-heading">
      <div className="section-heading">
        <div>
          <p className="eyebrow">YOUR CONTENT ENGINE</p>
          <h2 id="pipeline-heading">Agent workflow</h2>
        </div>
        <span className="pipeline-caption"><span className="tiny-live-dot" /> 4 agents · connected flow</span>
      </div>
      <div className="pipeline">
        <svg className="pipeline-lines" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
          {[250, 500, 750].map((x, index) => {
            const active = currentIndex >= 0 && (index === currentIndex || index === currentIndex - 1);
            return (
              <g key={x}>
                <path className="pipeline-track" d={`M ${x - 30} 50 H ${x + 30}`} />
                {active && <path className="pipeline-flow" d={`M ${x - 30} 50 H ${x + 30}`} />}
                {active && <circle className="pipeline-packet" r="3.5"><animateMotion dur="1.15s" repeatCount="indefinite" path={`M ${x - 30} 50 H ${x + 30}`} /></circle>}
              </g>
            );
          })}
        </svg>
        <div className="pipeline-nodes">
          {AGENTS.map((entry, index) => {
            const status = statusFor(entry.name);
            const selected = agent === entry.name;
            return (
              <button
                type="button"
                key={entry.name}
                className={`pipeline-node ${selected ? 'is-selected' : ''} ${status !== 'idle' ? `node-${status}` : ''}`}
                onClick={() => onSelect(entry.name)}
                aria-pressed={selected}
              >
                <span className="node-topline"><span className={`node-index ${status === 'completed' ? 'index-complete' : ''}`}>{status === 'completed' ? <Icon name="check" size={14} /> : `0${index + 1}`}</span><StatusBadge status={status} compact /></span>
                <span className="node-name">{entry.label}</span>
                <span className="node-description">{entry.description}</span>
                <span className="node-select">{selected ? 'Selected' : 'Select agent'} <Icon name="arrow" size={14} /></span>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}

function StatusBadge({ status, compact = false }) {
  const label = status === 'completed' ? 'Completed' : status === 'running' ? 'Running' : status === 'error' ? 'Error' : 'Idle';
  return (
    <span className={`status-badge status-${status} ${compact ? 'status-compact' : ''}`}>
      {status === 'running' ? <span className="status-spinner" /> : status === 'completed' ? <Icon name="check" size={12} /> : <span className="status-mark" />}
      <span>{label}</span>
    </span>
  );
}

function stageFromError(error) {
  if (typeof error !== 'string') return null;
  return PRODUCTION_STAGES
    .map(({ id }) => id)
    .filter((id) => id !== 'completed')
    .find((id) => error.toLowerCase().startsWith(`${id} `)) || null;
}

function ProductionStageTracker({ job }) {
  if (!job) return null;
  const failed = ['failed', 'hook_failed'].includes(job.status);
  const failedStage = failed ? stageFromError(job.error) : null;
  const activeStage = failed ? failedStage : job.current_stage;
  const activeIndex = PRODUCTION_STAGES.findIndex(({ id }) => id === activeStage);
  const finished = job.status === 'completed';

  return (
    <div className="production-tracker" aria-label="Production stages">
      <div className="production-stage-list">
        {PRODUCTION_STAGES.map((stage, index) => {
          const isFailed = failed && stage.id === failedStage;
          const state = finished || (activeIndex >= 0 && index < activeIndex)
            ? 'completed'
            : isFailed
              ? 'error'
              : !failed && index === activeIndex
                ? 'running'
                : 'idle';
          return (
            <div className={`production-stage stage-${state}`} key={stage.id}>
              <span className="production-stage-mark">{state === 'completed' ? <Icon name="check" size={11} /> : state === 'running' ? <span className="status-spinner" /> : <span />}</span>
              <span>{stage.label}</span>
            </div>
          );
        })}
      </div>
      <div className="production-stage-meta">
        <span>{job.current_stage === 'failed' ? 'Production failed' : `Current stage: ${job.current_stage || job.status}`}</span>
        <time>{job.stage_updated_at ? new Date(job.stage_updated_at).toLocaleTimeString() : ''}</time>
      </div>
    </div>
  );
}

function ProductionReadiness({ status, platform }) {
  if (!status) {
    return <div className="production-readiness readiness-loading" role="status">Loading production readiness…</div>;
  }

  const platformFlag = {
    'Instagram Reels': 'ENABLE_IG',
    'YouTube Shorts': 'ENABLE_YT',
    Facebook: 'ENABLE_FB',
  }[platform];
  const checks = [
    { label: 'Research', value: status.research_configured, detail: status.research_configured ? 'LLM ready' : 'Missing provider' },
    { label: 'TTS', value: status.tts_configured, detail: status.tts_provider === 'edge' ? 'Edge TTS' : status.tts_provider || 'Not configured' },
    { label: 'Visuals', value: status.visuals_configured, detail: status.visual_provider === 'unsplash' ? 'Unsplash' : status.visual_provider || 'Not configured' },
    { label: 'Storage', value: status.storage_configured, detail: status.cloudinary_configured ? 'Cloudinary' : status.legacy_upload_configured ? 'Legacy upload' : 'Not configured' },
    { label: 'FFmpeg', value: status.ffmpeg_configured, detail: status.ffmpeg_configured ? 'Available' : 'Missing' },
    { label: 'Webhook', value: status.webhook_configured, detail: status.webhook_configured ? 'Connected' : 'Not configured' },
    { label: 'Platform', value: Boolean(status.platform_flags?.[platformFlag]), detail: platform },
  ];
  const missing = Array.isArray(status.missing)
    ? status.missing.map((entry) => {
      const missingEnv = entry.options?.flatMap((option) => option.missing_env || []) || [];
      return missingEnv.length ? `${entry.component} (${missingEnv.join(', ')})` : entry.component;
    })
    : [];

  return (
    <div className="production-readiness">
      <div className="readiness-heading">
        <span>
          <strong>{status.production_configured && status.platform_flags?.[platformFlag] ? 'Production ready' : 'Production readiness'}</strong>
          <small>{missing.length ? `Missing: ${missing.join('; ')}` : 'Provider checks are passing'}</small>
        </span>
        <span className={`readiness-summary ${status.production_configured && status.platform_flags?.[platformFlag] ? 'is-ready' : ''}`}>
          <span />{status.production_configured && status.platform_flags?.[platformFlag] ? 'READY' : 'CHECK'}
        </span>
      </div>
      <div className="readiness-checks">
        {checks.map((check) => (
          <div className={`readiness-check ${check.value ? 'is-ready' : ''}`} key={check.label}>
            <span className="readiness-check-icon">{check.value ? <Icon name="check" size={11} /> : <span />}</span>
            <span><strong>{check.label}</strong><small>{check.detail}</small></span>
          </div>
        ))}
      </div>
    </div>
  );
}

function RecentProductionJob({ job, selected, onSelect }) {
  const failed = ['failed', 'hook_failed'].includes(job.status);
  return (
    <button className={`recent-production-job ${selected ? 'is-selected' : ''}`} type="button" onClick={onSelect}>
      <span className={`recent-job-mark ${job.status === 'completed' ? 'is-completed' : failed ? 'is-failed' : 'is-running'}`}>
        {job.status === 'completed' ? <Icon name="check" size={13} /> : failed ? <span /> : <span className="status-spinner" />}
      </span>
      <span className="recent-job-copy">
        <strong>{job.niche}</strong>
        <small>{job.platform} · {job.current_stage || job.status}</small>
      </span>
      <span className={`recent-job-status ${job.status === 'completed' ? 'is-completed' : failed ? 'is-failed' : 'is-running'}`}>{job.status.replace('_', ' ')}</span>
      <time>{job.created_at ? new Date(job.created_at).toLocaleString() : ''}</time>
    </button>
  );
}

function MetricCard({ label, value, prefix = '', suffix = '', decimals = 0, icon, tone, helper }) {
  return (
    <article className={`metric-card metric-${tone}`}>
      <div className="metric-top">
        <span className="metric-icon"><Icon name={icon} /></span>
        <span className="metric-live">LIVE</span>
      </div>
      <p className="metric-label">{label}</p>
      <p className="metric-value"><Count value={value} prefix={prefix} suffix={suffix} decimals={decimals} /></p>
      <p className="metric-helper">{helper}</p>
    </article>
  );
}

function RunCard({ run }) {
  const detail = JSON.stringify({ input: run.input_payload, output: run.output_result, error: run.error_message }, null, 2);
  return (
    <details className="history-card">
      <summary>
        <span className={`history-agent-icon history-${run.status}`}><Icon name={run.status === 'success' ? 'check' : run.status === 'running' ? 'clock' : 'sparkles'} size={16} /></span>
        <span className="history-primary"><strong>{AGENTS.find((entry) => entry.name === run.agent_name)?.label || run.agent_name}</strong><small>Run #{run.id} · {run.latency_ms == null ? '—' : `${run.latency_ms} ms`}</small></span>
        <StatusBadge status={run.status === 'success' ? 'completed' : run.status} />
        <time>{new Date(run.created_at).toLocaleString()}</time>
        <CopyButton value={detail} />
      </summary>
      <div className="history-preview">
        {run.error_message && <p className="inline-error">{run.error_message}</p>}
        <pre>{detail}</pre>
      </div>
    </details>
  );
}

function ContentCard({ item }) {
  const [showJson, setShowJson] = useState(false);
  const script = item.script_json || {};
  const detail = JSON.stringify({ platform: item.platform, status: item.status, script }, null, 2);
  return (
    <article className="content-card">
      <div className="content-card-heading">
        <div className="content-card-mark"><Icon name="files" /></div>
        <div className="content-card-title"><h3>{item.title}</h3><p>{item.platform} <span>·</span> #{item.id}</p></div>
        <span className={`content-status ${item.status === 'sent' ? 'is-sent' : ''}`}>{item.status === 'sent' ? 'Sent' : 'Draft'}</span>
        <CopyButton value={detail} />
      </div>
      {script.hook && <blockquote>{script.hook}</blockquote>}
      {Array.isArray(script.scenes) && script.scenes.length > 0 && (
        <div className="scene-strip">
          {script.scenes.slice(0, 3).map((scene, index) => (
            <div className="scene-chip" key={`${item.id}-scene-${index}`}><span>SCENE 0{index + 1}</span><p>{typeof scene === 'string' ? scene : scene?.visual || scene?.voiceover || 'Scene details'}</p></div>
          ))}
          {script.scenes.length > 3 && <span className="scene-more">+{script.scenes.length - 3} more</span>}
        </div>
      )}
      <div className="content-card-footer">
        <time>{new Date(item.created_at).toLocaleString()}</time>
        <button className="text-button" type="button" onClick={() => setShowJson((shown) => !shown)} aria-expanded={showJson}>
          {showJson ? 'Hide script' : 'View full script'} <Icon name="arrow" size={14} />
        </button>
      </div>
      {showJson && <pre className="script-json">{JSON.stringify(script, null, 2)}</pre>}
    </article>
  );
}

export default function App() {
  const [token, setToken] = useState(readToken);
  const [data, setData] = useState(EMPTY_DATA);
  const [viewMode, setViewMode] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [health, setHealth] = useState('waking');
  const [agent, setAgent] = useState('trend-research');
  const [topic, setTopic] = useState('');
  const [platform, setPlatform] = useState('Instagram Reels');
  const [productionPlatform, setProductionPlatform] = useState('Instagram Reels');
  const [language, setLanguage] = useState('');
  const [niche, setNiche] = useState('');
  const [dryRun, setDryRun] = useState(true);
  const [productionStatus, setProductionStatus] = useState(null);
  const [productionJobs, setProductionJobs] = useState([]);
  const [productionJob, setProductionJob] = useState(null);
  const [productionBusy, setProductionBusy] = useState(false);
  const [productionError, setProductionError] = useState('');
  const [productionMissing, setProductionMissing] = useState([]);
  const [pollVersion, setPollVersion] = useState(0);
  const [itemId, setItemId] = useState('');
  const [busy, setBusy] = useState(false);
  const [runningAgent, setRunningAgent] = useState('');
  const [runError, setRunError] = useState('');
  const [activeTab, setActiveTab] = useState('runs');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [metricsOpen, setMetricsOpen] = useState(false);

  const checkHealth = useCallback(async () => {
    if (!API) {
      setHealth('offline');
      return;
    }
    try {
      const response = await fetch(`${API}/health`);
      const status = await response.json().catch(() => null);
      setHealth(response.ok && status?.status === 'ok' ? 'connected' : 'waking');
    } catch {
      setHealth('offline');
    }
  }, []);

  const load = useCallback(async () => {
    try {
      const [agentResponse, stats, runs, items, readiness, recentProduction] = await Promise.all([
        request('/api/agents', token),
        request('/api/dashboard/stats', token),
        request('/api/runs', token),
        request('/api/content', token),
        request('/api/production-status', token),
        request('/pipeline/auto-produce?limit=25', token),
      ]);
      const agents = Array.isArray(agentResponse) ? agentResponse : agentResponse?.agents;
      if (!Array.isArray(agents)) throw new Error('The backend returned an invalid agent configuration.');
      setData({
        agents,
        platformFlags: Array.isArray(agentResponse) ? {} : agentResponse.platform_flags || {},
        stats,
        runs,
        items,
      });
      setProductionStatus(readiness);
      const recentJobs = Array.isArray(recentProduction?.jobs) ? recentProduction.jobs : [];
      setProductionJobs(recentJobs);
      const activeJob = recentJobs.find((entry) => !isProductionTerminal(entry.status));
      if (activeJob) {
        setProductionJob((current) => (
          !current || isProductionTerminal(current.status) || current.job_id === activeJob.job_id
            ? activeJob
            : current
        ));
        setProductionBusy(true);
      }
      setViewMode(false);
      setLoadError('');
    } catch (error) {
      if (error.status === 401) {
        setData(EMPTY_DATA);
        setProductionStatus(null);
        setProductionJobs([]);
        setProductionJob(null);
        setProductionBusy(false);
        setProductionError('');
        setViewMode(true);
        setLoadError('');
        return;
      }
      setLoadError(error.message);
    }
  }, [token]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    checkHealth();
    const interval = window.setInterval(checkHealth, 30000);
    return () => window.clearInterval(interval);
  }, [checkHealth]);

  const polledJobId = productionJob && !isProductionTerminal(productionJob.status)
    ? productionJob.job_id
    : null;

  useEffect(() => {
    if (!polledJobId) return undefined;
    const controller = new AbortController();
    let cancelled = false;
    let timer;
    let retryDelay = 1500;

    const wait = (milliseconds) => new Promise((resolve) => {
      timer = window.setTimeout(resolve, milliseconds);
    });

    async function poll() {
      while (!cancelled) {
        try {
          const response = await request(
            `/pipeline/auto-produce/${polledJobId}`,
            token,
            undefined,
            controller.signal,
            15000,
          );
          if (!response?.job) throw new Error('The backend returned an invalid production job.');
          const nextJob = response.job;
          setProductionJob(nextJob);
          setProductionJobs((current) => [
            nextJob,
            ...current.filter((entry) => entry.job_id !== nextJob.job_id),
          ].slice(0, 25));
          setProductionError('');
          if (isProductionTerminal(nextJob.status)) {
            setProductionBusy(false);
            await load();
            return;
          }
          retryDelay = 1500;
          await wait(retryDelay);
        } catch (error) {
          if (cancelled) return;
          if (error.status === 401) {
            setViewMode(true);
            setProductionStatus(null);
            setProductionJobs([]);
            setProductionJob(null);
            setProductionBusy(false);
            setProductionError('Your access token is missing or no longer valid. Reconnect in Settings.');
            return;
          }
          const transient = !error.status || [408, 429, 500, 502, 503, 504].includes(error.status);
          if (!transient) {
            setProductionBusy(false);
            setProductionError(error.message);
            return;
          }
          setProductionError(`Polling connection interrupted; retrying in ${Math.round(retryDelay / 1000)}s.`);
          await wait(retryDelay);
          retryDelay = Math.min(retryDelay * 2, 30000);
        }
      }
    }

    poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [polledJobId, pollVersion, token, load]);

  function saveToken(value) {
    setToken(value);
    setRunError('');
  }

  async function produce(event) {
    event.preventDefault();
    if (productionBusy || viewMode) return;
    setProductionBusy(true);
    setProductionJob(null);
    setProductionError('');
    setProductionMissing([]);
    const randomId = window.crypto?.randomUUID
      ? window.crypto.randomUUID().replace(/-/g, '')
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    const idempotencyKey = `${dryRun ? 'dry-run' : 'live'}-${randomId}`;

    try {
      const response = await request('/pipeline/auto-produce', token, {
        niche: niche.trim(),
        platform: productionPlatform,
        ...(language ? { language } : {}),
        dry_run: dryRun,
        idempotency_key: idempotencyKey,
      });
      if (!response?.job) throw new Error('The backend did not return a production job.');
      setProductionJob(response.job);
      setProductionJobs((current) => [
        response.job,
        ...current.filter((entry) => entry.job_id !== response.job.job_id),
      ].slice(0, 25));
      if (isProductionTerminal(response.job.status)) {
        setProductionBusy(false);
        await load();
      }
    } catch (error) {
      setProductionBusy(false);
      if (error.status === 401) {
        setViewMode(true);
        setProductionStatus(null);
        setProductionJobs([]);
        setProductionJob(null);
        setProductionError('Your access token is missing or no longer valid. Reconnect in Settings.');
      } else {
        setProductionError(error.message);
        setProductionMissing(Array.isArray(error.data?.missing) ? error.data.missing : []);
      }
    }
  }

  async function saveMetrics(updatedJob) {
    setProductionJob(updatedJob);
    setProductionJobs((current) => current.map((job) => (
      job.job_id === updatedJob.job_id ? updatedJob : job
    )));
    await load();
  }

  async function run(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setRunningAgent(agent);
    setRunError('');
    try {
      await request(`/api/agents/${agent}/run`, token, {
        topic,
        platform,
        content_item_id: NEEDS_ITEM.has(agent) ? Number(itemId) : null,
      });
      await load();
    } catch (error) {
      if (error.status === 401) {
        setData(EMPTY_DATA);
        setViewMode(true);
        setRunError('Your access token is missing or no longer valid. Connect in Settings to run agents.');
      } else {
        setRunError(error.message);
      }
      await load();
    } finally {
      setBusy(false);
      setRunningAgent('');
    }
  }

  const needsItem = NEEDS_ITEM.has(agent);
  const selectedConfig = data.agents.find((entry) => entry.name === agent);
  const configured = selectedConfig?.configured;
  const selectedItemExists = data.items.some((item) => String(item.id) === itemId);
  const hasInput = needsItem ? selectedItemExists : agent === 'optimization' || topic.trim().length > 0;
  const ready = Boolean(configured && !viewMode && hasInput && (!needsItem || itemId) && !busy);
  const productionPlatformFlag = {
    'Instagram Reels': 'ENABLE_IG',
    'YouTube Shorts': 'ENABLE_YT',
    Facebook: 'ENABLE_FB',
  }[productionPlatform];
  const productionReady = Boolean(
    productionStatus?.production_configured
    && productionStatus?.platform_flags?.[productionPlatformFlag],
  );
  const stats = data.stats;

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Command Center home">
          <BrandLogo className="brand-logo" />
          <span className="brand-copy"><strong>Eaglebytes</strong><small>VIDEO FACTORY</small></span>
        </a>
        <div className="topbar-right">
          <div className="environment-tag"><span className="environment-dot" /> PRODUCTION WORKSPACE</div>
          <HealthPill status={health} onRefresh={checkHealth} />
          <button className="settings-button" type="button" onClick={() => setSettingsOpen(true)}><Icon name="settings" size={16} /><span>Settings</span></button>
        </div>
      </header>

      <main className="dashboard">
        <section className="hero">
          <div>
            <p className="eyebrow hero-eyebrow"><span className="eyebrow-line" /> MULTI-AGENT AI AUTOMATION</p>
            <h1>Your ideas,<br className="mobile-break" /> <span>in motion.</span></h1>
            <p className="hero-copy">One intelligent pipeline from early signal to publish-ready content.</p>
          </div>
          <div className="hero-status"><span className="hero-orbit"><Icon name="sparkles" size={21} /></span><span><strong>Creative operations</strong><small>4 agents standing by</small></span></div>
        </section>

        {viewMode && (
          <aside className="view-banner" role="status">
            <span className="view-banner-icon"><Icon name="layers" size={16} /></span>
            <span><strong>Demo / View Mode</strong><small>Connect with an API token to access live runs and workspace data.</small></span>
            <button className="view-unlock" type="button" onClick={() => setSettingsOpen(true)}>Unlock live runs <Icon name="arrow" size={15} /></button>
          </aside>
        )}
        {loadError && (
          <aside className="notice-banner" role="alert"><span>{loadError}</span><button className="text-button" type="button" onClick={() => { load(); checkHealth(); }}>Try again <Icon name="refresh" size={14} /></button></aside>
        )}

        <ProductionWorkflow job={productionJob} />

        <section className="panel production-panel" aria-labelledby="production-heading">
          <div className="section-heading production-heading">
            <div>
              <p className="eyebrow">AUTONOMOUS VIDEO FACTORY</p>
              <h2 id="production-heading">Produce a branded short</h2>
            </div>
            <span className={`production-mode ${dryRun ? 'mode-dry-run' : 'mode-live'}`}>
              <span />{dryRun ? 'SAFE DRY RUN' : 'LIVE PUBLISH'}
            </span>
          </div>

          <ProductionReadiness status={productionStatus} platform={productionPlatform} />

          <form className="production-form" onSubmit={produce}>
            <label className="form-field production-niche">
              <span className="field-label">Niche or topic <span className="required-mark">*</span></span>
              <textarea
                className="text-input topic-input"
                value={niche}
                onChange={(event) => setNiche(event.target.value)}
                maxLength={1000}
                rows={2}
                placeholder="e.g. beginner home gardening"
                required
              />
              <span className="character-count">{niche.length}/1000</span>
            </label>
            <label className="form-field production-platform">
              <span className="field-label">Target platform</span>
              <select className="text-input" value={productionPlatform} onChange={(event) => setProductionPlatform(event.target.value)}>
                {PRODUCTION_PLATFORMS.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </label>
            <label className="form-field production-language">
              <span className="field-label">Voiceover language</span>
              <select className="text-input" value={language} onChange={(event) => setLanguage(event.target.value)}>
                <option value="">Default ({productionStatus?.tts_default_language || 'en-US'})</option>
                {PRODUCTION_LANGUAGES.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </label>
            <div className="watermark-preview" aria-label="Watermark preview">
              <span className="field-label">Burned-in watermark</span>
              <span className="watermark-preview-card"><BrandLogo className="watermark-preview-logo" /><span>{productionStatus?.watermark_text || 'Eaglebytes'}</span><small>{productionStatus?.watermark_position || 'top-right'} · {Math.round(Number(productionStatus?.watermark_opacity || 0.8) * 100)}%</small></span>
            </div>
            <label className="dry-run-toggle">
              <input type="checkbox" checked={dryRun} onChange={(event) => setDryRun(event.target.checked)} />
              <span className="toggle-track"><span /></span>
              <span><strong>Dry Run</strong><small>Default safe mode · no external publish</small></span>
            </label>
            <div className="production-submit">
              {!dryRun && !productionReady && (
                <p className="production-live-note">Live mode requires every provider and the selected platform to be ready.</p>
              )}
              <button
                className="run-button production-button"
                type="submit"
                disabled={productionBusy || viewMode || !niche.trim() || (!dryRun && !productionReady)}
              >
                {productionBusy ? <><span className="button-spinner" /> Producing</> : <>Start {dryRun ? 'dry run' : 'live production'} <Icon name="arrow" size={17} /></>}
              </button>
            </div>
          </form>

          {(productionJob || productionError) && (
            <section className="production-result" aria-live="polite">
              <div className="section-heading production-result-heading">
                <div>
                  <p className="eyebrow">LATEST JOB</p>
                  <h3>{productionJob ? `Job #${productionJob.job_id}` : 'Production request'}</h3>
                </div>
                {productionJob && (
                  <span className={`recent-job-status ${productionJob.status === 'completed' ? 'is-completed' : ['failed', 'hook_failed'].includes(productionJob.status) ? 'is-failed' : 'is-running'}`}>
                    {productionJob.status.replace('_', ' ')}
                  </span>
                )}
              </div>
              {productionJob && <ProductionStageTracker job={productionJob} />}
              {productionJob?.pipeline_run_id && (
                <p className="production-run-id">Pipeline run <strong>#{productionJob.pipeline_run_id}</strong></p>
              )}
              {productionJob?.status === 'completed' && (
                <button className="button button-quiet metrics-edit-button" type="button" onClick={() => setMetricsOpen(true)}>
                  Update verified metrics
                </button>
              )}
              {productionJob?.status === 'completed' && productionJob.media_url && (
                <div className="production-media">
                  {productionJob.media_url.includes('.invalid/') ? (
                    <p className="production-placeholder">Dry-run media placeholder; no video was rendered or uploaded.</p>
                  ) : (
                    <video controls preload="metadata" src={productionJob.media_url}>
                      <a href={productionJob.media_url} target="_blank" rel="noreferrer">Open generated video</a>
                    </video>
                  )}
                  <a className="text-button" href={productionJob.media_url} target="_blank" rel="noreferrer">Open media URL <Icon name="arrow" size={14} /></a>
                </div>
              )}
              {(productionJob?.error || productionError) && (
                <div className="production-error" role="alert">
                  <strong>
                    {productionJob?.error
                      ? `Failed at ${stageFromError(productionJob.error) || 'production'}`
                      : 'Production error'}
                  </strong>
                  <span>{productionJob?.error || productionError}</span>
                </div>
              )}
              {productionMissing.length > 0 && (
                <div className="production-missing">
                  <strong>Preflight details</strong>
                  {productionMissing.map((entry) => (
                    <p key={entry.component}>
                      {entry.component}: {entry.options?.flatMap((option) => option.missing_env || []).join(', ') || 'configuration required'}
                    </p>
                  ))}
                </div>
              )}
              {productionError && productionJob && !isProductionTerminal(productionJob.status) && (
                <button className="text-button production-retry" type="button" onClick={() => { setProductionError(''); setPollVersion((version) => version + 1); }}>
                  Retry job polling <Icon name="refresh" size={14} />
                </button>
              )}
            </section>
          )}

          <div className="recent-production">
            <div className="recent-production-heading">
              <strong>Recent production jobs</strong>
              <button className="text-button" type="button" onClick={() => load()}>Refresh <Icon name="refresh" size={13} /></button>
            </div>
            {productionJobs.length ? (
              <div className="recent-production-list">
                {productionJobs.slice(0, 8).map((job) => (
                  <RecentProductionJob
                    key={job.job_id}
                    job={job}
                    selected={productionJob?.job_id === job.job_id}
                    onSelect={() => {
                      setProductionJob(job);
                      setProductionBusy(!isProductionTerminal(job.status));
                      setProductionError('');
                      setProductionMissing([]);
                    }}
                  />
                ))}
              </div>
            ) : (
              <p className="recent-production-empty">{viewMode ? 'Connect your workspace to view recent jobs.' : 'No production jobs yet. Dry Run is the safe default.'}</p>
            )}
          </div>
        </section>

        <section className="metrics-grid" aria-label="Workspace metrics">
          <MetricCard label="Jobs" value={stats.jobs} icon="layers" tone="violet" helper="Persisted production runs" />
          <MetricCard label="Published" value={stats.published} icon="check" tone="emerald" helper="Confirmed platform posts" />
          <MetricCard label="Views" value={stats.views} icon="sparkles" tone="cyan" helper="Synced platform total" />
          <MetricCard label="Likes" value={stats.likes} icon="check" tone="emerald" helper="Synced platform total" />
          <MetricCard label="Shares" value={stats.shares} icon="arrow" tone="violet" helper="Synced platform total" />
          <MetricCard label="Est. Earnings" value={stats.estimated_earnings_usd} prefix="$" decimals={2} icon="clock" tone="amber" helper="Reported USD total" />
        </section>
        <p className="metrics-sync-note">Views, likes, shares, comments, and earnings sync via your publishing webhook or authenticated metrics PATCH. No values are invented.</p>

        <AgentPipeline agent={agent} onSelect={(next) => { setAgent(next); setRunError(''); }} runs={data.runs} runningAgent={runningAgent} />

        <section className="panel runner-panel" aria-labelledby="runner-heading">
          <div className="section-heading runner-heading">
            <div><p className="eyebrow">TAKE THE NEXT STEP</p><h2 id="runner-heading">Run an agent</h2></div>
            <span className="runner-step"><span>01</span> / 01</span>
          </div>
          <div className="runner-agent-list" role="group" aria-label="Select an agent">
            {AGENTS.map((entry) => (
              <button key={entry.name} className={`agent-pill ${agent === entry.name ? 'active' : ''}`} type="button" onClick={() => { setAgent(entry.name); setRunError(''); }} aria-pressed={agent === entry.name}>
                <span className="agent-pill-dot" />{entry.short}
              </button>
            ))}
          </div>
          <div className="runner-context">
            <span className="context-icon"><Icon name="sparkles" size={17} /></span>
            <span><strong>{AGENTS.find((entry) => entry.name === agent)?.label}</strong><small>{AGENTS.find((entry) => entry.name === agent)?.description}</small></span>
          </div>
          <form onSubmit={run}>
            <div className="runner-fields">
              {needsItem ? (
                <label className="form-field field-item">
                  <span className="field-label">Content item <span className="required-mark">*</span></span>
                  <select className="text-input" value={itemId} onChange={(event) => setItemId(event.target.value)} required>
                    <option value="">{data.items.length ? 'Select a saved content item' : 'Create a script before continuing'}</option>
                    {data.items.map((item) => <option key={item.id} value={item.id}>#{item.id} · {item.title}</option>)}
                  </select>
                </label>
              ) : (
                <label className="form-field">
                  <span className="field-label">Platform</span>
                  <input className="text-input" list="platform-options" value={platform} onChange={(event) => setPlatform(event.target.value)} maxLength={40} required />
                  <datalist id="platform-options">{PLATFORMS.map((value) => <option key={value} value={value} />)}</datalist>
                </label>
              )}
              {agent !== 'n8n-publish' && (
                <label className="form-field topic-field">
                  <span className="field-label">{agent === 'optimization' ? 'Optimization goal' : 'What are we creating about?'}{agent !== 'optimization' && <span className="required-mark"> *</span>}</span>
                  <textarea className="text-input topic-input" value={topic} onChange={(event) => setTopic(event.target.value)} maxLength={1000} rows={3} placeholder={agent === 'optimization' ? 'e.g. Build a stronger opening and improve audience retention' : 'Share a topic, idea, or point of view…'} required={agent !== 'optimization'} />
                  <span className="character-count">{topic.length}/1000</span>
                </label>
              )}
              {needsItem && agent === 'optimization' && (
                <label className="form-field field-platform">
                  <span className="field-label">Goal platform</span>
                  <span className="platform-note">{data.items.find((item) => String(item.id) === itemId)?.platform || 'Uses the selected item platform'}</span>
                </label>
              )}
            </div>
            {runError && <p className="run-error" role="alert"><span className="error-dot" />{runError}</p>}
            {!viewMode && !configured && <p className="configuration-note">This agent is not configured on the backend yet.</p>}
            {viewMode && <p className="configuration-note">Connect a token to enable live execution. Your dashboard stays available in view mode.</p>}
            <div className="runner-footer">
              <span className="execution-note"><span className="execution-dot" /> Results are logged to your run history</span>
              <button className="run-button" type="submit" disabled={!ready}>
                {busy ? <><span className="button-spinner" /> Running agent</> : <>Run {AGENTS.find((entry) => entry.name === agent)?.short} <Icon name="arrow" size={17} /></>}
              </button>
            </div>
          </form>
        </section>

        <section className="panel history-panel" aria-labelledby="history-heading">
          <div className="section-heading history-heading">
            <div><p className="eyebrow">YOUR WORKSPACE</p><h2 id="history-heading">Activity</h2></div>
            <div className="tab-list" role="tablist" aria-label="Workspace activity">
              <button className={`tab-button ${activeTab === 'runs' ? 'active' : ''}`} type="button" role="tab" aria-selected={activeTab === 'runs'} onClick={() => setActiveTab('runs')}>Recent runs <span className="tab-count">{data.runs.length}</span></button>
              <button className={`tab-button ${activeTab === 'content' ? 'active' : ''}`} type="button" role="tab" aria-selected={activeTab === 'content'} onClick={() => setActiveTab('content')}>Generated content <span className="tab-count">{data.items.length}</span></button>
            </div>
          </div>
          <div className="activity-list" role="tabpanel">
            {activeTab === 'runs' && (data.runs.length ? data.runs.map((runItem) => <RunCard key={runItem.id} run={runItem} />) : (
              <EmptyState icon="clock" title={viewMode ? 'Connect to view run history' : 'No runs yet'} detail={viewMode ? 'Your run history appears here after connecting your workspace.' : 'Run an agent to see its status, timing, and output appear here.'} />
            ))}
            {activeTab === 'content' && (data.items.length ? data.items.map((item) => <ContentCard key={item.id} item={item} />) : (
              <EmptyState icon="files" title={viewMode ? 'Connect to view saved content' : 'Your content starts here'} detail={viewMode ? 'Generated scripts and delivery status are available after connecting.' : 'Generate your first script and it will be saved here automatically.'} />
            ))}
          </div>
          <div className="activity-footer"><span>Showing latest {activeTab === 'runs' ? 'agent activity' : 'content items'}</span><button className="icon-button refresh-button" type="button" onClick={() => { load(); checkHealth(); }} aria-label="Refresh dashboard" title="Refresh dashboard"><Icon name="refresh" size={16} /></button></div>
        </section>

        <footer className="dashboard-footer"><span><BrandLogo className="footer-logo" /> Eaglebytes Faceless Video Factory</span><span>Built for ideas that move.</span></footer>
      </main>
      {settingsOpen && <SettingsModal token={token} onClose={() => setSettingsOpen(false)} onSave={saveToken} />}
      {metricsOpen && productionJob && <MetricUpdateModal
        job={productionJob}
        token={token}
        onClose={() => setMetricsOpen(false)}
        onSave={saveMetrics}
        onUnauthorized={() => { setMetricsOpen(false); setViewMode(true); setProductionError('Reconnect your access token to update metrics.'); }}
      />}
    </div>
  );
}

function EmptyState({ icon, title, detail }) {
  return (
    <div className="empty-state">
      <span className="empty-icon"><Icon name={icon} size={20} /></span>
      <strong>{title}</strong>
      <p>{detail}</p>
    </div>
  );
}
