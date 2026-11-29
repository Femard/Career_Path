'use client';

import { TrajectoryNode } from '@/types/trajectories';

interface StarMapProps {
  nodes: TrajectoryNode[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

const CENTER = 160;
const RADII = {
  hop1: 70,
  hop2: 115,
  ai: 145,
};

function truncateLabel(label: string, maxLen = 14): string {
  if (label.length <= maxLen) return label;
  return `${label.slice(0, maxLen)}…`;
}

export function layoutNodes(
  nodes: TrajectoryNode[]
): Record<string, { x: number; y: number }> {
  const pos: Record<string, { x: number; y: number }> = {};
  const angles: Record<string, number> = {};

  const current = nodes.find((n) => n.kind === 'current' || n.hops === 0);
  if (current) {
    pos[current.id] = { x: CENTER, y: CENTER };
  }

  const hop1 = nodes.filter((n) => n.hops === 1);
  hop1.forEach((node, idx) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * idx) / Math.max(hop1.length, 1);
    angles[node.id] = angle;
    pos[node.id] = {
      x: CENTER + RADII.hop1 * Math.cos(angle),
      y: CENTER + RADII.hop1 * Math.sin(angle),
    };
  });

  const hop2ByParent: Record<string, TrajectoryNode[]> = {};
  nodes
    .filter((n) => n.hops === 2)
    .forEach((node) => {
      const pid = node.parentId ?? current?.id ?? '';
      if (!hop2ByParent[pid]) hop2ByParent[pid] = [];
      hop2ByParent[pid].push(node);
    });

  Object.entries(hop2ByParent).forEach(([pid, siblings]) => {
    const parentAngle = angles[pid] ?? -Math.PI / 2;
    siblings.forEach((node, idx) => {
      const offset =
        siblings.length === 1
          ? 0
          : -0.35 + (0.7 * idx) / (siblings.length - 1);
      const angle = parentAngle + offset;
      pos[node.id] = {
        x: CENTER + RADII.hop2 * Math.cos(angle),
        y: CENTER + RADII.hop2 * Math.sin(angle),
      };
    });
  });

  const aiOutside = nodes.filter(
    (n) => n.kind === 'ai_target' && n.hops === null
  );
  aiOutside.forEach((node, idx) => {
    const angle =
      -Math.PI / 2 + Math.PI / 7 + (2 * Math.PI * idx) / Math.max(aiOutside.length, 1);
    pos[node.id] = {
      x: CENTER + RADII.ai * Math.cos(angle),
      y: CENTER + RADII.ai * Math.sin(angle),
    };
  });

  return pos;
}

function salaryColor(
  avg: number | undefined,
  minAvg: number,
  maxAvg: number
): string {
  if (avg === undefined || !Number.isFinite(avg)) return '#475569';
  const span = maxAvg - minAvg;
  const t = span > 0 ? Math.max(0, Math.min(1, (avg - minAvg) / span)) : 0.5;
  const hue = Math.round(210 - t * 60);
  return `hsl(${hue}, 70%, 55%)`;
}

export default function StarMap({ nodes, selectedId, onSelect }: StarMapProps) {
  const positions = layoutNodes(nodes);
  const salaryAvgs = nodes
    .map((n) => n.salary.value?.avg)
    .filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
  const minAvg = salaryAvgs.length > 0 ? Math.min(...salaryAvgs) : 0;
  const maxAvg = salaryAvgs.length > 0 ? Math.max(...salaryAvgs) : 0;

  return (
    <div className="bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 space-y-2">
      <svg viewBox="0 0 320 320" className="w-full">
        {/* Cercles guides */}
        <circle
          cx={CENTER}
          cy={CENTER}
          r={RADII.hop1}
          fill="none"
          className="stroke-slate-800"
          strokeWidth={1}
        />
        <circle
          cx={CENTER}
          cy={CENTER}
          r={RADII.hop2}
          fill="none"
          className="stroke-slate-800"
          strokeWidth={1}
        />
        <circle
          cx={CENTER}
          cy={CENTER}
          r={RADII.ai}
          fill="none"
          className="stroke-slate-800"
          strokeWidth={1}
          strokeDasharray="3 3"
        />

        {/* Liens parent → enfant */}
        {nodes.map((node) => {
          if (!node.parentId) return null;
          const from = positions[node.parentId];
          const to = positions[node.id];
          if (!from || !to) return null;
          const isAiEdge = node.kind === 'ai_target' && node.hops === null;
          return (
            <line
              key={`edge-${node.id}`}
              x1={from.x}
              y1={from.y}
              x2={to.x}
              y2={to.y}
              stroke="#334155"
              strokeWidth={1}
              strokeDasharray={isAiEdge ? '3 3' : undefined}
            />
          );
        })}

        {/* Nœuds */}
        {nodes.map((node) => {
          const p = positions[node.id];
          if (!p) return null;
          const isCurrent = node.kind === 'current';
          const isSelected = node.id === selectedId;
          const isAiTarget =
            node.kind === 'ai_target' || node.aiTargetTitles.length > 0;
          const radius = isCurrent ? 9 : node.hops === 1 ? 7 : 6;
          const fill = salaryColor(node.salary.value?.avg, minAvg, maxAvg);
          const stroke = isSelected
            ? '#ffffff'
            : isAiTarget
              ? '#f59e0b'
              : '#0f172a';
          const strokeWidth = isSelected ? 2.5 : isAiTarget ? 1.8 : 1;

          return (
            <g
              key={node.id}
              onClick={() => onSelect(node.id)}
              className="cursor-pointer"
            >
              <title>{node.label}</title>
              <circle
                cx={p.x}
                cy={p.y}
                r={radius}
                fill={fill}
                stroke={stroke}
                strokeWidth={strokeWidth}
              />
              <text
                x={p.x}
                y={p.y + radius + 9}
                textAnchor="middle"
                fontSize={8}
                fill={isSelected ? '#f8fafc' : '#94a3b8'}
              >
                {truncateLabel(node.label)}
              </text>
            </g>
          );
        })}
      </svg>

      <p className="text-[10px] text-slate-400 leading-snug text-center">
        distance = nb de sauts ROME · couleur = salaire moyen (Adzuna) · gris = non disponible · contour ambre = cible IA
      </p>
    </div>
  );
}
