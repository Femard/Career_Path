export interface Point {
  x: number;
  y: number;
}

/**
 * Generates a sinuous SVG path string through an array of points.
 * Uses cubic bezier curves for smooth, organic-looking path.
 */
export function buildSinuousPath(points: Point[]): string {
  if (points.length === 0) return '';
  if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;

  let path = `M ${points[0].x} ${points[0].y}`;

  for (let i = 1; i < points.length; i++) {
    const prev = points[i - 1];
    const curr = points[i];
    const dx = curr.x - prev.x;

    // Control points for smooth cubic bezier
    const cp1x = prev.x + dx * 0.5;
    const cp1y = prev.y;
    const cp2x = curr.x - dx * 0.5;
    const cp2y = curr.y;

    path += ` C ${cp1x} ${cp1y}, ${cp2x} ${cp2y}, ${curr.x} ${curr.y}`;
  }

  return path;
}

/**
 * Calculates waypoints for career events on a sinuous horizontal road.
 * Events alternate between top and bottom lanes to create a winding effect.
 */
export function computeEventWaypoints(
  eventCount: number,
  canvasWidth: number,
  canvasHeight: number,
  paddingX = 80,
  amplitude = 80
): Point[] {
  if (eventCount === 0) return [];

  const usableWidth = canvasWidth - paddingX * 2;
  const centerY = canvasHeight / 2;
  const points: Point[] = [];

  for (let i = 0; i < eventCount; i++) {
    const t = eventCount === 1 ? 0.5 : i / (eventCount - 1);
    const x = paddingX + t * usableWidth;

    // Sinusoidal vertical displacement
    const phase = (i / Math.max(eventCount - 1, 1)) * Math.PI * 2.5;
    const y = centerY + Math.sin(phase) * amplitude;

    points.push({ x, y });
  }

  return points;
}

/**
 * Computes waypoints for an objective path branching from the last event.
 * Steps go rightward with alternating vertical offsets.
 */
export function computeObjectiveWaypoints(
  startPoint: Point,
  stepCount: number,
  canvasWidth: number,
  canvasHeight: number,
  objectiveIndex: number,
  paddingX = 80,
  stepSpacing = 160
): Point[] {
  if (stepCount === 0) return [startPoint];

  const centerY = canvasHeight / 2;
  const branchOffset = (objectiveIndex % 3 - 1) * 70; // -70, 0, or +70
  const points: Point[] = [startPoint];

  for (let i = 1; i <= stepCount; i++) {
    const x = Math.min(startPoint.x + i * stepSpacing, canvasWidth - paddingX / 2);
    const phase = (i / (stepCount + 1)) * Math.PI * 1.5 + objectiveIndex * 1.2;
    const y = centerY + branchOffset + Math.sin(phase) * 60;
    points.push({ x, y });
  }

  return points;
}

/** Returns the total approximate length of an SVG path for dash animations */
export function approximatePathLength(points: Point[]): number {
  let len = 0;
  for (let i = 1; i < points.length; i++) {
    const dx = points[i].x - points[i - 1].x;
    const dy = points[i].y - points[i - 1].y;
    len += Math.sqrt(dx * dx + dy * dy) * 1.2; // 1.2 factor for bezier curves
  }
  return len;
}

export interface CertMarker extends Point {
  id: string;
  label: string;
  status: 'in_progress' | 'obtained';
  date?: string | null;
}

export function computeCertificationMarkers(
  items: {
    id: string;
    label: string;
    status: 'in_progress' | 'obtained';
    year: number;
    date?: string | null;
  }[],
  eventPoints: Point[],
  eventYears: number[],
  canvasHeight: number
): CertMarker[] {
  const y = canvasHeight - 24;
  const obtained = items
    .filter((item) => item.status === 'obtained')
    .sort((a, b) => a.year - b.year);
  const inProgress = items.filter((item) => item.status === 'in_progress');

  const pairs =
    eventPoints.length >= 2 && eventYears.length === eventPoints.length
      ? eventPoints
          .map((pt, i) => ({ year: eventYears[i], x: pt.x }))
          .sort((a, b) => a.year - b.year)
      : null;

  const interpolateX = (year: number): number => {
    if (!pairs) return 80;
    if (year <= pairs[0].year) return pairs[0].x;
    const last = pairs[pairs.length - 1];
    if (year >= last.year) return last.x;
    for (let i = 0; i < pairs.length - 1; i++) {
      const a = pairs[i];
      const b = pairs[i + 1];
      if (year >= a.year && year <= b.year) {
        if (b.year === a.year) return a.x;
        const t = (year - a.year) / (b.year - a.year);
        return a.x + t * (b.x - a.x);
      }
    }
    return last.x;
  };

  const markers: CertMarker[] = [];
  let prevX: number | null = null;

  obtained.forEach((item, i) => {
    let x = pairs ? interpolateX(item.year) : 80 + i * 36;
    if (prevX !== null && x < prevX + 28) {
      x = prevX + 28;
    }
    prevX = x;
    markers.push({
      id: item.id,
      label: item.label,
      status: item.status,
      date: item.date,
      x,
      y,
    });
  });

  const lastEventX = eventPoints.length > 0 ? eventPoints[eventPoints.length - 1].x : 80;
  const startInProgressX =
    prevX !== null ? Math.max(lastEventX + 40, prevX + 28) : lastEventX + 40;

  inProgress.forEach((item, i) => {
    markers.push({
      id: item.id,
      label: item.label,
      status: item.status,
      date: item.date,
      x: startInProgressX + i * 36,
      y,
    });
  });

  return markers;
}
