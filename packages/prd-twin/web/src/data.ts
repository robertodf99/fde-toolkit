import type { SimulationNodeDatum } from 'd3-force';
export interface FlowStep { from: string; to: string; kind: string; core: string; label: string; paths?: string[] }
export interface TwinNode extends SimulationNodeDatum {
  id: string; name: string; kind: string; core: string; domain: string | null; description: string;
  technology?: string; area?: string; flow?: FlowStep[]; synthetic?: boolean;
  x: number; y: number; degree: number; label: string; labelWidth: number;
}
export interface Edge { source: TwinNode; target: TwinNode; kind: string; core: string }
export interface Area { id: string; name: string; colour: string; x: number; y: number; sprite?: HTMLCanvasElement }
export type AgentId = 'claude' | 'codex';
export interface ChatConfig { defaultAgent:AgentId; agents:{id:AgentId;available:boolean}[] }
export interface Payload {
  profile: string; nodes: TwinNode[]; edges: {source: string; target: string; kind: string; core: string}[];
  areas: Omit<Area, 'x' | 'y'>[]; colours: Record<string,string>; edgeColours: Record<string,string>;
  chat?: ChatConfig;
}
export function readData(): Payload {
  const data: Payload = JSON.parse(document.getElementById('twin-data')!.textContent!);
  for (const n of data.nodes) Object.assign(n, {x: NaN, y: NaN, degree: 0, label: n.name.length > 36 ? n.name.slice(0,35) + '…' : n.name, labelWidth: 0});
  return data;
}
