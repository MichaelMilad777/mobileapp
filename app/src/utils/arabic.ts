/** Search form of an Arabic string: no spaces or diacritics, and common letter variants unified. */
export function normalizeArabic(text: string): string {
  return text
    .replace(/[\s\u0640\u064B-\u065F\u0670]/g, '')
    .replace(/[أإآٱ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .toLowerCase();
}
