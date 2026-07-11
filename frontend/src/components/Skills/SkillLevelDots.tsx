'use client';

interface SkillLevelDotsProps {
  level: number;
  targetLevel?: number | null;
  onChange?: (level: number) => void;
}

// 5 points cliquables : plein = niveau actuel, anneau = niveau cible
export default function SkillLevelDots({ level, targetLevel, onChange }: SkillLevelDotsProps) {
  return (
    <div className="flex items-center gap-1">
      {[1, 2, 3, 4, 5].map((n) => {
        const isCurrent = n <= level;
        const isTarget = targetLevel != null && n <= targetLevel && n > level;
        return (
          <button
            key={n}
            type="button"
            onClick={onChange ? () => onChange(n) : undefined}
            disabled={!onChange}
            className={`w-2.5 h-2.5 rounded-full transition-colors ${
              isCurrent
                ? 'bg-blue-400'
                : isTarget
                ? 'border border-blue-400/60 bg-transparent'
                : 'bg-slate-700'
            } ${onChange ? 'hover:scale-125 cursor-pointer' : ''}`}
            title={`Niveau ${n}`}
          />
        );
      })}
    </div>
  );
}
