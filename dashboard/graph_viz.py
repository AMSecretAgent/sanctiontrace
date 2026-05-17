"""Render entity neighborhoods with vanilla SVG — guaranteed to render, QYUDAL aesthetic."""
import json

SVG_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: 100%; height: 100%; }
  body {
    background: #07091a;
    font-family: 'JetBrains Mono', monospace;
    color: #e4e6eb;
    overflow: hidden;
  }
  #header {
    padding: 14px 22px;
    background: linear-gradient(180deg, rgba(7,9,26,0.98), rgba(7,9,26,0.3));
    position: absolute;
    top: 0; left: 0; right: 0;
    z-index: 10;
    display: flex;
    align-items: center;
    gap: 16px;
    font-size: 10.5px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    font-weight: 500;
  }
  .live-dot {
    width: 8px; height: 8px;
    background: #00ff88;
    border-radius: 50%;
    box-shadow: 0 0 12px #00ff88, 0 0 4px #00ff88;
    animation: pulse 1.6s ease-in-out infinite;
  }
  @keyframes pulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.4; transform: scale(1.4); }
  }
  .stat { color: #6ea8fe; font-weight: 700; }
  .stat-label { color: #5a6478; margin-right: 7px; font-weight: 400; }
  .pipe { color: #2a3142; margin: 0 4px; }
  #viz {
    width: 100%;
    height: 100%;
    display: block;
    background:
      radial-gradient(ellipse at 50% 60%, rgba(255, 107, 157, 0.08) 0%, transparent 60%),
      radial-gradient(ellipse at 30% 30%, rgba(110, 168, 254, 0.06) 0%, transparent 50%),
      #07091a;
  }
  #grid {
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(110, 168, 254, 0.03) 1px, transparent 1px),
      linear-gradient(90deg, rgba(110, 168, 254, 0.03) 1px, transparent 1px);
    background-size: 38px 38px;
    pointer-events: none;
    mask-image: radial-gradient(ellipse at center, black 30%, transparent 90%);
  }
  #footer {
    position: absolute;
    bottom: 12px; left: 22px; right: 22px;
    font-size: 9.5px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #5a6478;
    display: flex;
    justify-content: space-between;
    pointer-events: none;
    z-index: 5;
  }
  .node-circle { transition: stroke-width 0.2s, filter 0.3s; }
  .node-label { user-select: none; pointer-events: none; }
</style>
</head>
<body>
<div id="header">
  <span class="live-dot"></span>
  <span style="color:#00ff88;font-weight:700;">LIVE</span>
  <span class="pipe">|</span>
  <span style="color:#94a3b8;">TIGERGRAPH SANCTIONTRACE 2-HOP</span>
  <span style="margin-left:auto;"><span class="stat-label">center</span><span class="stat">__CENTER_LABEL__</span></span>
  <span class="pipe">|</span>
  <span><span class="stat-label">entities</span><span class="stat">__N_NODES__</span></span>
  <span class="pipe">|</span>
  <span><span class="stat-label">edges</span><span class="stat">__N_EDGES__</span></span>
</div>
<div id="grid"></div>
<svg id="viz" xmlns="http://www.w3.org/2000/svg"></svg>
<div id="footer">
  <span>hover for tooltip - radial layout - sanctions trace v1</span>
  <span>SANCTIONTRACE.GRAPH.V1</span>
</div>

<script>
const data = __DATA_JSON__;
const svg = document.getElementById('viz');
const NS = 'http://www.w3.org/2000/svg';

function el(tag, attrs) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  return e;
}

