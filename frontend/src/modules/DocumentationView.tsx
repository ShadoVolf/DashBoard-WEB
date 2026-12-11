import React, { useEffect, useMemo, useState } from 'react';
import { BookOpen, Search } from 'lucide-react';
import { docsApi, DocArticleDto } from '../api/docs';

interface SectionGroup {
  section: string;
  articles: { id: number; slug: string; title: string }[];
}

/** Контент статьи: маркеры [[img:PLACEHOLDER]] → <img src=URL>, остальное — текст. */
const ArticleBody: React.FC<{ article: DocArticleDto }> = ({ article }) => {
  const urls = useMemo(
    () => Object.fromEntries(article.images.map((img) => [img.placeholder, img])),
    [article.images]
  );
  const parts = article.content.split(/(\[\[img:[A-Za-z0-9_\-.]+\]\])/g);
  return (
    <div className="text-xs leading-relaxed text-[#d2d2d2] whitespace-pre-wrap">
      {parts.map((part, i) => {
        const m = part.match(/^\[\[img:([A-Za-z0-9_\-.]+)\]\]$/);
        if (!m) return <React.Fragment key={i}>{part}</React.Fragment>;
        const img = urls[m[1]];
        if (!img) {
          return (
            <React.Fragment key={i}>
              <span className="text-[#f0c05a]">[картинка «{m[1]}» отсутствует]</span>
            </React.Fragment>
          );
        }
        return (
          <span key={i} className="block my-2">
            <img
              src={img.url}
              alt={img.caption || m[1]}
              className="max-w-full h-auto rounded border border-[#333] bg-[#141414]"
            />
            {img.caption && <span className="block text-[10px] text-[#888] mt-1">{img.caption}</span>}
          </span>
        );
      })}
    </div>
  );
};

export const DocumentationView: React.FC = () => {
  const [search, setSearch] = useState('');
  const [sections, setSections] = useState<SectionGroup[] | null>(null);
  const [selectedSlug, setSelectedSlug] = useState<string>('');
  const [article, setArticle] = useState<DocArticleDto | null>(null);

  // дерево разделов: серверный поиск по заголовку/разделу/тексту
  useEffect(() => {
    let cancelled = false;
    const timer = window.setTimeout(() => {
      docsApi
        .list(search.trim())
        .then((data) => {
          if (cancelled) return;
          const tree = data.sections.map((s) => ({
            section: s.section,
            articles: s.articles.map((a) => ({ id: a.id, slug: a.slug, title: a.title })),
          }));
          setSections(tree);
          setSelectedSlug((prev) => {
            const flat = tree.flatMap((s) => s.articles);
            if (prev && flat.some((a) => a.slug === prev)) return prev;
            return flat[0]?.slug ?? '';
          });
        })
        .catch(() => setSections([]));
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [search]);

  useEffect(() => {
    if (!selectedSlug) {
      setArticle(null);
      return;
    }
    docsApi
      .article(selectedSlug)
      .then(setArticle)
      .catch(() => setArticle(null));
  }, [selectedSlug]);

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
          {(sections ?? []).map((s) => (
            <div key={s.section}>
              <div className="px-3 pt-2 pb-1 text-[10px] uppercase tracking-wider text-[#7a9ab5]">
                {s.section}
              </div>
              {s.articles.map((a) => (
                <button
                  key={a.slug}
                  type="button"
                  onClick={() => setSelectedSlug(a.slug)}
                  className={`w-full text-left px-3 py-2 text-xs cursor-pointer ${
                    a.slug === selectedSlug ? 'bg-[#29435c] text-white' : 'hover:bg-[#222] text-[#ccc]'
                  }`}
                >
                  <div className="font-medium mt-0.5">{a.title}</div>
                </button>
              ))}
            </div>
          ))}
          {sections !== null && sections.length === 0 && (
            <div className="px-3 py-3 text-xs text-[#888]">Ничего не найдено.</div>
          )}
          {sections === null && (
            <div className="px-3 py-3 text-xs text-[#888]">Загрузка справки с сервера…</div>
          )}
        </div>
      </aside>

      <section className="lg:col-span-8 bg-[#212121] border border-[#3a3a3a] rounded p-4 overflow-auto">
        {article ? (
          <>
            <div className="text-[11px] text-[#87cefa] uppercase tracking-wider">{article.section}</div>
            <h2 className="text-base font-semibold text-white mt-0.5 pb-2 mb-3 border-b border-[#333]">
              {article.title}
            </h2>
            <ArticleBody article={article} />
          </>
        ) : (
          <div className="text-xs text-[#888]">Выберите статью слева.</div>
        )}
      </section>
    </div>
  );
};
