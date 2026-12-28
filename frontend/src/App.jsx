import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

const API = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '')).replace(/\/+$/, '');
const DEMO_TOKEN = import.meta.env.VITE_DEMO_TOKEN || '';
const TOKEN_KEY = 'api_access_token';
const PRODUCTION_PLATFORMS = ['Instagram Reels', 'YouTube Shorts', 'Facebook', 'LinkedIn'];
const CONTENT_GENRES = [
  ['auto', 'Auto (best fit)'], ['cinematic_story', 'Cinematic Story'], ['documentary', 'Documentary'],
  ['tech_business', 'Tech & Business'], ['history_mystery', 'History & Mystery'],
  ['horror_thriller', 'Horror & Thriller'], ['cartoon_kids', 'Cartoon for Kids'],
  ['mythology_spiritual', 'Mythology & Spiritual'], ['brand_ad', 'Brand Ad'], ['custom', 'Custom'],
];
const VISUAL_STYLES = [
  ['real_cinematic', 'Real Cinematic'], ['3d_animated', '3D Animated'],
  ['2d_cartoon', '2D Cartoon'], ['motion_graphic', 'Motion Graphic'],
  ['anime', 'Anime'], ['mythic', 'Mythic'], ['sci_fi', 'Sci-Fi'],
  ['noir', 'Noir'], ['documentary', 'Documentary'],
];
const ANIMATION_MODES = [
  ['auto', 'Auto'], ['generative', 'Generative (Runway)'], ['stock', 'Stock (Coverr)'],
];
const PRODUCTION_STAGES = [
  { id: 'researching', label: 'Research', stages: ['researching'], icon: 'search' },
  { id: 'scripting', label: 'Script', stages: ['scripting'], icon: 'script' },
  { id: 'tts', label: 'Voice (TTS)', stages: ['tts'], icon: 'voice' },
  { id: 'visuals', label: 'Motion Visuals', stages: ['visuals'], icon: 'visuals' },
  { id: 'ffmpeg', label: 'Render & Watermark', stages: ['ffmpeg', 'simulating_media'], icon: 'render' },
  { id: 'publish', label: 'Publish & Track', stages: ['upload', 'webhook', 'completed'], icon: 'publish' },
];
const PRODUCTION_STAGE_IDS = ['researching', 'scripting', 'tts', 'visuals', 'ffmpeg', 'upload', 'webhook', 'completed'];
const PRODUCTION_WORKFLOW = [
  { ...PRODUCTION_STAGES[0], description: 'Research a clear angle and audience hook.' },
  { ...PRODUCTION_STAGES[1], description: 'Shape the idea into a concise, high-retention script.' },
  { ...PRODUCTION_STAGES[2], description: 'Create a natural neural voiceover in your chosen language.' },
  { ...PRODUCTION_STAGES[3], description: 'Gather portrait visuals matched to each scene.' },
  { ...PRODUCTION_STAGES[4], description: 'Render a vertical short with the Eaglebytes brand.' },
  { ...PRODUCTION_STAGES[5], description: 'Publish in live mode and sync verified results.' },
];
const AGENT_PIPELINE_NODES = [
  {
    id: 'brief', title: 'New Video Brief', description: 'Niche · Platform · Language · Shape the brief before research starts.',
    x: 450, y: 25, width: 300, height: 96, icon: 'sparkles', tone: 'trigger', tier: 'brief',
  },
  {
    id: 'trend_scout', title: 'Trend Scout', description: 'Find 3–5 timely angles suited to this niche and platform.',
    x: 50, y: 177, width: 340, height: 104, icon: 'search', tone: 'purple', tier: 'research',
  },
  {
    id: 'competitor_analyzer', title: 'Competitor Analyzer', description: 'Identify strong hook patterns and filter out tired clichés.',
    x: 430, y: 177, width: 340, height: 104, icon: 'chart', tone: 'purple', tier: 'research',
  },
  {
    id: 'topic_ranker', title: 'Topic Ranker', description: 'Choose one promising topic and summarize its angle.',
    x: 810, y: 177, width: 340, height: 104, icon: 'layers', tone: 'purple', tier: 'research',
  },
  {
    id: 'hook_writer', title: 'Hook Writer', description: 'Draft three concise opening hooks built around a curiosity loop.',
    x: 50, y: 337, width: 340, height: 104, icon: 'sparkles', tone: 'amber', tier: 'script',
  },
  {
    id: 'script_architect', title: 'Script Architect', description: 'Build the narration, scene beats, and a clear audience CTA.',
    x: 430, y: 337, width: 340, height: 104, icon: 'script', tone: 'indigo', tier: 'script',
  },
  {
    id: 'retention_optimizer', title: 'Retention Optimizer', description: 'Score hooks, retry weak drafts, and package SEO metadata.',
    x: 810, y: 337, width: 340, height: 104, icon: 'chart', tone: 'indigo', tier: 'script',
  },
  {
    id: 'voiceover_producer', title: 'Voiceover Producer', description: 'Generate the selected language voiceover with neural TTS.',
    x: 58, y: 497, width: 220, height: 120, icon: 'voice', tone: 'cyan', tier: 'production', lane: 'Audio Lane',
  },
  {
    id: 'caption_sync', title: 'Caption Sync', description: 'Time short, readable caption chunks to the scene pacing.',
    x: 323, y: 497, width: 220, height: 120, icon: 'script', tone: 'emerald', tier: 'production', lane: 'Audio Lane',
  },
  {
    id: 'scene_director', title: 'Scene Director', description: 'Source portrait visuals that match each scripted scene.',
    x: 657, y: 497, width: 220, height: 120, icon: 'visuals', tone: 'cyan', tier: 'production', lane: 'Visual Lane',
  },
  {
    id: 'brand_compositor', title: 'Render & Eaglebytes Watermark', description: 'Assemble the vertical short and apply one Eaglebytes brand mark.',
    x: 922, y: 497, width: 220, height: 120, icon: 'render', tone: 'emerald', tier: 'production', lane: 'Visual Lane',
  },
  {
    id: 'publish_dispatcher', title: 'Publish Dispatcher', description: 'Send eligible live jobs to the configured publishing webhook.',
    x: 300, y: 673, width: 260, height: 105, icon: 'publish', tone: 'green', tier: 'completion',
  },
  {
    id: 'analytics_tracker', title: 'Analytics & Earnings Tracker', description: 'Show verified metrics only; sync results via webhook or metrics update.',
    x: 640, y: 673, width: 260, height: 105, icon: 'chart', tone: 'green', tier: 'completion',
  },
];
const AGENT_PIPELINE_NODE_BY_ID = Object.fromEntries(
  AGENT_PIPELINE_NODES.map((node) => [node.id, node]),
);
const AGENT_PIPELINE_EDGES = [
  ...['trend_scout', 'competitor_analyzer', 'topic_ranker'].map((to) => ({ from: 'brief', to })),
  { from: 'trend_scout', to: 'hook_writer' },
  { from: 'competitor_analyzer', to: 'script_architect' },
  { from: 'topic_ranker', to: 'retention_optimizer' },
  { from: 'hook_writer', to: 'voiceover_producer' },
  { from: 'script_architect', to: 'caption_sync', pulseLane: 'audio' },
  { from: 'script_architect', to: 'scene_director', pulseLane: 'visual' },
  { from: 'retention_optimizer', to: 'brand_compositor' },
  { from: 'voiceover_producer', to: 'caption_sync', horizontal: true, pulseLane: 'audio' },
  { from: 'scene_director', to: 'brand_compositor', horizontal: true, pulseLane: 'visual' },
  { from: 'caption_sync', to: 'publish_dispatcher' },
  { from: 'brand_compositor', to: 'publish_dispatcher' },
  { from: 'publish_dispatcher', to: 'analytics_tracker', horizontal: true },
];
const PRODUCTION_LANGUAGES = ['en-US', 'hi-IN', 'bn-IN', 'es-ES', 'fr-FR', 'pt-BR'];
const isProductionTerminal = (status) => ['completed', 'failed', 'hook_failed'].includes(status);
const EMPTY_STATS = {
  jobs: 0, published: 0, views: 0, likes: 0, shares: 0, estimated_earnings_usd: 0,
};
const SHOWCASE_MEDIA_URL = /^https:\/\//i.test(import.meta.env.VITE_SHOWCASE_MEDIA_URL || '')
  ? import.meta.env.VITE_SHOWCASE_MEDIA_URL
  : null;
const SHOWCASE_JOB = {
  job_id: 'sample',
  niche: 'Small-space herb gardening',
  selected_topic: 'Harvest basil to encourage another round of growth',
  platform: 'YouTube Shorts',
  language: 'en-US',
  dry_run: true,
  status: 'completed',
  current_stage: 'completed',
  hook_score: 86,
  media_url: SHOWCASE_MEDIA_URL,
  is_showcase: true,
  script: {
    title: 'Harvest Basil for More Growth',
    hook: 'Want your basil plant to grow back fuller?',
    voiceover: 'A small change to how you harvest basil can encourage fresh growth. Find a leaf pair and cut just above it. New stems can grow from that point. Use clean scissors, leave plenty of healthy leaves, and watch the plant over the next few days. Save this simple gardening guide and share what you are growing.',
    description: 'An illustrative short-form gardening script showing a simple basil harvesting technique.',
    hashtags: ['#gardening', '#basil', '#smallspaces'],
    pinned_comment: 'What herbs are you growing this season?',
    scenes: [
      { visual: 'Close-up of a healthy basil plant in a small pot', voiceover: 'A small change to how you harvest basil can encourage fresh growth.' },
      { visual: 'Hands trimming basil just above a pair of leaves', voiceover: 'Find a leaf pair and cut just above it. New stems can grow from that point.' },
    ],
  },
  result: {
    hook_score: 86,
    agent_trace: AGENT_PIPELINE_NODES
      .filter((node) => node.id !== 'brief')
      .map((node) => ({
        agent_id: node.id,
        role: node.id,
        status: node.id === 'analytics_tracker' ? 'idle' : 'done',
        latency_ms: null,
        detail: node.id === 'analytics_tracker'
          ? 'No sample analytics are included.'
          : 'Illustrative showcase trace; not a live execution.',
      })),
  },
};
const STACK_REFERENCES = [
  ['FastAPI', 'https://fastapi.tiangolo.com/'],
  ['Multi-Agent AI', 'https://ai.google.dev/gemini-api/docs'],
  ['FFmpeg', 'https://ffmpeg.org/documentation.html'],
  ['Cloudinary', 'https://cloudinary.com/documentation'],
  ['Activepieces', 'https://www.activepieces.com/docs'],
  ['YouTube API v3', 'https://developers.google.com/youtube/v3'],
  ['Vercel', 'https://vercel.com/docs'],
];
const STUDIO_NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: 'grid' },
  { id: 'automation', label: 'Automation', icon: 'sparkles' },
  { id: 'planner', label: 'Schedule Planner', icon: 'clock' },
  { id: 'agents', label: 'AI Agents', icon: 'users' },
  { id: 'integrations', label: 'Integrations', icon: 'plug' },
  { id: 'settings', label: 'Settings', icon: 'settings' },
];
const SOCIAL_PLATFORMS = [
  { id: 'youtube', label: 'YouTube Shorts', mark: 'YT' },
  { id: 'instagram', label: 'Instagram Reels', mark: 'IG' },
  { id: 'facebook', label: 'Facebook', mark: 'FB' },
  { id: 'linkedin', label: 'LinkedIn', mark: 'in' },
];
const STUDIO_DOCK_ITEMS = [
  { label: 'Dashboard', view: 'dashboard', icon: 'grid' },
  { label: 'Automation', view: 'automation', icon: 'sparkles' },
  { label: 'Planner', view: 'planner', icon: 'clock' },
  { label: 'AI Agents', view: 'agents', icon: 'users' },
  { label: 'Integrations', view: 'integrations', icon: 'plug' },
];

