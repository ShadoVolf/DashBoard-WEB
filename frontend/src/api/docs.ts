/** Клиент встроенной документации: /api/docs (issue #22). */

import { apiGet } from './client';

export interface DocListItem {
  id: number;
  slug: string;
  section: string;
  title: string;
  sortOrder: number;
}

export interface DocsTree {
  count: number;
  sections: { section: string; count: number; articles: DocListItem[] }[];
}

export interface DocImage {
  placeholder: string;
  caption: string;
  mimeType: string;
  url: string;
}

export interface DocArticleDto {
  id: number;
  slug: string;
  section: string;
  title: string;
  content: string;
  sortOrder: number;
  images: DocImage[];
  imagesUsed: string[];
}

export const docsApi = {
  /** Дерево разделов со статьями; search — по заголовку/разделу/тексту. */
  list: (search = ''): Promise<DocsTree> =>
    apiGet(`/api/docs${search ? `?search=${encodeURIComponent(search)}` : ''}`),

  /** Статья по slug: контент + картинки (маркеры [[img:PLACEHOLDER]]). */
  article: (slug: string): Promise<DocArticleDto> =>
    apiGet(`/api/docs/${slug}`),
};
