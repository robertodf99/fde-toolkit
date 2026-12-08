import type { Area, Edge, FlowStep, Payload, TwinNode } from '../data';
import { radius as nodeRadius, labelSize as fontSize, labelFont as font, dashPattern, flowFrame, visibleAreas, type Box } from './logic';
export interface DrawState {
  data: Payload; nodes: TwinNode[]; edges: Edge[]; areas: Map<string,Area>;
  neighbours: Map<string,Set<string>>; selected: TwinNode|null; hovered: TwinNode|null;
  flow: FlowStep[]; flowPosition: number|null; query: string; sizing: string;
  degreeMin: number; degreeMax: number; labelMode: string; showArrows: boolean; showClouds: boolean;
  scale: number; tx: number; ty: number; width: number; height: number; dpr: number;
}
export function draw(ctx: CanvasRenderingContext2D, state: DrawState) {
  const {data,nodes,edges,areas,neighbours,selected,hovered,flow,flowPosition,query,sizing,
    degreeMin,degreeMax,labelMode,showArrows,showClouds,scale,tx,ty,width,height,dpr} = state;
  const radius = (n: TwinNode) => nodeRadius(n,sizing,degreeMin,degreeMax);
  const labelSize = (n: TwinNode) => fontSize(radius(n));
  const labelFont = (n: TwinNode, zoom=1) => font(radius(n),zoom);
  const frame = flowFrame(flow,flowPosition,edges);
  const emphasis = (n: TwinNode) => flow.length ? frame.nodeIds.has(n.id) : !(hovered||selected) || !!neighbours.get((hovered||selected)!.id)?.has(n.id);

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);
  ctx.translate(tx, ty); ctx.scale(scale, scale);
  const focus = hovered || selected;
  const {active: activeEdges, earlier: earlierEdges, badges} = frame;
  const groups = visibleAreas(nodes,areas,showClouds);
  ctx.globalAlpha = focus ? .035 : .10;
  for (const group of groups.values()) {
    for (const n of group.members) ctx.drawImage(group.area.sprite!, n.x - 140, n.y - 140, 280, 280);
  }
  const edgeAlpha = Math.max(.22, Math.min(.78, .78 * Math.sqrt(160 / Math.max(1, edges.length))));
  // Edges and nodes each have one drawing pass; all geometry stays on canvas.
  for (const e of edges) {
    const a = e.source, b = e.target, bright = emphasis(a) && emphasis(b);
    const active = activeEdges.has(e), earlier = earlierEdges.has(e);
    ctx.globalAlpha = flow.length ? (active ? 1 : earlier ? .25 : .035) : bright ? (focus ? .9 : edgeAlpha) : .035;
    ctx.strokeStyle = ctx.fillStyle = active ? '#ffffff' : data.edgeColours[e.core] || '#888894';
    ctx.lineWidth = (active ? 3.5 : bright && focus ? 1.8 : 1.15) / Math.sqrt(scale);
    const pattern = dashPattern(e.core);
    ctx.setLineDash(pattern.map(length => length / scale));
    ctx.lineCap = e.core === 'part_of' ? 'round' : 'butt';
    ctx.beginPath();
    if (a === b) {
      const r = radius(a);
      ctx.arc(a.x + r, a.y - r, r * 1.4, .3, Math.PI * 1.9);
    } else { ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); }
    ctx.stroke();
    if ((showArrows || active) && a !== b) {
      const angle = Math.atan2(b.y - a.y, b.x - a.x), r = radius(b) + 2;
      const x = b.x - Math.cos(angle) * r, y = b.y - Math.sin(angle) * r;
      const s = active ? Math.max(radius(b) * .8, 8 / Math.sqrt(scale)) : 5 / Math.sqrt(scale);
      ctx.beginPath(); ctx.moveTo(x, y);
      ctx.lineTo(x - Math.cos(angle - .45) * s, y - Math.sin(angle - .45) * s);
      ctx.lineTo(x - Math.cos(angle + .45) * s, y - Math.sin(angle + .45) * s);
      ctx.closePath(); ctx.fill();
    }
  }
  ctx.setLineDash([]);
  ctx.lineCap = 'butt';
  for (const n of nodes) {
    const bright = emphasis(n), r = radius(n);
    ctx.globalAlpha = bright ? 1 : .12;
    ctx.fillStyle = data.colours[n.core] || '#a3a3b0';
    ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, Math.PI * 2); ctx.fill();
    if (n === selected || n === hovered) {
      ctx.strokeStyle = n === selected ? '#ededf0' : '#9a9aa3'; ctx.lineWidth = 1.5 / scale;
      ctx.beginPath(); ctx.arc(n.x, n.y, r + 4 / scale, 0, Math.PI * 2); ctx.stroke();
    }
  }
  drawLabels(drawAreaLabels(groups));
  for (const {edge, positions} of badges.values()) {
    const a = edge.source, b = edge.target;
    let x = a === b ? a.x + radius(a) * 2 : (a.x + b.x) / 2;
    let y = a === b ? a.y - radius(a) * 2 : (a.y + b.y) / 2;
    const label = positions.join(', ');
    ctx.font = '600 ' + (12 / scale) + 'px -apple-system, BlinkMacSystemFont, sans-serif';
    const badgeRadius = Math.max(11 / scale, ctx.measureText(label).width / 2 + 4 / scale);
    if (a !== b) {
      const length = Math.hypot(b.x - a.x, b.y - a.y), r = Math.max(radius(a), radius(b));
      const head = Math.max(r * .8, 8 / Math.sqrt(scale));
      // Move short-edge badges off the line so their opaque background cannot cover an arrowhead.
      if (length / 2 - r - 2 - head <= badgeRadius) {
        const angle = Math.atan2(b.y - a.y, b.x - a.x), offset = badgeRadius + head * Math.sin(.45) + 2 / scale;
        x -= Math.sin(angle) * offset; y += Math.cos(angle) * offset;
      }
    }
    ctx.globalAlpha = 1; ctx.fillStyle = '#141418';
    ctx.beginPath(); ctx.arc(x, y, badgeRadius, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#ffffff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(label, x, y);
  }
  ctx.globalAlpha = 1;
function drawAreaLabels(groups: ReturnType<typeof visibleAreas>) {
  const placed: Box[] = [];
  ctx.font = '600 ' + (13 / scale) + 'px -apple-system, BlinkMacSystemFont, sans-serif';
  ctx.globalAlpha = hovered || selected ? .4 : .9;
  const center = nodes.length ? nodes.reduce((sum, n) => ({x: sum.x + n.x / nodes.length, y: sum.y + n.y / nodes.length}), {x: 0, y: 0}) : {x: 0, y: 0};
  for (const group of groups.values()) {
    const area = group.area;
    let dx = area.x - center.x, dy = area.y - center.y;
    let length = Math.hypot(dx, dy);
    if (length < 1e-6) { dx = group.x - center.x; dy = group.y - center.y; length = Math.hypot(dx, dy); }
    if (length < 1e-6) { dx = 0; dy = -1; length = 1; }
    dx /= length; dy /= length;
    const px = -dy, py = dx;
    const projections = group.members.map(n => (n.x - area.x) * dx + (n.y - area.y) * dy + radius(n)).sort((a, b) => a - b);
    const extent = projections[Math.ceil(projections.length * .9) - 1];
    const side = (group.x - area.x) * px + (group.y - area.y) * py;
    const x = area.x + dx * (extent + 24 / scale) + px * side;
    const y = area.y + dy * (extent + 24 / scale) + py * side;
    if (Math.abs(dx) > Math.abs(dy)) {
      ctx.textAlign = dx > 0 ? 'left' : 'right'; ctx.textBaseline = 'middle';
    } else {
      ctx.textAlign = 'center'; ctx.textBaseline = dy > 0 ? 'top' : 'bottom';
    }
    const metrics = ctx.measureText(area.name);
    const anchorX = x * scale + tx, anchorY = y * scale + ty;
    placed.push({left: anchorX - metrics.actualBoundingBoxLeft * scale - 4,
      right: anchorX + metrics.actualBoundingBoxRight * scale + 4,
      top: anchorY - metrics.actualBoundingBoxAscent * scale - 4,
      bottom: anchorY + metrics.actualBoundingBoxDescent * scale + 4});
    ctx.fillStyle = area.colour; ctx.fillText(area.name, x, y);
  }
  return placed;
}
function drawLabels(placed: Box[]) {
  if (labelMode === 'off') return;
  const priority = (n: TwinNode) => n === selected ? 3 : n === hovered ? 2 : query ? 1 : 0;
  const candidates = [...nodes].sort((a, b) => priority(b) - priority(a) || radius(b) - radius(a));
  ctx.textAlign = 'center'; ctx.textBaseline = 'top'; ctx.fillStyle = '#c9c6d2';
  for (const n of candidates) {
    const r = radius(n);
    if (labelMode === 'auto' && !priority(n) && r * scale < 9 && scale < 1.5) continue;
    ctx.font = labelFont(n, scale);
    const w = ctx.measureText(n.label).width * scale, h = labelSize(n) * Math.sqrt(scale) * 1.25;
    const x = n.x * scale + tx, y = (n.y + r) * scale + ty + 6;
    const box = {left: x - w / 2 - 3, right: x + w / 2 + 3, top: y - 3, bottom: y + h + 3};
    if (box.right < 0 || box.left > width || box.bottom < 0 || box.top > height) continue;
    // Both modes suppress overlaps. Always considers every node; Auto favours hubs.
    if (placed.some(b => box.left < b.right && box.right > b.left && box.top < b.bottom && box.bottom > b.top)) continue;
    placed.push(box);
    ctx.globalAlpha = emphasis(n) ? 1 : .12;
    ctx.fillText(n.label, n.x, n.y + r + 6 / scale);
  }
}
}