function dateInTimeZone(timeZone) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return `${values.year}-${values.month}-${values.day}`;
}

function addISODateDays(value, days) {
  const result = new Date(`${value}T00:00:00.000Z`);
  result.setUTCDate(result.getUTCDate() + days);
  return result.toISOString().slice(0, 10);
}

const PLANNER_WEEKDAYS = [
  ['mon', 'Mon'], ['tue', 'Tue'], ['wed', 'Wed'], ['thu', 'Thu'],
  ['fri', 'Fri'], ['sat', 'Sat'], ['sun', 'Sun'],
];
const ALL_PLANNER_WEEKDAYS = PLANNER_WEEKDAYS.map(([slug]) => slug);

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
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.5 4.5" /></>,
    script: <><path d="M6 3.5h8l4 4V20a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1Z" /><path d="M14 3.5v4h4M8 12h8m-8 4h8" /></>,
    voice: <><rect x="9" y="3" width="6" height="12" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3m-4 0h8" /></>,
    visuals: <><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="8.5" cy="9" r="1.5" /><path d="m21 15-5-5L5 20" /></>,
    render: <><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z" /><path d="m4 7.5 8 4.5 8-4.5m-8 4.5V21" /></>,
    publish: <><path d="M7 17 17 7M8 7h9v9" /><path d="M20 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h6" /></>,
    play: <path d="m8 5 12 7-12 7V5Z" />,
    chart: <><path d="M4 19V5m0 14h17" /><path d="m7 15 4-4 3 2 6-7" /></>,
    files: <><path d="M14 2H6a2 2 0 0 0-2 2v14" /><path d="M10 6h8a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2Z" /><path d="M12 11h4m-4 4h4" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.8 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.8-1l-1.7.7-1.4-2.4 1.4-1.1a7 7 0 0 1 0-2l-1.4-1.1 1.4-2.4 1.7.7a8 8 0 0 1 1.8-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.8 1l1.7-.7 1.4 2.4-1.4 1.1a7 7 0 0 1 0 2Z" transform="translate(-1 -1) scale(1.08)" /></>,
    copy: <><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    arrow: <><path d="M5 12h14" /><path d="m13 6 6 6-6 6" /></>,
    refresh: <><path d="M20 7v5h-5" /><path d="M4 17v-5h5" /><path d="M5.6 9a7 7 0 0 1 11.6-2L20 12M4 12l2.8 5a7 7 0 0 0 11.6-2" /></>,
    close: <><path d="m18 6-12 12M6 6l12 12" /></>,
    grid: <><rect x="3" y="3" width="8" height="8" rx="1.5" /><rect x="13" y="3" width="8" height="5" rx="1.5" /><rect x="13" y="10" width="8" height="11" rx="1.5" /><rect x="3" y="13" width="8" height="8" rx="1.5" /></>,
    workflow: <><circle cx="5" cy="6" r="2" /><circle cx="19" cy="6" r="2" /><circle cx="12" cy="18" r="2" /><path d="M7 6h5a4 4 0 0 1 4 4v1m2-3v3a4 4 0 0 1-4 4h-2" /></>,
    users: <><path d="M16 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2" /><circle cx="9.5" cy="7" r="4" /><path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" /></>,
    activity: <><path d="M3 12h4l3-8 4 16 3-8h4" /></>,
    plug: <><path d="M8 3v4m8-4v4M6 7h12v4a6 6 0 0 1-6 6v4m0-4a6 6 0 0 1-6-6V7Z" /></>,
    panel: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16m6-11 2 2-2 2" /></>,
    plus: <><path d="M12 5v14m-7-7h14" /></>,
  };
  return <svg {...common}>{paths[name] || paths.sparkles}</svg>;
}

function BrandLogo({ className = '' }) {
  return (
    <svg className={className} viewBox="0 0 32 32" role="img" aria-label="Eaglebytes">
      <path d="M2.5 6h10.2l7.2 6.1-3.8 3.7-5.8-4.6H5.7L2.5 6Z" fill="#fff" />
      <path d="M29.5 6H19.3l-7.2 6.1 3.8 3.7 5.8-4.6h4.6L29.5 6Z" fill="#F97316" />
      <path d="m9.2 16.4 6.8 1.7 6.8-1.7L16 26l-6.8-9.6Z" fill="#fff" />
      <path d="m12.2 20.6 3.8 5.4 3.8-5.4-3.8 1-3.8-1Z" fill="#F97316" />
    </svg>
  );
}

function ProductionWorkflow({ job }) {
  const [selectedNode, setSelectedNode] = useState('brief');
  const [reducedMotion, setReducedMotion] = useState(
    () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches || false,
  );
  const agentTrace = Array.isArray(job?.result?.agent_trace) ? job.result.agent_trace : [];
  const traceById = Object.fromEntries(agentTrace.map((entry) => [entry.agent_id, entry]));
  const research = job?.result?.research || {};
  const researchOutputs = {
    trend_scout: research.trending_angles,
    competitor_analyzer: research.competitor_analysis,
    topic_ranker: {
      selected_topic: job?.selected_topic || research.selected_topic,
      angle_summary: job?.angle_summary || research.angle_summary,
    },
  };
  const stateFor = (node) => {
    if (node.id === 'brief') return job ? 'done' : 'idle';
    const rawStatus = traceById[node.id]?.status;
    if (rawStatus === 'running') return 'running';
    if (rawStatus === 'completed' || rawStatus === 'done') return 'done';
    if (rawStatus === 'failed') return 'failed';
    if (rawStatus === 'skipped') return 'skipped';
    if (rawStatus === 'idle' || rawStatus === 'pending') return 'idle';
    if (job?.status === 'completed') return node.id === 'analytics_tracker' ? 'idle' : 'done';
    return 'idle';
  };
  const runningNode = AGENT_PIPELINE_NODES.find((node) => stateFor(node) === 'running');
  const selected = AGENT_PIPELINE_NODE_BY_ID[selectedNode] || AGENT_PIPELINE_NODES[0];
  const selectedTrace = traceById[selected.id];
  const selectedOutput = researchOutputs[selected.id];

  useEffect(() => {
    const preference = window.matchMedia?.('(prefers-reduced-motion: reduce)');
    if (!preference) return undefined;
    const updatePreference = () => setReducedMotion(preference.matches);
    preference.addEventListener?.('change', updatePreference);
    return () => preference.removeEventListener?.('change', updatePreference);
  }, []);

  useEffect(() => {
    if (runningNode) setSelectedNode(runningNode.id);
  }, [job?.job_id, runningNode?.id]);

  return (
    <section id="production-workflow" className="panel workflow-panel" aria-labelledby="workflow-heading">
      <div className="section-heading">
        <div><p className="eyebrow">PRODUCTION PIPELINE</p><h2 id="workflow-heading">12 connected agents</h2></div>
        <span className="agent-workflow-legend"><i />10 AI Agents · 2 Media Workers · 12 Connected Nodes</span>
      </div>
      <div className="agent-workflow-scroll">
        {job?.dry_run && !job.is_showcase && <p className="dry-run-agent-note">Dry Run uses mock research and scripts. Media rendering and publishing are skipped; turn off Dry Run and pass the live-readiness checks to run those agents. Analytics requires verified platform metrics.</p>}
        <div className="agent-workflow-canvas">
          <div className="agent-tier-label research-tier">02 · RESEARCH BRANCH</div>
          <div className="agent-tier-label script-tier">03 · SCRIPT &amp; QA BRANCH</div>
          <div className="agent-tier-label production-tier">04 · PRODUCTION MERGE</div>
          <div className="agent-tier-label completion-tier">05 · COMPLETION</div>
          <div className="agent-lane-label audio-lane-label">AUDIO LANE</div>
          <div className="agent-lane-label visual-lane-label">VISUAL LANE</div>
          <svg className="agent-flow-svg" viewBox="0 0 1200 810" aria-hidden="true">
            <defs>
              <linearGradient id="agent-flow-gradient" x1="0" x2="1">
                <stop offset="0" stopColor="#a78bfa" />
                <stop offset=".52" stopColor="#67e8f9" />
                <stop offset="1" stopColor="#6ee7b7" />
              </linearGradient>
              <marker id="agent-flow-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto" markerUnits="userSpaceOnUse">
                <path d="M1 1 7 4 1 7" fill="none" stroke="#94a3b8" strokeWidth="1.3" />
              </marker>
            </defs>
            {AGENT_PIPELINE_EDGES.map((edge) => {
              const from = AGENT_PIPELINE_NODE_BY_ID[edge.from];
              const to = AGENT_PIPELINE_NODE_BY_ID[edge.to];
              const startX = edge.horizontal ? from.x + from.width : from.x + from.width / 2;
              const startY = edge.horizontal ? from.y + from.height / 2 : from.y + from.height;
              const endX = edge.horizontal ? to.x : to.x + to.width / 2;
              const endY = edge.horizontal ? to.y + to.height / 2 : to.y;
              const distance = edge.horizontal ? endX - startX : endY - startY;
              const path = edge.horizontal
                ? `M ${startX} ${startY} C ${startX + distance * 0.4} ${startY}, ${endX - distance * 0.4} ${endY}, ${endX} ${endY}`
                : `M ${startX} ${startY} C ${startX} ${startY + distance * 0.48}, ${endX} ${endY - distance * 0.48}, ${endX} ${endY}`;
              const sourceState = stateFor(from);
              const targetState = stateFor(to);
              const energized = sourceState === 'running'
                || targetState === 'running'
                || sourceState === 'done' && targetState === 'done';
              return (
                <g key={`${edge.from}-${edge.to}`}>
                  <path className="agent-flow-track" d={path} markerEnd="url(#agent-flow-arrow)" />
                  <path className={`agent-flow-dash ${energized ? 'is-energized' : ''}`} d={path} />
                  {edge.pulseLane && edge.horizontal && (
                    <circle
                      className={`agent-flow-pulse lane-${edge.pulseLane} ${energized ? 'is-energized' : ''}`}
                      cx={reducedMotion ? (startX + endX) / 2 : 0}
                      cy={reducedMotion ? (startY + endY) / 2 : 0}
                      r="3"
                    >
                      {!reducedMotion && <animateMotion dur={energized ? '2.2s' : '4s'} repeatCount="indefinite" path={path} />}
                    </circle>
                  )}
                </g>
              );
            })}
          </svg>
          {AGENT_PIPELINE_NODES.map((node) => {
            const state = stateFor(node);
            const latency = selectedNode === node.id && selectedTrace?.latency_ms != null
              ? selectedTrace.latency_ms
              : traceById[node.id]?.latency_ms;
            return (
              <button
                type="button"
                key={node.id}
                className={`agent-node tone-${node.tone} state-${state} ${selectedNode === node.id ? 'is-selected' : ''}`}
                style={{ left: node.x, top: node.y, width: node.width, height: node.height }}
                onClick={() => setSelectedNode(node.id)}
                aria-pressed={selectedNode === node.id}
              >
                {node.lane && <span className="agent-node-lane">{node.lane}</span>}
                <span className="agent-node-heading">
                  <span className="agent-node-icon"><Icon name={node.icon} size={15} /></span>
                  <span className="agent-node-state"><i />{state}</span>
                </span>
                <strong>{node.title}</strong>
                <small>{node.description}</small>
                {node.id !== 'brief' && (
                  <span className="agent-node-latency">{state === 'running' ? `LIVE · ${latency ?? 0} ms` : latency != null && state !== 'idle' ? `${latency} ms` : '— ms'}</span>
                )}
              </button>
            );
          })}
        </div>
      </div>
      <div className="agent-selected-detail">
        <span className={`agent-detail-indicator state-${stateFor(selected)}`} />
        <span className="agent-detail-copy"><strong>{selected.title}</strong><small>{selected.description}</small></span>
        <span className="agent-detail-meta">
          {selected.id === 'brief' ? job ? job.is_showcase ? 'Illustrative showcase' : `Job #${job.job_id}` : 'Ready for a new brief' : `${stateFor(selected)}${selectedTrace?.latency_ms != null ? ` · ${selectedTrace.latency_ms} ms` : ''}`}
        </span>
      </div>
      {selectedOutput !== undefined && job && (
        <details className="agent-data-output" open>
          <summary>Research data · {selected.title}</summary>
          <pre>{JSON.stringify(selectedOutput, null, 2)}</pre>
        </details>
      )}
    </section>
  );
}

