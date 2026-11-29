'use client';

import { CertMarker } from '@/lib/svg-utils';

interface CertificationMarkersProps {
  markers: CertMarker[];
}

export default function CertificationMarkers({ markers }: CertificationMarkersProps) {
  if (markers.length === 0) return null;

  return (
    <g>
      {markers.map((m) => {
        const truncated = m.label.length > 18 ? `${m.label.slice(0, 17)}…` : m.label;
        const title =
          m.status === 'obtained'
            ? `${m.label} — obtenue${m.date ? ` le ${m.date}` : ''}`
            : `${m.label} — en cours${m.date ? ` depuis ${m.date}` : ''}`;

        return (
          <g key={m.id}>
            <title>{title}</title>
            <rect
              x={m.x - 5}
              y={m.y - 5}
              width={10}
              height={10}
              transform={`rotate(45 ${m.x} ${m.y})`}
              fill={m.status === 'obtained' ? '#34d399' : 'transparent'}
              stroke={m.status === 'in_progress' ? '#fbbf24' : '#0a0a0f'}
              strokeWidth={1.5}
              strokeDasharray={m.status === 'in_progress' ? '3 2' : undefined}
            />
            <text
              x={m.x}
              y={m.y + 16}
              textAnchor="middle"
              fontSize={9}
              fill="#94a3b8"
              fontFamily="'Inter', sans-serif"
            >
              {truncated}
            </text>
          </g>
        );
      })}
    </g>
  );
}
