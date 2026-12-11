import React, { useMemo, useState } from 'react';
import { BookOpen, Search } from 'lucide-react';
import { DOC_ARTICLES } from '../data/mockDatabase';

export const DocumentationView: React.FC = () => {
  const [search, setSearch] = useState('');
  const [selectedSlug, setSelectedSlug] = useState(DOC_ARTICLES[0].slug);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return DOC_ARTICLES;
    return DOC_ARTICLES.filter(
      (a) =>
        a.title.toLowerCase().includes(q) ||
        a.section.toLowerCase().includes(q) ||
        a.content.toLowerCase().includes(q)
    );
  }, [search]);

  const current =
    filtered.find((a) => a.slug === selectedSlug) ?? filtered[0] ?? DOC_ARTICLES[0];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 h-full p-2.5">
      <aside className="lg:col-span-4 bg-[#212121] border border-[#3a3a3a] rounded p-2.5 flex flex-col gap-2">
        <div className="text-xs font-semibold text-white flex items-center gap-1.5 border-b border-[#333] pb-1.5">
          <BookOpen className="w-4 h-4 text-[#87cefa]" /> Документация комплекса
        </div>
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-[#777] absolute left-2 top-2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Поиск по справке..."
            className="w-full bg-[#191919] border border-[#444] rounded pl-7 pr-2 py-1 text-xs"
          />
        </div>
        <div className="flex-1 overflow-auto border border-[#333] rounded bg-[#181818] divide-y divide-[#252525]">
          {filtered.map((a) => (
            <button
              key={a.slug}
              type="button"
              onClick={() => setSelectedSlug(a.slug)}
              className={`w-full text-left px-3 py-2 text-xs cursor-pointer ${
                a.slug === current.slug ? 'bg-[#29435c] text-white' : 'hover:bg-[#222]'
              }`}
            >
              <div className="text-[10px] text-[#87cefa] uppercase">{a.section}</div>
              <div className="font-medium mt-0.5">{a.title}</div>
            </button>
          ))}
        </div>
      </aside>

      <section className="lg:col-span-8 bg-[#212121] border border-[#3a3a3a] rounded p-4 overflow-auto">
        <div className="text-[11px] text-[#87cefa] uppercase tracking-wider">
          {current.section}
        </div>
        <h2 className="text-base font-semibold text-white mt-0.5 pb-2 mb-3 border-b border-[#333]">
          {current.title}
        </h2>
        <div className="text-xs leading-relaxed text-[#d2d2d2] whitespace-pre-wrap">
          {current.content}
        </div>
      </section>
    </div>
  );
};