function render() {
  // Clear and reset
  while (svg.firstChild) svg.removeChild(svg.firstChild);

  const W = svg.clientWidth || window.innerWidth;
  const H = svg.clientHeight || window.innerHeight;
  const cx = W / 2;
  const cy = H / 2;
  const R = Math.min(W, H) * 0.36;

  // Defs - filters + gradients
  const defs = el('defs', {});
  defs.innerHTML = `
    <filter id="pinkGlow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="10" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="blueGlow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <radialGradient id="pinkGrad" cx="50%" cy="50%">
      <stop offset="0%" stop-color="#ffb3d1"/>
      <stop offset="100%" stop-color="#ff6b9d"/>
    </radialGradient>
    <radialGradient id="blueGrad" cx="50%" cy="50%">
      <stop offset="0%" stop-color="#bfd5ff"/>
      <stop offset="100%" stop-color="#6ea8fe"/>
    </radialGradient>
  `;
  svg.appendChild(defs);

  // Position nodes
  const center = data.nodes.find(n => n.type === 'center');
  const neighbors = data.nodes.filter(n => n.type === 'neighbor');
  center.x = cx; center.y = cy;
  neighbors.forEach((n, i) => {
    const a = (i / neighbors.length) * Math.PI * 2 - Math.PI / 2;
    n.x = cx + Math.cos(a) * R;
    n.y = cy + Math.sin(a) * R;
  });
  const allNodes = [center, ...neighbors];
  const byId = {};
  allNodes.forEach(n => { byId[n.id] = n; });

  // Edges
  const linkG = el('g', {});
  svg.appendChild(linkG);
  data.edges.forEach(e => {
    const a = byId[e.from], b = byId[e.to];
    if (!a || !b) return;
    linkG.appendChild(el('line', {
      x1: a.x, y1: a.y, x2: b.x, y2: b.y,
      stroke: '#3a4866',
      'stroke-width': 1.2 + (e.weight || 1) * 0.5,
      'stroke-opacity': 0.55
    }));
  });

  // Pulse ring
  const pulse = el('circle', {
    cx: cx, cy: cy, r: 45,
    fill: 'none', stroke: '#ff6b9d', 'stroke-width': 2,
    'stroke-opacity': 0.6
  });
  svg.appendChild(pulse);
  let phase = 0;
  setInterval(() => {
    phase = (phase + 0.025) % 1;
    pulse.setAttribute('r', 45 + phase * 55);
    pulse.setAttribute('stroke-opacity', 0.6 * (1 - phase));
  }, 30);

  // Nodes
  const nodeG = el('g', {});
  svg.appendChild(nodeG);
  allNodes.forEach(n => {
    const isC = n.type === 'center';
    const r = isC ? 42 : 22 + (n.weight || 1) * 3;
    const circ = el('circle', {
      cx: n.x, cy: n.y, r: r,
      fill: isC ? 'url(#pinkGrad)' : 'url(#blueGrad)',
      stroke: isC ? '#ffb3d1' : '#bfd5ff',
      'stroke-width': 2, 'stroke-opacity': 0.7,
      filter: isC ? 'url(#pinkGlow)' : 'url(#blueGlow)',
      class: 'node-circle',
      style: 'cursor:pointer'
    });
    circ.addEventListener('mouseenter', () => {
      circ.setAttribute('stroke-width', 4);
      circ.setAttribute('stroke-opacity', 1);
    });
    circ.addEventListener('mouseleave', () => {
      circ.setAttribute('stroke-width', 2);
      circ.setAttribute('stroke-opacity', 0.7);
    });
    const title = el('title', {});
    title.textContent = n.id;
    circ.appendChild(title);
    nodeG.appendChild(circ);
  });

  // Labels
  const labelG = el('g', {});
  svg.appendChild(labelG);
  allNodes.forEach(n => {
    const isC = n.type === 'center';
    const r = isC ? 42 : 22 + (n.weight || 1) * 3;
    const t = el('text', {
      x: n.x,
      y: isC ? n.y + 4 : n.y + r + 18,
      'font-family': 'JetBrains Mono, monospace',
      'font-size': isC ? 13 : 10.5,
      'font-weight': isC ? 700 : 500,
      fill: isC ? '#ffffff' : '#e4e6eb',
      'text-anchor': 'middle',
      'paint-order': 'stroke',
      stroke: '#07091a',
      'stroke-width': 3,
      class: 'node-label'
    });
    t.textContent = n.label;
    labelG.appendChild(t);
  });
}

// Initial render
if (document.readyState === 'complete' || document.readyState === 'interactive') {
  setTimeout(render, 50);
} else {
  document.addEventListener('DOMContentLoaded', () => setTimeout(render, 50));
}

// Re-render on resize
window.addEventListener('resize', render);
</script>
</body>
</html>
"""


def render_graph_html(graph_data, height_px=620):
    nodes = graph_data["nodes"]
    edges = graph_data["edges"]
    center_label = next((n["label"] for n in nodes if n["type"] == "center"), "—")

    payload = {"nodes": nodes, "edges": edges}

    html = SVG_TEMPLATE
    html = html.replace("__DATA_JSON__", json.dumps(payload, default=str))
    html = html.replace("__CENTER_LABEL__", center_label.upper())
    html = html.replace("__N_NODES__", str(len(nodes)))
    html = html.replace("__N_EDGES__", str(len(edges)))
    return html