function Count({ value, prefix = '', suffix = '', decimals = 0 }) {
  const count = useCountUp(value);
  if (count === null) return <>{'—'}</>;
  return <>{prefix}{count.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}{suffix}</>;
}

function AgentStatusTable({ job }) {
  const trace = Array.isArray(job?.result?.agent_trace) ? job.result.agent_trace : [];
  const traceById = Object.fromEntries(trace.map((entry) => [entry.agent_id, entry]));
  const agents = AGENT_PIPELINE_NODES.filter((node) => node.id !== 'brief');
  return (
    <div className="agent-status-table-wrap">
      <table className="agent-status-table">
        <thead><tr><th>Agent</th><th>Role</th><th>Status</th><th>Latency</th><th>Last execution</th></tr></thead>
        <tbody>
          {agents.map((agent) => {
            const entry = traceById[agent.id];
            const rawStatus = entry?.status;
            const status = rawStatus === 'completed' ? 'done'
              : rawStatus === 'skipped' ? 'skipped'
                : ['idle', 'pending'].includes(rawStatus) ? 'idle'
                : ['running', 'done', 'failed'].includes(rawStatus) ? rawStatus
                  : job?.status === 'completed' && agent.id !== 'analytics_tracker' ? 'done' : 'idle';
            return (
              <tr key={agent.id}>
                <td><span className={`agent-table-icon tone-${agent.tone}`}><Icon name={agent.icon} size={14} /></span><strong>{agent.title}</strong></td>
                <td>{entry?.role || agent.lane || agent.tier}</td>
                <td><span className={`agent-table-status state-${status}`}><i />{status}</span></td>
                <td className="agent-table-latency">{entry?.latency_ms == null ? '—' : `${entry.latency_ms} ms`}</td>
                <td className="agent-table-log">{entry?.detail || (job ? `Job #${job.job_id} · ${status}` : 'No execution recorded')}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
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

function stageFromError(error) {
  if (typeof error !== 'string') return null;
  return PRODUCTION_STAGE_IDS
    .filter((id) => id !== 'completed')
    .find((id) => error.toLowerCase().startsWith(`${id} `)) || null;
}

function ProductionStageTracker({ job }) {
  if (!job) return null;
  const failed = ['failed', 'hook_failed'].includes(job.status);
  const activeStage = failed ? stageFromError(job.error) || 'scripting' : job.current_stage;
  const activeIndex = PRODUCTION_STAGES.findIndex(({ stages }) => stages.includes(activeStage));
  const finished = job.status === 'completed';

  return (
    <div className="production-progress" aria-label="Production progress">
      <div className="production-progress-steps">
        {PRODUCTION_STAGES.map((stage, index) => {
          const state = finished || (activeIndex >= 0 && index < activeIndex)
            ? 'done'
            : failed && index === activeIndex
              ? 'failed'
              : !failed && index === activeIndex
                ? 'running'
                : 'idle';
          return <span className={`progress-step progress-${state}`} key={stage.id} title={stage.label} />;
        })}
      </div>
      <div className="production-progress-meta">
        <span>{finished ? 'Production complete' : failed ? `Failed at ${activeStage}` : `Now ${PRODUCTION_STAGES[activeIndex]?.label || job.current_stage || job.status}`}</span>
        <time>{job.stage_updated_at ? new Date(job.stage_updated_at).toLocaleTimeString() : ''}</time>
      </div>
    </div>
  );
}

function ProductionReadiness({ status, platform }) {
  const platformFlag = {
    'Instagram Reels': 'ENABLE_IG',
    'YouTube Shorts': 'ENABLE_YT',
    Facebook: 'ENABLE_FB',
  }[platform];
  const checks = [
    ['Research', status?.research_configured],
    ['TTS', status?.tts_configured],
    ['Visuals', status?.visuals_configured],
    ['Storage', status?.storage_configured],
    ['FFmpeg', status?.ffmpeg_configured],
    ['Publish', status?.webhook_configured && Boolean(status?.platform_flags?.[platformFlag])],
  ];
  const missing = Array.isArray(status?.missing)
    ? status.missing.map((entry) => {
      const missingEnv = entry.options?.flatMap((option) => option.missing_env || []) || [];
      return missingEnv.length ? `${entry.component} (${missingEnv.join(', ')})` : entry.component;
    })
    : [];

  return (
    <div className="readiness-inline" aria-label="Production provider readiness">
      {checks.map(([label, ready]) => (
        <span className={`readiness-chip ${ready ? 'is-ready' : ''}`} key={label} title={`${label}: ${ready ? 'ready' : status ? 'not configured' : 'checking'}`}>
          <i />{label}
        </span>
      ))}
      <span className={`readiness-summary ${status?.production_configured && status?.platform_flags?.[platformFlag] ? 'is-ready' : ''}`}>
        <i />{!status ? 'CHECKING' : status.production_configured && status.platform_flags?.[platformFlag] ? 'READY' : 'SETUP NEEDED'}
      </span>
      {missing.length > 0 && <span className="readiness-missing" title={missing.join('; ')}>{missing.join(' · ')}</span>}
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
        <strong>{job.is_showcase ? `Showcase · ${job.niche}` : job.niche}</strong>
        <small>{job.is_showcase ? `${job.platform} · illustrative sample` : `${job.platform} · ${job.current_stage || job.status} · #${job.job_id}`}</small>
      </span>
      <time>{job.created_at ? new Date(job.created_at).toLocaleDateString() : ''}</time>
    </button>
  );
}

function MetricCard({ label, value, prefix = '', decimals = 0 }) {
  return (
    <article className="metric-card">
      <span className="metric-label">{label}</span>
      <strong className="metric-value"><Count value={value} prefix={prefix} decimals={decimals} /></strong>
    </article>
  );
}

function IntegrationPlatformCard({
  platform,
  accounts,
  platformStatus,
  busyKey,
  onConnect,
  onRefresh,
  onDisconnect,
}) {
  const platformAccounts = accounts.filter((account) => account.platform === platform.id);
  const connectedCount = platformAccounts.filter((account) => account.status === 'connected').length;
  const expiredCount = platformAccounts.length - connectedCount;
  const backendConnected = platformStatus?.status === 'connected';
  const source = connectedCount ? 'oauth' : backendConnected ? platformStatus.source : null;
  const connectionLabel = source === 'activepieces'
    ? 'Connected (Activepieces)'
    : source === 'oauth'
      ? 'Connected (OAuth)'
      : expiredCount
        ? 'Reconnect required'
        : 'Not connected';
  return (
    <article className="integration-platform-card">
      <header className="integration-platform-heading">
        <span className={`integration-mark mark-${platform.id}`}>{platform.mark}</span>
        <span className="integration-platform-name"><strong>{platform.label}</strong><small>Social publishing account</small></span>
        <span className={`integration-status ${source ? 'status-connected' : expiredCount ? 'status-expired' : 'status-empty'}`}><i />{connectionLabel}{connectedCount > 1 ? ` · ${connectedCount} accounts` : ''}{expiredCount > 0 ? ` · ${expiredCount} expired` : ''}</span>
      </header>
      {platformAccounts.length > 0 ? (
        <div className="integration-account-list">
          {platformAccounts.map((account) => (
            <div className="integration-account-row" key={account.id}>
              <span className="integration-account-handle" title={account.handle}>{account.handle}</span>
              <span className={`integration-status status-${account.status}`}><i />{account.status}</span>
              <div className="integration-account-actions">
                {account.status === 'expired' && <button type="button" onClick={() => onRefresh(platform.id, account.id)} disabled={busyKey === `refresh-${account.id}`}>{busyKey === `refresh-${account.id}` ? 'Refreshing…' : 'Refresh'}</button>}
                <button type="button" onClick={() => onConnect(platform.id)} disabled={busyKey === `connect-${platform.id}`}>Reconnect</button>
                <button type="button" onClick={() => onDisconnect(platform.id, account.id)} disabled={busyKey === `disconnect-${account.id}`}>Disconnect</button>
              </div>
            </div>
          ))}
        </div>
      ) : <p className="integration-card-empty">{source === 'activepieces' ? 'Publishing is available through the backend Activepieces workflow. Connect OAuth to bind a channel to your tenant.' : 'Connect an account to include it in a production handoff.'}</p>}
      <button className="integration-connect-button" type="button" onClick={() => onConnect(platform.id)} disabled={busyKey === `connect-${platform.id}`}>
        <Icon name="plus" size={14} />{busyKey === `connect-${platform.id}` ? 'Opening provider…' : platformAccounts.length ? 'Connect another account' : 'Connect account'}
      </button>
    </article>
  );
}

function CompactStudio() {
  const [token, setToken] = useState(readToken);
  const [health, setHealth] = useState('waking');
  const [sidebarExpanded, setSidebarExpanded] = useState(
    () => window.matchMedia?.('(min-width: 900px)').matches ?? true,
  );
  const [activeNav, setActiveNav] = useState('dashboard');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [metricsOpen, setMetricsOpen] = useState(false);
  const [productionStatus, setProductionStatus] = useState(null);
  const [productionJobs, setProductionJobs] = useState([]);
  const [job, setJob] = useState(null);
  const [niche, setNiche] = useState('');
  const [platform, setPlatform] = useState('YouTube Shorts');
  const [language, setLanguage] = useState('');
  const [dryRun, setDryRun] = useState(false);
  const [postType, setPostType] = useState('video');
  const [genre, setGenre] = useState('auto');
  const [visualStyle, setVisualStyle] = useState('real_cinematic');
  const [animationMode, setAnimationMode] = useState('auto');
  const [formatLength, setFormatLength] = useState('short');
  const [narrativeMode, setNarrativeMode] = useState('single');
  const [seriesId, setSeriesId] = useState('');
  const [episodeNumber, setEpisodeNumber] = useState('1');
  const [worldConsistency, setWorldConsistency] = useState('');
  const [scheduleMode, setScheduleMode] = useState('manual');
  const [scheduleAt, setScheduleAt] = useState('');
  const [dailySlots, setDailySlots] = useState('09:00, 18:00');
  const [scheduleTimezone, setScheduleTimezone] = useState('Asia/Kolkata');
  const [plannerHorizon, setPlannerHorizon] = useState('7');
  const [plannerPlatforms, setPlannerPlatforms] = useState(['YouTube Shorts']);
  const [plannerCustomMode, setPlannerCustomMode] = useState('days');
  const [plannerCustomDays, setPlannerCustomDays] = useState('15');
  const [plannerStartDate, setPlannerStartDate] = useState('');
  const [plannerEndDate, setPlannerEndDate] = useState('');
  const [plannerWeekdays, setPlannerWeekdays] = useState(ALL_PLANNER_WEEKDAYS);
  const [plannerSlots, setPlannerSlots] = useState(['09:30', '18:30']);
  const [plannerContentMix, setPlannerContentMix] = useState(['video', 'image']);
  const [plannerBusy, setPlannerBusy] = useState(false);
  const [plannerError, setPlannerError] = useState('');
  const [plannerMessage, setPlannerMessage] = useState('');
  const [caption, setCaption] = useState('');
  const [hashtags, setHashtags] = useState([]);
  const [scheduledPosts, setScheduledPosts] = useState([]);
  const [busy, setBusy] = useState(false);
  const [viewMode, setViewMode] = useState(false);
  const [error, setError] = useState('');
  const [loadError, setLoadError] = useState('');
  const [missing, setMissing] = useState([]);
  const [stats, setStats] = useState(EMPTY_STATS);
  const [connectedAccounts, setConnectedAccounts] = useState([]);
  const [integrationPlatforms, setIntegrationPlatforms] = useState([]);
  const [selectedAccountIds, setSelectedAccountIds] = useState([]);
  const [integrationBusy, setIntegrationBusy] = useState('');
  const [integrationError, setIntegrationError] = useState('');
  const [integrationMessage, setIntegrationMessage] = useState('');
  const [autopilotEnabled, setAutopilotEnabled] = useState(true);
  const [autopilotSchedule, setAutopilotSchedule] = useState('manual');
  const plannerWindow = useMemo(() => {
    const startDate = plannerHorizon === 'custom' && plannerStartDate
      ? plannerStartDate
      : dateInTimeZone('Asia/Kolkata');
    let days = plannerHorizon === 'custom' ? Number(plannerCustomDays) : Number(plannerHorizon);
    if (plannerHorizon === 'custom' && plannerCustomMode === 'range') {
      if (!plannerStartDate || !plannerEndDate) days = 0;
      else {
        const start = new Date(`${plannerStartDate}T00:00:00.000Z`);
        const end = new Date(`${plannerEndDate}T00:00:00.000Z`);
        days = Math.floor((end - start) / 86_400_000) + 1;
      }
    }
    const eligibleWeekdays = plannerHorizon === 'custom' ? plannerWeekdays : ALL_PLANNER_WEEKDAYS;
    let slotsPerPlatform = 0;
    if (days > 0 && days <= 90 && plannerSlots.some(Boolean) && plannerContentMix.length) {
      for (let offset = 0; offset < days; offset += 1) {
        const dayIndex = new Date(`${addISODateDays(startDate, offset)}T00:00:00.000Z`).getUTCDay();
        const slug = PLANNER_WEEKDAYS[(dayIndex + 6) % 7][0];
        if (eligibleWeekdays.includes(slug)) slotsPerPlatform += plannerSlots.filter(Boolean).length;
      }
    }
    const postCount = slotsPerPlatform * plannerPlatforms.length;
    const mixCounts = { video: 0, image: 0 };
    for (let index = 0; index < slotsPerPlatform; index += 1) {
      mixCounts[plannerContentMix[index % plannerContentMix.length]] += plannerPlatforms.length;
    }
    return {
      startDate,
      days,
      endDate: days > 0 ? addISODateDays(startDate, days - 1) : '',
      postCount,
      mixCounts,
    };
  }, [
    plannerHorizon, plannerCustomMode, plannerCustomDays, plannerStartDate,
    plannerEndDate, plannerWeekdays, plannerSlots, plannerContentMix, plannerPlatforms,
  ]);

  function chooseAutopilotSchedule(value) {
    setAutopilotSchedule(value);
    if (value === 'manual') {
      setScheduleMode('manual');
      return;
    }
    setAutopilotEnabled(true);
    setScheduleMode('daily');
    setDailySlots(value === 'daily' ? '09:00' : '09:00, 18:00');
  }

  function toggleAutopilot(enabled) {
    setAutopilotEnabled(enabled);
    if (!enabled && scheduleMode === 'daily') {
      setScheduleMode('manual');
    } else if (enabled && autopilotSchedule !== 'manual') {
      setScheduleMode('daily');
    }
  }

  function navigateSidebar(item) {
    if (item.id === 'settings') {
      setSettingsOpen(true);
    } else {
      setActiveNav(item.id);
    }
    if (window.matchMedia?.('(max-width: 900px)').matches) setSidebarExpanded(false);
  }

  function navigateToView(view) {
    setActiveNav(view);
    if (window.matchMedia?.('(max-width: 900px)').matches) setSidebarExpanded(false);
  }

  const loadConnectedAccounts = useCallback(async () => {
    try {
      const result = await request('/integrations/accounts', token);
      const accounts = Array.isArray(result?.accounts) ? result.accounts : [];
      setConnectedAccounts(accounts);
      setIntegrationPlatforms(Array.isArray(result?.platforms) ? result.platforms : []);
      setSelectedAccountIds((current) => current.filter((id) => accounts.some((account) => account.id === id && account.status === 'connected')));
      setIntegrationError('');
    } catch (loadErrorValue) {
      setConnectedAccounts([]);
      setIntegrationPlatforms([]);
      setSelectedAccountIds([]);
      setIntegrationError(loadErrorValue.status === 401 ? '' : loadErrorValue.message);
    }
  }, [token]);

  useEffect(() => { loadConnectedAccounts(); }, [loadConnectedAccounts]);
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const result = params.get('integration_result');
    if (!result) return;
    setIntegrationMessage({
      connected: 'Social account connected.',
      cancelled: 'Account connection was cancelled.',
      invalid_state: 'That connection link expired or was already used. Please try again.',
      provider_error: 'The provider could not complete the connection. Please retry.',
      configuration_error: 'OAuth is not fully configured on the backend.',
    }[result] || 'Integration connection finished.');
    params.delete('integration_result');
    const remaining = params.toString();
    window.history.replaceState(null, '', `${window.location.pathname}${remaining ? `?${remaining}` : ''}${window.location.hash}`);
  }, []);

  async function connectAccount(platform) {
    setIntegrationBusy(`connect-${platform}`);
    setIntegrationError('');
    try {
      const result = await request(`/integrations/${platform}/connect`, token);
      if (typeof result?.authorization_url !== 'string') throw new Error('Backend did not return an OAuth authorization URL.');
      window.location.assign(result.authorization_url);
    } catch (connectError) {
      if (connectError.status === 401) setViewMode(true);
      setIntegrationError(connectError.message);
      setIntegrationBusy('');
    }
  }

  async function refreshAccount(platform, accountId) {
    setIntegrationBusy(`refresh-${accountId}`);
    setIntegrationError('');
    try {
      await request(`/integrations/${platform}/accounts/${accountId}/refresh`, token, undefined, undefined, 30000, 'POST');
      await loadConnectedAccounts();
    } catch (refreshError) {
      setIntegrationError(refreshError.message);
    } finally {
      setIntegrationBusy('');
    }
  }

  async function disconnectAccount(platform, accountId) {
    setIntegrationBusy(`disconnect-${accountId}`);
    setIntegrationError('');
    try {
      await request(`/integrations/${platform}/accounts/${accountId}`, token, undefined, undefined, 30000, 'DELETE');
      setSelectedAccountIds((current) => current.filter((id) => id !== accountId));
      await loadConnectedAccounts();
    } catch (disconnectError) {
      setIntegrationError(disconnectError.message);
    } finally {
      setIntegrationBusy('');
    }
  }

  const load = useCallback(async () => {
    try {
      const [readiness, recent, totals, scheduled] = await Promise.all([
        request('/api/production-status', token),
        request('/pipeline/auto-produce?limit=25', token),
        request('/api/dashboard/stats', token),
        request('/pipeline/scheduled-posts?limit=25', token),
      ]);
      setProductionStatus(readiness);
      const recentJobs = Array.isArray(recent?.jobs) ? recent.jobs : [];
      setProductionJobs(recentJobs);
      setScheduledPosts(Array.isArray(scheduled?.scheduled_posts) ? scheduled.scheduled_posts : []);
      setJob((current) => current && !current.is_showcase ? current : recentJobs[0] || null);
      if (recentJobs[0] && !isProductionTerminal(recentJobs[0].status)) setBusy(true);
      setStats({ ...EMPTY_STATS, ...(totals || {}) });
      setViewMode(false);
      setLoadError('');
    } catch (loadErrorValue) {
      if (loadErrorValue.status === 401 || !token) {
        setViewMode(true);
        setProductionStatus(null);
        setProductionJobs([SHOWCASE_JOB]);
        setScheduledPosts([]);
        setJob(SHOWCASE_JOB);
        setStats(EMPTY_STATS);
        setBusy(false);
        setMissing([]);
        setError('');
        setLoadError('');
      } else {
        setLoadError(loadErrorValue.message);
      }
    }
  }, [token]);

  const checkHealth = useCallback(async () => {
    if (!API) return setHealth('offline');
    try {
      const response = await fetch(`${API}/health`);
      const result = await response.json().catch(() => null);
      setHealth(response.ok && result?.status === 'ok' ? 'connected' : 'waking');
    } catch {
      setHealth('offline');
    }
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    checkHealth();
    const timer = window.setInterval(checkHealth, 30000);
    return () => window.clearInterval(timer);
  }, [checkHealth]);

  const activeJobId = job && !isProductionTerminal(job.status) ? job.job_id : null;
  useEffect(() => {
    if (!activeJobId) return undefined;
    const controller = new AbortController();
    let cancelled = false;
    let timer;
    let delay = 1500;
    const wait = (ms) => new Promise((resolve) => { timer = window.setTimeout(resolve, ms); });
    async function poll() {
      while (!cancelled) {
        try {
          const result = await request(`/pipeline/auto-produce/${activeJobId}`, token, undefined, controller.signal, 15000);
          if (!result?.job) throw new Error('The backend returned an invalid production job.');
          setJob(result.job);
          setProductionJobs((current) => [result.job, ...current.filter((item) => item.job_id !== result.job.job_id)].slice(0, 25));
          setError('');
          if (isProductionTerminal(result.job.status)) {
            setBusy(false);
            await load();
            return;
          }
          delay = 1500;
          await wait(delay);
        } catch (pollError) {
          if (cancelled) return;
          if (pollError.status === 401) {
            setViewMode(true);
            setBusy(false);
            setError('Reconnect your access token in Settings to resume polling.');
            return;
          }
          const transient = !pollError.status || [408, 429, 500, 502, 503, 504].includes(pollError.status);
          if (!transient) {
            setBusy(false);
            setError(pollError.message);
            return;
          }
          setError(`Connection interrupted; retrying in ${Math.round(delay / 1000)}s.`);
          await wait(delay);
          delay = Math.min(delay * 2, 30000);
        }
      }
    }
    poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [activeJobId, token, load]);

  async function produce(event) {
    event.preventDefault();
    if (busy || viewMode) return;
    if (scheduleMode === 'once' && !scheduleAt) {
      setError('Choose a date and time for the scheduled post.');
      return;
    }
    if (narrativeMode === 'episode' && !seriesId.trim()) {
      setError('Enter a series name or ID for episode mode.');
      return;
    }
    setBusy(true);
    setJob(null);
    setError('');
    setMissing([]);
    const id = window.crypto?.randomUUID?.().replace(/-/g, '') || `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    try {
      const body = {
        niche: niche.trim(),
        platform,
        ...(language ? { language } : {}),
        target_account_ids: selectedAccountIds,
        dry_run: dryRun,
        post_type: postType,
        genre,
        visual_style: visualStyle,
        animation_mode: animationMode,
        format_length: postType === 'video' ? formatLength : 'short',
        narrative_mode: narrativeMode,
        ...(narrativeMode === 'episode' ? {
          series_id: seriesId.trim(),
          episode_number: Number(episodeNumber),
          ...(worldConsistency.trim() ? { world_consistency: worldConsistency.trim() } : {}),
        } : {}),
        ...(caption.trim() ? { caption: caption.trim() } : {}),
        hashtags,
        schedule: scheduleMode === 'manual'
          ? { mode: 'manual', timezone: scheduleTimezone }
          : scheduleMode === 'once'
            ? { mode: 'cron', timezone: scheduleTimezone, run_at_iso: scheduleAt }
            : { mode: 'cron', timezone: scheduleTimezone, slots: dailySlots.split(',').map((slot) => slot.trim()).filter(Boolean) },
        idempotency_key: `${dryRun ? 'dry-run' : 'live'}-${id}`,
      };
      const result = scheduleMode === 'manual'
        ? await request('/pipeline/auto-produce', token, body)
        : await request('/pipeline/scheduled-posts', token, body);
      if (result?.scheduled_post) {
        setScheduledPosts((current) => [result.scheduled_post, ...current.filter((item) => item.scheduled_post_id !== result.scheduled_post.scheduled_post_id)]);
        setBusy(false);
        return;
      }
      if (!result?.job) throw new Error('The backend did not return a production job.');
      setJob(result.job);
      setProductionJobs((current) => [result.job, ...current.filter((item) => item.job_id !== result.job.job_id)].slice(0, 25));
      if (isProductionTerminal(result.job.status)) setBusy(false);
    } catch (produceError) {
      setBusy(false);
      if (produceError.status === 401) setViewMode(true);
      setError(produceError.message);
      setMissing(Array.isArray(produceError.data?.missing) ? produceError.data.missing : []);
    }
  }

  async function generateSchedulePlan(event) {
    event.preventDefault();
    if (plannerBusy || viewMode) return;
    const slots = plannerSlots.map((slot) => slot.trim()).filter(Boolean);
    const selectedWeekdays = plannerHorizon === 'custom' ? plannerWeekdays : ALL_PLANNER_WEEKDAYS;
    if (!niche.trim()) {
      setPlannerError('Enter a niche or topic before generating a schedule.');
      return;
    }
    if (!plannerWindow.days || plannerWindow.days < 1 || plannerWindow.days > 90) {
      setPlannerError('Choose a valid schedule window of 1 to 90 days.');
      return;
    }
    if (plannerHorizon === 'custom' && plannerCustomMode === 'range'
      && (!plannerStartDate || !plannerEndDate || plannerEndDate < plannerStartDate)) {
      setPlannerError('Choose a valid custom start and end date.');
      return;
    }
    if (!selectedWeekdays.length || !slots.length || new Set(slots).size !== slots.length) {
      setPlannerError('Select at least one weekday and provide unique time slots.');
      return;
    }
    if (!plannerPlatforms.length) {
      setPlannerError('Select at least one publishing platform.');
      return;
    }
    if (!plannerContentMix.length) {
      setPlannerError('Select video, image, or both for the content mix.');
      return;
    }
    setPlannerBusy(true);
    setPlannerError('');
    setPlannerMessage('');
    try {
      const body = {
        niche: niche.trim(),
        platforms: plannerPlatforms,
        days: plannerWindow.days,
        days_of_week: selectedWeekdays,
        timezone: 'Asia/Kolkata',
        slots,
        content_mix: plannerContentMix,
        dry_run: dryRun,
        genre,
        visual_style: visualStyle,
        animation_mode: animationMode,
        target_account_ids: selectedAccountIds,
        ...(plannerHorizon === 'custom' && plannerStartDate ? { start_date: plannerStartDate } : {}),
        ...(plannerHorizon === 'custom' && plannerCustomMode === 'range'
          ? { end_date: plannerEndDate }
          : {}),
      };
      const result = await request('/schedule/generate-plan', token, body);
      const generatedPosts = Array.isArray(result?.scheduled_posts) ? result.scheduled_posts : [];
      setScheduledPosts((current) => {
        const generatedIds = new Set(generatedPosts.map((post) => post.scheduled_post_id));
        return [...generatedPosts, ...current.filter((post) => !generatedIds.has(post.scheduled_post_id))];
      });
      setPlannerMessage(
        result?.total_posts
          ? `Plan ready: ${result.total_posts} queue entries${result.deduplicated ? ` · ${result.deduplicated} already existed` : ''}.`
          : 'No future slots matched the selected weekdays and time slots.',
      );
    } catch (planError) {
      if (planError.status === 401) setViewMode(true);
      setPlannerError(planError.message);
    } finally {
      setPlannerBusy(false);
    }
  }

  async function updateScheduledPost(post, action) {
    try {
      const response = action === 'cancel'
        ? await request(`/pipeline/scheduled-posts/${post.scheduled_post_id}`, token, undefined, undefined, 30000, 'DELETE')
        : await request(`/pipeline/scheduled-posts/${post.scheduled_post_id}/${action}`, token, undefined, undefined, 30000, 'POST');
      const updated = response?.scheduled_post;
      if (!updated) throw new Error('The backend did not return the updated scheduled post.');
      setScheduledPosts((current) => current.map((item) => item.scheduled_post_id === updated.scheduled_post_id ? updated : item));
    } catch (scheduleError) {
      setError(scheduleError.message);
      if (scheduleError.status === 401) setViewMode(true);
    }
  }

  function saveToken(value) {
    setToken(value);
    setViewMode(false);
    setError('');
  }

  async function saveMetrics(updated) {
    setJob(updated);
    setProductionJobs((current) => current.map((item) => item.job_id === updated.job_id ? updated : item));
    await load();
  }

  const readyFlag = { 'Instagram Reels': 'ENABLE_IG', 'YouTube Shorts': 'ENABLE_YT', Facebook: 'ENABLE_FB' }[platform];
  const liveReady = Boolean(productionStatus?.production_configured && productionStatus?.platform_flags?.[readyFlag]);
  const failed = ['failed', 'hook_failed'].includes(job?.status);
  const copyUrl = async () => {
    try { await navigator.clipboard.writeText(job.media_url); setError('Video URL copied.'); }
    catch { setError('Could not access the clipboard.'); }
  };
  const hookScore = job?.hook_score ?? job?.result?.hook_score;
  const activeScheduledCount = scheduledPosts.filter(
    (post) => ['scheduled', 'queued', 'running'].includes(post.status),
  ).length;
  const viewTitles = {
    dashboard: 'Your production studio',
    automation: 'Automation workspace',
    planner: 'Autonomous content planner',
    agents: 'AI agent operations',
    integrations: 'Connected platforms',
  };

  return (
    <div className={`flowforge-shell ${sidebarExpanded ? 'sidebar-expanded' : 'sidebar-collapsed'}`}>
      <aside className="studio-sidebar" aria-label="Studio navigation">
        <div className="sidebar-brand-row">
          <a className="brand" href="#studio-dashboard" aria-label="Eaglebytes Video Studio dashboard">
            <BrandLogo className="brand-logo" />
            <span className="brand-copy"><strong><span>Eagle</span><em>bytes</em></strong><small>VIDEO STUDIO</small></span>
          </a>
          <button className="sidebar-collapse" type="button" onClick={() => setSidebarExpanded((expanded) => !expanded)} aria-label={sidebarExpanded ? 'Collapse sidebar' : 'Expand sidebar'} aria-expanded={sidebarExpanded} title={sidebarExpanded ? 'Collapse sidebar' : 'Expand sidebar'}><Icon name="panel" size={16} /></button>
        </div>
        <span className="sidebar-section-label">WORKSPACE</span>
        <nav className="sidebar-navigation">
          {STUDIO_NAV_ITEMS.map((item) => (
            <button
              className={`sidebar-nav-item ${activeNav === item.id ? 'is-active' : ''}`}
              key={item.id}
              type="button"
              onClick={() => navigateSidebar(item)}
              aria-current={activeNav === item.id ? 'page' : undefined}
              aria-label={item.label}
              title={item.label}
            >
              <Icon name={item.icon} size={17} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-footer"><i />{viewMode ? 'PUBLIC SHOWCASE' : health === 'connected' ? 'WORKSPACE READY' : health === 'waking' ? 'BACKEND WAKING' : 'BACKEND OFFLINE'}</div>
      </aside>
      {sidebarExpanded && <button className="sidebar-backdrop" type="button" aria-label="Close navigation" onClick={() => setSidebarExpanded(false)} />}
      <div className="app-shell">
        <header className="topbar">
          <div className="workspace-title"><small>VIDEO FACTORY / WORKSPACE</small><strong>{viewTitles[activeNav] || viewTitles.dashboard}</strong></div>
          <div className="topbar-right">
            <HealthPill status={health} onRefresh={checkHealth} />
            <div className="topbar-actions">
              <button className="topbar-action topbar-action-primary" type="button" onClick={() => { setDryRun(false); navigateToView('automation'); }}><Icon name="plus" size={15} /><span>New Short</span></button>
              <button className="topbar-action" type="button" onClick={() => { setDryRun(true); navigateToView('automation'); }}><Icon name="play" size={14} /><span>Dry Run Test</span></button>
              <button className="topbar-action topbar-settings" type="button" onClick={() => setSettingsOpen(true)}><Icon name="settings" size={15} /><span>Settings</span></button>
            </div>
          </div>
        </header>
        <main className={`dashboard studio-dashboard studio-view-${activeNav}`}>
          {loadError && <aside className="notice-banner" role="alert"><span>{loadError}</span><button className="text-button" type="button" onClick={load}>Retry</button></aside>}
          {viewMode && <aside className="showcase-access-banner"><span><i />Demo · View mode</span><small>Explore the workflow and illustrative sample without a token.</small><button type="button" onClick={() => setSettingsOpen(true)}>Unlock Live Runs</button></aside>}

          {activeNav === 'dashboard' && (
            <>
              <section className="dashboard-hero">
                <div><p className="eyebrow">EAGLEBYTES · VIDEO FACTORY</p><h1>Make ideas <span>move.</span></h1><p>Your production command center for branded short-form video.</p></div>
                <div className={`autopilot-status ${activeScheduledCount ? 'is-active' : autopilotEnabled ? '' : 'is-paused'}`}><span className="autopilot-status-icon"><Icon name="sparkles" size={18} /></span><span><strong>{activeScheduledCount ? 'Scheduled Runs Active' : autopilotEnabled ? 'Ready to Automate' : 'Autopilot Paused'}</strong><small>{activeScheduledCount ? `${activeScheduledCount} recurring or queued run${activeScheduledCount === 1 ? '' : 's'}` : 'Submit a brief to create a server schedule'}</small></span><i /></div>
              </section>
              <section className="metrics-strip" aria-label="Production metrics">
                <MetricCard label="Jobs" value={stats.jobs} />
                <MetricCard label="Published" value={stats.published} />
                <MetricCard label="Views" value={stats.views} />
                <MetricCard label="Likes" value={stats.likes} />
                <MetricCard label="Shares" value={stats.shares} />
                <MetricCard label="Est. earnings" value={stats.estimated_earnings_usd} prefix="$" decimals={2} />
              </section>
              <section className="dashboard-channel-bar" aria-label="Connected channels">
                <div className="dashboard-subheading"><span><p className="eyebrow">PUBLISH DESTINATIONS</p><h2>Connected channels</h2></span><button type="button" onClick={() => navigateToView('integrations')}>Manage integrations <Icon name="arrow" size={14} /></button></div>
                <div className="dashboard-channel-grid">
                  {SOCIAL_PLATFORMS.map((platformItem) => {
                    const accounts = connectedAccounts.filter((account) => account.platform === platformItem.id);
                    const connected = accounts.filter((account) => account.status === 'connected');
                    const platformStatus = integrationPlatforms.find((item) => item.platform === platformItem.id);
                    const activepiecesReady = platformStatus?.status === 'connected' && platformStatus.source === 'activepieces';
                    const publishingReady = connected.length > 0 || activepiecesReady;
                    return (
                      <button className="dashboard-channel-card" key={platformItem.id} type="button" onClick={() => navigateToView('integrations')}>
                        <span className={`integration-mark mark-${platformItem.id}`}>{platformItem.mark}</span>
                        <span className="dashboard-channel-copy"><strong>{platformItem.label}</strong><small>{connected[0]?.handle || (activepiecesReady ? 'Backend workflow linked · connect OAuth to bind account' : accounts.length ? 'Reconnect required' : 'Connect an account')}</small></span>
                        <span className={`dashboard-channel-state ${publishingReady ? 'is-connected' : accounts.length ? 'is-expired' : ''}`}><i />{connected.length ? `Connected (OAuth${connected.length > 1 ? ` · ${connected.length}` : ''})` : activepiecesReady ? 'Connected (Activepieces)' : accounts.length ? 'Expired' : 'Not connected'}</span>
                      </button>
                    );
                  })}
                </div>
              </section>
              <section className="dashboard-overview-grid">
                <article className="panel dashboard-runs-panel">
                  <div className="section-heading"><div><p className="eyebrow">ACTIVITY</p><h2>Recent autonomous runs</h2></div><button className="text-button" type="button" onClick={load}>Refresh <Icon name="refresh" size={13} /></button></div>
                  <div className="recent-production-list">{productionJobs.slice(0, 8).map((item) => <RecentProductionJob key={item.job_id} job={item} selected={job?.job_id === item.job_id} onSelect={() => { setJob(item); setBusy(!isProductionTerminal(item.status)); setError(''); }} />)}</div>
                  {!productionJobs.length && <p className="recent-production-empty">No runs yet. Start with a dry run from Automation.</p>}
                  <p className="metrics-sync-note">Verified results sync via webhook or authenticated metrics update.</p>
                </article>
                <article className="panel preview-panel dashboard-preview-panel">
                  <div className="section-heading"><div><p className="eyebrow">{job?.is_showcase ? 'PUBLIC SHOWCASE' : 'LIVE OUTPUT'}</p><h2>{job ? job.is_showcase ? 'Sample completed job' : `Job #${job.job_id}` : 'Your video preview'}</h2></div>{job && <span className={`recent-job-status ${job.status === 'completed' ? 'is-completed' : failed ? 'is-failed' : 'is-running'}`}>{job.is_showcase ? 'illustrative sample' : job.status.replace('_', ' ')}</span>}</div>
                  {job && <ProductionStageTracker job={job} />}
                  <div className={`video-preview-frame ${job?.format_length && job.format_length !== 'short' ? `preview-${job.format_length}` : ''}`}>
                    {job?.media_url && !job.media_url.includes('.invalid/') ? job.post_type === 'image' ? <img className="generated-image-preview" src={job.media_url} alt={job.script?.title || 'Generated branded post'} /> : <video controls playsInline preload="metadata" src={job.media_url}><a href={job.media_url}>Open generated video</a></video> : <div className="video-placeholder"><BrandLogo className="preview-logo" /><Icon name="play" size={25} /><span>{job?.is_showcase ? 'ILLUSTRATIVE SHOWCASE' : job?.media_url ? 'Dry-run preview' : postType === 'image' ? 'IMAGE POST PREVIEW' : '9:16 VIDEO PREVIEW'}</span><small>{job?.is_showcase ? job.script?.title : job?.media_url ? 'No media rendered in dry run' : 'Your generated post will appear here'}</small></div>}
                  </div>
                  {job && <div className="preview-meta"><span className="hook-score-badge">{hookScore != null ? `Hook score ${hookScore}/100` : job.platform}</span><span>{job.animation_mode || 'auto'} · {job.style_preset || job.visual_style || 'real_cinematic'} · {job.format_length || 'short'}</span>{job.pipeline_run_id && <span>Pipeline #{job.pipeline_run_id}</span>}{job.is_showcase && <span>Illustrative data only</span>}</div>}
                  {job && (job.video_provider || job.scenes?.length || job.provider_errors?.length) && <details className="visual-provider-diagnostics"><summary>Visuals · {job.animation_mode || 'auto'} · {job.style_preset || job.visual_style}</summary>{job.style_anchor && <small>Shared style anchor: {job.style_anchor}</small>}{Array.isArray(job.scenes) && job.scenes.length > 0 ? <ul>{job.scenes.map((scene) => <li key={scene.scene}><details><summary>Scene {scene.scene} · {String(scene.provider || 'unknown').replace(/_/g, ' ')}</summary>{scene.error && <p>{scene.error}</p>}<pre>{scene.prompt_used || 'No prompt was recorded.'}</pre></details></li>)}</ul> : null}{Array.isArray(job.provider_errors) && job.provider_errors.length > 0 ? <ul className="provider-errors">{job.provider_errors.map((item, index) => <li key={`${item.scene}-${item.provider}-${index}`}>Scene {item.scene} · {item.provider}: {item.reason}</li>)}</ul> : <small>No provider errors recorded.</small>}</details>}
                  {job?.status === 'completed' && job.media_url && !job.is_showcase && <div className="preview-actions"><button className="button button-quiet" type="button" onClick={copyUrl}>Copy URL <Icon name="copy" size={14} /></button><a className="button button-quiet" href={job.media_url} download>Download {job.post_type === 'image' ? 'Image' : 'MP4'} <Icon name="arrow" size={14} /></a><button className="button button-quiet" type="button" onClick={() => setMetricsOpen(true)}>Update metrics</button></div>}
                  {job?.is_showcase && <div className="showcase-data"><span className="showcase-label">ILLUSTRATIVE SAMPLE · NO LIVE METRICS</span><strong>{job.script.title}</strong><p><b>Hook:</b> {job.script.hook}</p><details><summary>Inspect sample job payload</summary><pre>{JSON.stringify({ job_id: job.job_id, status: job.status, niche: job.niche, platform: job.platform, hook_score: job.hook_score, script: job.script, agent_trace: job.result.agent_trace }, null, 2)}</pre></details></div>}
                  {(error || job?.error) && <div className="production-error" role="alert"><strong>{failed ? `Failed at ${stageFromError(job.error) || 'production'}` : 'Production status'}</strong><span>{job?.error || error}</span></div>}
                </article>
              </section>
              <nav className="tech-stack-strip dashboard-tech-stack" aria-label="Technology stack"><span>Powered by</span>{STACK_REFERENCES.map(([name, href]) => <a key={name} href={href} target="_blank" rel="noreferrer">{name}</a>)}</nav>
            </>
          )}

          {activeNav === 'automation' && (
            <>
              <section className="autopilot-card">
                <div className="autopilot-card-copy"><p className="eyebrow">HANDS-FREE WORKFLOW</p><h1>Autopilot Mode</h1><p>AI agents automatically research trends, write scripts, render animated 9:16 shorts, and publish to connected accounts with zero manual work.</p><small>Select a cadence, then submit a topic in Create branded short to add recurring runs to the server queue. The scheduler checks due runs every 15 seconds; the toggle alone does not create a job. Render Free services can sleep while idle, delaying unattended runs until the service wakes.</small></div>
                <div className="autopilot-controls">
                  <label className="autopilot-toggle"><input type="checkbox" checked={autopilotEnabled} onChange={(event) => toggleAutopilot(event.target.checked)} /><span className="toggle-track"><span /></span><span><strong>{autopilotEnabled ? 'Enabled' : 'Paused'}</strong><small>Recurring run creation</small></span></label>
                  <div className="schedule-control"><span>Schedule preference</span><div>{[['daily', 'Daily'], ['twice_daily', 'Twice Daily'], ['manual', 'Manual']].map(([value, label]) => <button key={value} type="button" className={autopilotSchedule === value ? 'is-selected' : ''} onClick={() => chooseAutopilotSchedule(value)} aria-pressed={autopilotSchedule === value}>{label}</button>)}</div></div>
                </div>
              </section>
              <ProductionWorkflow job={job} />
              <article id="studio-form" className="panel studio-form-panel automation-create-panel">
                <div className="section-heading"><div><p className="eyebrow">CREATE</p><h2>Create branded short</h2></div><span className={`production-mode ${dryRun ? 'mode-dry-run' : 'mode-live'}`}><i />{dryRun ? 'DRY RUN' : 'LIVE'}</span></div>
                <div id="production-readiness"><ProductionReadiness status={productionStatus} platform={platform} /></div>
                <div className="connected-channels">
                  <div className="connected-channels-heading"><span><strong>Publish targets</strong><small>Select accounts for this handoff, or use Dry Run.</small></span><button type="button" onClick={() => navigateToView('integrations')}>Manage</button></div>
                  {connectedAccounts.filter((account) => account.status === 'connected').length ? (
                    <div className="connected-channel-options">{connectedAccounts.filter((account) => account.status === 'connected').map((account) => {
                      const socialPlatform = SOCIAL_PLATFORMS.find((entry) => entry.id === account.platform);
                      return <label className={`connected-channel-option ${selectedAccountIds.includes(account.id) ? 'is-selected' : ''}`} key={account.id}><input type="checkbox" checked={selectedAccountIds.includes(account.id)} onChange={(event) => setSelectedAccountIds((current) => event.target.checked ? [...current, account.id] : current.filter((id) => id !== account.id))} /><span className={`integration-mark mark-${account.platform}`}>{socialPlatform?.mark || '?'}</span><span><strong>{account.handle}</strong><small>{socialPlatform?.label || account.platform}</small></span><i /></label>;
                    })}</div>
                  ) : <div className="connected-channel-empty"><span>No connected accounts yet. Dry Run remains available and you can copy a completed video URL.</span><button type="button" onClick={() => navigateToView('integrations')}>Connect an account</button></div>}
                  {connectedAccounts.some((account) => account.status === 'expired') && <p className="expired-channel-note">Some accounts expired. Reconnect them in Integrations before selecting.</p>}
                </div>
                <form className="production-form" onSubmit={produce}>
                  <label className="form-field production-niche"><span className="field-label">Topic or creative brief</span><textarea className="text-input topic-input" value={niche} onChange={(event) => setNiche(event.target.value)} maxLength={1000} rows={3} placeholder="Describe any subject, audience, product, or story idea..." required /><span className="character-count">{niche.length}/1000</span></label>
                  <div className="studio-form-row">
                    <label className="form-field"><span className="field-label">Platform</span><select className="text-input" value={platform} onChange={(event) => setPlatform(event.target.value)}>{PRODUCTION_PLATFORMS.map((value) => <option key={value}>{value}</option>)}</select></label>
                    <label className="form-field"><span className="field-label">Language</span><select className="text-input" value={language} onChange={(event) => setLanguage(event.target.value)}><option value="">Default ({productionStatus?.tts_default_language || 'en-US'})</option>{PRODUCTION_LANGUAGES.map((value) => <option key={value}>{value}</option>)}</select></label>
                  </div>
                  <div className="production-options-grid">
                    <label className="form-field"><span className="field-label">Post type</span><select className="text-input" value={postType} onChange={(event) => setPostType(event.target.value)}><option value="video">Video (Faceless)</option><option value="image">Image + Copy</option></select></label>
                    <label className="form-field"><span className="field-label">Genre</span><select className="text-input" value={genre} onChange={(event) => setGenre(event.target.value)}>{CONTENT_GENRES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
                    <label className="form-field"><span className="field-label">Visual style</span><select className="text-input" value={visualStyle} onChange={(event) => setVisualStyle(event.target.value)}>{VISUAL_STYLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
                    {postType === 'video' && <label className="form-field"><span className="field-label">Animation mode</span><select className="text-input" value={animationMode} onChange={(event) => setAnimationMode(event.target.value)}>{ANIMATION_MODES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>}
                    {postType === 'video' && <label className="form-field"><span className="field-label">Format length</span><select className="text-input" value={formatLength} onChange={(event) => setFormatLength(event.target.value)}><option value="short">Short · 30–60 sec · 9:16</option><option value="episode">Episode · 3–8 min · 16:9</option><option value="film">Film · 10–25+ min · 16:9</option></select></label>}
                    <label className="form-field"><span className="field-label">Series mode</span><select className="text-input" value={narrativeMode} onChange={(event) => setNarrativeMode(event.target.value)}><option value="single">Single Post</option><option value="episode">Episode Series</option></select></label>
                  </div>
                  {narrativeMode === 'episode' && <><div className="studio-form-row"><label className="form-field"><span className="field-label">Series name / ID</span><input className="text-input" value={seriesId} onChange={(event) => setSeriesId(event.target.value)} maxLength={128} placeholder="e.g. garden-basics" required /></label><label className="form-field"><span className="field-label">Episode number</span><input className="text-input" type="number" min="1" max="100000" value={episodeNumber} onChange={(event) => setEpisodeNumber(event.target.value)} required /></label></div><label className="form-field world-consistency-field"><span className="field-label">Shared character / world consistency</span><textarea className="text-input topic-input" value={worldConsistency} onChange={(event) => setWorldConsistency(event.target.value)} maxLength={5000} rows={3} placeholder="Recurring characters, setting, visual traits, rules, and ongoing story threads..." /><small>Used as a continuity guide for scripting and scene direction in every episode.</small></label></>}
                  <div className="schedule-editor">
                    <span className="field-label">Schedule timing</span>
                    <div className="schedule-mode-options">{[['manual', 'Post Now'], ['once', 'Schedule Date/Time'], ['daily', 'Daily Slots']].map(([value, label]) => <button key={value} className={scheduleMode === value ? 'is-selected' : ''} type="button" onClick={() => {
                      setScheduleMode(value);
                      if (value === 'manual') setAutopilotSchedule('manual');
                      if (value === 'daily') {
                        setAutopilotEnabled(true);
                        if (autopilotSchedule === 'manual') setAutopilotSchedule('twice_daily');
                      }
                    }} aria-pressed={scheduleMode === value}>{label}</button>)}</div>
                    {scheduleMode === 'once' && <label className="form-field schedule-detail-field"><span className="field-label">Local date & time</span><input className="text-input" type="datetime-local" value={scheduleAt} onChange={(event) => setScheduleAt(event.target.value)} required /></label>}
                    {scheduleMode === 'daily' && <label className="form-field schedule-detail-field"><span className="field-label">Daily slots (HH:MM, comma separated)</span><input className="text-input" value={dailySlots} onChange={(event) => setDailySlots(event.target.value)} placeholder="09:00, 18:00" /></label>}
                    <label className="form-field schedule-timezone"><span className="field-label">Timezone</span><input className="text-input" value={scheduleTimezone} onChange={(event) => setScheduleTimezone(event.target.value)} placeholder="Asia/Kolkata" /></label>
                    <small>{scheduleMode === 'manual' ? 'Start production immediately.' : scheduleMode === 'once' ? 'The server queue will create the production job at this time.' : 'Repeats daily at these local times. Submit this brief to create the recurring server-queue entry; the worker checks due runs every 15 seconds.'}</small>
                  </div>
                  <div className="form-field content-editor">
                    <label className="field-label" htmlFor="post-caption">Editable caption & hashtags</label>
                    <textarea id="post-caption" className="text-input topic-input" value={caption} onChange={(event) => setCaption(event.target.value)} maxLength={5000} rows={3} placeholder="Add or refine the post caption..." />
                    <input className="text-input" aria-label="Hashtags separated by spaces or commas" value={hashtags.join(' ')} onChange={(event) => setHashtags(event.target.value.split(/[\s,]+/).filter(Boolean).slice(0, 30))} placeholder="#gardening #shorts" />
                    <small className="platform-preview-label">{platform} preview</small>
                    <div className="platform-content-preview">{caption.trim() || 'Your caption preview will appear here.'}{hashtags.length > 0 && <span>{hashtags.join(' ')}</span>}</div>
                    <small>{platform === 'LinkedIn' ? 'Professional tone · concise hashtags' : platform === 'Facebook' ? 'Facebook Page / Reels caption' : platform === 'Instagram Reels' ? 'Reels caption with hashtags' : 'Shorts description and hashtags'} · {(caption || '').length}/5000 characters</small>
                  </div>
                  <div className="watermark-preview"><span className="field-label">Video watermark</span><span className="watermark-preview-card"><BrandLogo className="watermark-preview-logo" /><strong>Eaglebytes</strong><small>BRAND MARK</small></span></div>
                  <label className="dry-run-toggle"><input type="checkbox" checked={dryRun} onChange={(event) => setDryRun(event.target.checked)} /><span className="toggle-track"><span /></span><span><strong>Dry Run</strong><small>Turn on to build a preview without publishing</small></span></label>
                  {!dryRun && !liveReady && <p className="production-live-note">Live production needs all providers and this platform enabled.</p>}
                  {error && <div className="production-error" role="alert"><strong>Production status</strong><span>{error}</span></div>}
                  {missing.length > 0 && <div className="production-missing"><strong>Setup required</strong>{missing.map((item) => <p key={item.component}>{item.component}: {item.options?.flatMap((option) => option.missing_env || []).join(', ') || 'configuration required'}</p>)}</div>}
                  <div className="primary-action-wrap">
                    <button className="run-button production-button" type="submit" disabled={busy || viewMode || !niche.trim() || (!dryRun && !liveReady)}>{busy ? <><span className="button-spinner" /> Producing</> : <>Produce short <Icon name="arrow" size={17} /></>}</button>
                    {!busy && (viewMode || !niche.trim() || (!dryRun && !liveReady)) && <small className="primary-action-hint">{viewMode ? 'Unlock live runs to produce content' : !niche.trim() ? 'Enter a topic/brief to enable' : 'Complete production setup or switch to Dry Run'}</small>}
                  </div>
                </form>
              </article>
              <article className="panel scheduled-queue-panel">
                <div className="section-heading"><div><p className="eyebrow">UPCOMING AUTOMATIONS</p><h2>Scheduled Queue</h2></div><span className="queue-count">{scheduledPosts.length} queued</span></div>
                {scheduledPosts.length ? <div className="scheduled-queue-list">{scheduledPosts.map((post) => {
                  const schedule = post.schedule || {};
                  return <div className="scheduled-queue-item" key={post.scheduled_post_id}>
                    <div className="scheduled-queue-copy"><strong>{post.niche || 'Scheduled post'}</strong><span>{post.next_run_at ? new Date(post.next_run_at).toLocaleString() : 'No next run'}</span></div>
                    <div className="scheduled-queue-badges"><span>{post.post_type === 'image' ? 'Image' : 'Video'}</span><span>{post.genre || 'auto'}</span>{post.post_type !== 'image' && <><span>{post.visual_style || 'real_cinematic'}</span><span>{post.animation_mode || 'auto'}</span><span>{post.format_length || 'short'}</span></>}{post.narrative_mode === 'episode' && <span>Episode {post.episode_number || ''}</span>}<span>{post.status}</span>{schedule.timezone && <span>{schedule.timezone}</span>}</div>
                    <div className="scheduled-queue-actions">{post.status === 'paused' ? <button type="button" onClick={() => updateScheduledPost(post, 'resume')}>Resume</button> : ['scheduled', 'queued'].includes(post.status) ? <button type="button" onClick={() => updateScheduledPost(post, 'pause')}>Pause</button> : null}{['scheduled', 'queued', 'paused'].includes(post.status) && <button type="button" onClick={() => updateScheduledPost(post, 'cancel')}>Cancel</button>}</div>
                  </div>;
                })}</div> : <p className="scheduled-queue-empty">No scheduled posts yet. Choose a date/time or daily slots above to add one.</p>}
              </article>
            </>
          )}

          {activeNav === 'planner' && (
            <section className="panel planner-panel">
              <div className="section-heading">
                <div><p className="eyebrow">AUTONOMOUS CONTENT PLANNER</p><h1>Plan your publishing horizon</h1><p>Build a date-aware queue of video and image posts in Asia/Kolkata time.</p></div>
                <span className="planner-timezone-badge"><Icon name="clock" size={13} /> ASIA/KOLKATA · IST</span>
              </div>
              <form className="planner-form" onSubmit={generateSchedulePlan}>
                <div className="planner-brief-row">
                  <label className="form-field"><span className="field-label">Niche or topic</span><textarea className="text-input topic-input" value={niche} onChange={(event) => setNiche(event.target.value)} maxLength={1000} rows={2} placeholder="What should the agents create content about?" required /></label>
                  <div className="form-field planner-platform-field">
                    <span className="field-label">Publishing platforms</span>
                    <div className="planner-platform-options" role="group" aria-label="Publishing platforms">
                      {SOCIAL_PLATFORMS.map(({ label }) => {
                        const selected = plannerPlatforms.includes(label);
                        return <button key={label} type="button" className={selected ? 'is-selected' : ''} aria-pressed={selected} onClick={() => setPlannerPlatforms((current) => selected ? current.filter((item) => item !== label) : [...current, label])}><i />{label}</button>;
                      })}
                    </div>
                  </div>
                </div>
                <div className="studio-form-row">
                  <label className="form-field"><span className="field-label">Visual style</span><select className="text-input" value={visualStyle} onChange={(event) => setVisualStyle(event.target.value)}>{VISUAL_STYLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
                  <label className="form-field"><span className="field-label">Animation mode</span><select className="text-input" value={animationMode} onChange={(event) => setAnimationMode(event.target.value)}>{ANIMATION_MODES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
                </div>
                <div className="planner-control-group">
                  <span className="field-label">Schedule horizon</span>
                  <div className="planner-horizon-options" role="group" aria-label="Schedule horizon">
                    {[
                      ['7', '7 Days'], ['15', '15 Days'], ['30', '30 Days'], ['custom', 'Custom'],
                    ].map(([value, label]) => <button key={value} type="button" className={plannerHorizon === value ? 'is-selected' : ''} onClick={() => setPlannerHorizon(value)} aria-pressed={plannerHorizon === value}>{label}</button>)}
                  </div>
                </div>
                {plannerHorizon === 'custom' && (
                  <div className="planner-custom-controls">
                    <div className="planner-custom-mode" role="group" aria-label="Custom schedule window type">
                      <button type="button" className={plannerCustomMode === 'days' ? 'is-selected' : ''} onClick={() => setPlannerCustomMode('days')} aria-pressed={plannerCustomMode === 'days'}>Day count</button>
                      <button type="button" className={plannerCustomMode === 'range' ? 'is-selected' : ''} onClick={() => setPlannerCustomMode('range')} aria-pressed={plannerCustomMode === 'range'}>Date range</button>
                    </div>
                    {plannerCustomMode === 'days' ? (
                      <div className="planner-date-fields">
                        <label className="form-field"><span className="field-label">Number of days (1–90)</span><input className="text-input" type="number" min="1" max="90" value={plannerCustomDays} onChange={(event) => setPlannerCustomDays(event.target.value)} /></label>
                        <label className="form-field"><span className="field-label">Start date (optional)</span><input className="text-input" type="date" value={plannerStartDate} onChange={(event) => setPlannerStartDate(event.target.value)} /></label>
                      </div>
                    ) : (
                      <div className="planner-date-fields">
                        <label className="form-field"><span className="field-label">Start date</span><input className="text-input" type="date" value={plannerStartDate} onChange={(event) => setPlannerStartDate(event.target.value)} required /></label>
                        <label className="form-field"><span className="field-label">End date</span><input className="text-input" type="date" min={plannerStartDate || undefined} value={plannerEndDate} onChange={(event) => setPlannerEndDate(event.target.value)} required /></label>
                      </div>
                    )}
                    <div className="planner-control-group">
                      <span className="field-label">Posting days</span>
                      <div className="planner-weekday-options" role="group" aria-label="Posting weekdays">
                        {PLANNER_WEEKDAYS.map(([slug, label]) => {
                          const selected = plannerWeekdays.includes(slug);
                          return <button key={slug} type="button" className={selected ? 'is-selected' : ''} aria-pressed={selected} onClick={() => setPlannerWeekdays((current) => selected ? current.filter((day) => day !== slug) : [...current, slug])}>{label}</button>;
                        })}
                      </div>
                    </div>
                    <div className="planner-control-group">
                      <div className="planner-slot-heading"><span className="field-label">Daily time slots · IST</span><button type="button" className="planner-add-slot" onClick={() => setPlannerSlots((current) => [...current, ''])}>+ Add slot</button></div>
                      <div className="planner-slot-list">
                        {plannerSlots.map((slot, index) => <div className="planner-slot-input" key={`slot-${index}`}>
                          <input className="text-input" type="time" value={slot} aria-label={`Time slot ${index + 1} in Asia/Kolkata`} onChange={(event) => setPlannerSlots((current) => current.map((value, slotIndex) => slotIndex === index ? event.target.value : value))} />
                          <button type="button" onClick={() => setPlannerSlots((current) => current.filter((_, slotIndex) => slotIndex !== index))} aria-label={`Remove time slot ${index + 1}`}><Icon name="close" size={13} /></button>
                        </div>)}
                      </div>
                    </div>
                  </div>
                )}
                <div className="planner-control-group">
                  <span className="field-label">Content mix</span>
                  <div className="planner-mix-options" role="group" aria-label="Content types to alternate">
                    {[
                      ['video', 'Video posts'], ['image', 'Image + copy'],
                    ].map(([value, label]) => {
                      const selected = plannerContentMix.includes(value);
                      return <button key={value} type="button" className={selected ? 'is-selected' : ''} aria-pressed={selected} onClick={() => setPlannerContentMix((current) => selected ? current.filter((type) => type !== value) : [...current, value])}><i />{label}</button>;
                    })}
                  </div>
                </div>
                <div className="planner-live-summary" aria-live="polite">
                  <span className="planner-summary-icon"><Icon name="sparkles" size={16} /></span>
                  <div><strong>{plannerWindow.days > 0 && plannerWindow.days <= 90
                    ? `Will schedule ${plannerWindow.postCount} posts (${plannerWindow.mixCounts.video} Video + ${plannerWindow.mixCounts.image} Image) across ${plannerWindow.days} days in IST.`
                    : 'Choose a valid schedule window to preview the plan.'}</strong>
                    <small>{plannerWindow.startDate}{plannerWindow.endDate ? ` → ${plannerWindow.endDate}` : ''} · {plannerSlots.filter(Boolean).length} time slot{plannerSlots.filter(Boolean).length === 1 ? '' : 's'} per selected day</small>
                  </div>
                </div>
                {plannerError && <p className="planner-error" role="alert">{plannerError}</p>}
                {plannerMessage && <p className="planner-message" role="status">{plannerMessage}</p>}
                <div className="primary-action-wrap">
                  <button className="run-button planner-submit" type="submit" disabled={plannerBusy || viewMode || !niche.trim() || !plannerPlatforms.length || plannerWindow.days < 1 || plannerWindow.days > 90 || !plannerWindow.postCount || !plannerContentMix.length}>
                    {plannerBusy ? <><span className="button-spinner" /> Generating schedule</> : <>Generate schedule <Icon name="arrow" size={16} /></>}
                  </button>
                  {!plannerBusy && (viewMode || !niche.trim() || !plannerPlatforms.length || !plannerWindow.postCount) && <small className="primary-action-hint">{viewMode ? 'Unlock live runs to generate a schedule' : !niche.trim() ? 'Enter a topic/brief to enable' : !plannerPlatforms.length ? 'Select a platform to enable' : 'Choose at least one posting day and time slot'}</small>}
                </div>
              </form>
              <div className="planner-queue-preview">
                <div className="section-heading"><div><p className="eyebrow">PLANNED CONTENT</p><h2>Upcoming queue</h2></div><span className="queue-count">{scheduledPosts.length} queued</span></div>
                {scheduledPosts.length ? <div className="scheduled-queue-list">{scheduledPosts.slice(0, 8).map((post) => <div className="scheduled-queue-item" key={post.scheduled_post_id}>
                  <div className="scheduled-queue-copy"><strong>{post.niche || 'Scheduled post'}</strong><span>{post.next_run_at ? new Date(post.next_run_at).toLocaleString() : 'No next run'}</span></div>
                  <div className="scheduled-queue-badges"><span>{post.post_type === 'image' ? 'Image' : 'Video'}</span><span>{post.platform}</span><span>{post.status}</span></div>
                  <div className="scheduled-queue-actions">{post.status === 'paused' ? <button type="button" onClick={() => updateScheduledPost(post, 'resume')}>Resume</button> : ['scheduled', 'queued'].includes(post.status) ? <button type="button" onClick={() => updateScheduledPost(post, 'pause')}>Pause</button> : null}{['scheduled', 'queued', 'paused'].includes(post.status) && <button type="button" onClick={() => updateScheduledPost(post, 'cancel')}>Cancel</button>}</div>
                </div>)}</div> : <p className="scheduled-queue-empty">Your generated plan will appear here. Existing scheduled posts are included.</p>}
              </div>
            </section>
          )}

          {activeNav === 'agents' && (
            <section className="panel agent-operations-panel">
              <div className="section-heading"><div><p className="eyebrow">MULTI-AGENT OPERATIONS</p><h1>AI Agents</h1><p>Live status and execution telemetry from the selected production run.</p></div><span className="agent-run-context">{job ? `${job.is_showcase ? 'Sample' : `Job #${job.job_id}`} · ${job.status}` : 'Waiting for first run'}</span></div>
              <AgentStatusTable job={job} />
              <div className="agent-operations-footer"><span>Agent trace updates as the active job is polled.</span><button className="button button-quiet" type="button" onClick={() => navigateToView('automation')}>Open workflow <Icon name="arrow" size={14} /></button></div>
            </section>
          )}

          {activeNav === 'integrations' && (
            <section className="panel integrations-hub">
              <div className="section-heading"><div><p className="eyebrow">INTEGRATIONS HUB</p><h1>Connected social accounts</h1><p>Connect publishing destinations. Credentials remain encrypted on the backend.</p></div><span className="integration-security-note"><Icon name="check" size={13} /> OAuth tokens encrypted</span></div>
              {integrationMessage && <p className="integration-notice">{integrationMessage}</p>}
              {integrationError && integrationError !== loadError && <p className="integration-error" role="alert">{integrationError}</p>}
              <div className="integration-platform-grid">{SOCIAL_PLATFORMS.map((platformItem) => <IntegrationPlatformCard key={platformItem.id} platform={platformItem} accounts={connectedAccounts} platformStatus={integrationPlatforms.find((item) => item.platform === platformItem.id)} busyKey={integrationBusy} onConnect={connectAccount} onRefresh={refreshAccount} onDisconnect={disconnectAccount} />)}</div>
              <p className="integration-footnote">YouTube Shorts · Instagram Reels · Facebook · LinkedIn</p>
            </section>
          )}

          <footer className="dashboard-footer"><span><BrandLogo className="footer-logo" /> Eaglebytes Video Studio</span><span>Make ideas move.</span></footer>
        </main>
        <nav className="studio-dock" aria-label="Quick navigation">
          {STUDIO_DOCK_ITEMS.map((item) => (
            <button key={item.view} type="button" className={activeNav === item.view ? 'is-active' : ''} aria-current={activeNav === item.view ? 'page' : undefined} onClick={() => navigateToView(item.view)}><Icon name={item.icon} size={15} /><span>{item.label}</span></button>
          ))}
        </nav>
      </div>
      {settingsOpen && <SettingsModal token={token} onClose={() => setSettingsOpen(false)} onSave={saveToken} />}
      {metricsOpen && job && <MetricUpdateModal job={job} token={token} onClose={() => setMetricsOpen(false)} onSave={saveMetrics} onUnauthorized={() => { setMetricsOpen(false); setViewMode(true); setError('Reconnect your access token to update metrics.'); }} />}
    </div>
  );
}

function LegacyApp() {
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

export default function App() {
  return <CompactStudio />;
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
