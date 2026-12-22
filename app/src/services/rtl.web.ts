/** I18nManager does nothing on web: the document direction mirrors the layout. */
export function forceRtl(): void {
  if (typeof document === 'undefined') return;
  document.documentElement.dir = 'rtl';
  document.documentElement.lang = 'ar';
}
