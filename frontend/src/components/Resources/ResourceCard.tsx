'use client';

import { ResourceItem, SOURCE_LABELS } from '@/types/resources';

const SOURCE_STYLES: Record<string, string> = {
  youtube: 'bg-red-500/10 text-red-400 border-red-500/20',
  arxiv: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
  adzuna: 'bg-sky-500/10 text-sky-400 border-sky-500/20',
  llm: 'bg-violet-500/10 text-violet-400 border-violet-500/20',
};

interface ResourceCardProps {
  item: ResourceItem;
  isSaved: boolean;
  onToggleSave: () => void;
}

export default function ResourceCard({ item, isSaved, onToggleSave }: ResourceCardProps) {
  const costEstimate = item.extra?.costEstimate as string | undefined;

  return (
    <div className="flex gap-2 bg-slate-800/60 rounded-lg p-2.5 border border-slate-700/50 group">
      {item.thumbnailUrl && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={item.thumbnailUrl}
          alt=""
          className="w-16 h-12 object-cover rounded flex-shrink-0"
        />
      )}
      <div className="flex-1 min-w-0">
        {item.url ? (
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-white hover:text-blue-400 transition-colors font-medium line-clamp-2"
            title={item.title}
          >
            {item.title} ↗
          </a>
        ) : (
          <p className="text-xs text-white font-medium line-clamp-2">{item.title}</p>
        )}
        <div className="flex items-center gap-1.5 mt-1 flex-wrap">
          <span
            className={`text-[10px] px-1.5 py-0.5 rounded border font-mono ${
              SOURCE_STYLES[item.source] ?? 'bg-slate-700/50 text-slate-400 border-slate-600/50'
            }`}
          >
            {SOURCE_LABELS[item.source] ?? item.source}
          </span>
          {item.author && (
            <span className="text-[10px] text-slate-500 truncate max-w-32">{item.author}</span>
          )}
          {costEstimate && <span className="text-[10px] text-emerald-400">{costEstimate}</span>}
        </div>
        {item.description && (
          <p className="text-[10px] text-slate-600 mt-1 line-clamp-2">{item.description}</p>
        )}
      </div>
      <button
        onClick={onToggleSave}
        className={`self-start text-sm flex-shrink-0 transition-colors ${
          isSaved ? 'text-amber-400' : 'text-slate-700 hover:text-amber-400'
        }`}
        title={isSaved ? 'Retirer des enregistrés' : 'Enregistrer'}
      >
        {isSaved ? '★' : '☆'}
      </button>
    </div>
  );
}
