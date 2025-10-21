export class BodyCleaner {
  static nullIfEmpty(value: any): any {
    if (value === undefined || value === null) return null;
    if (typeof value === 'string' && value.trim() === '') return null;
    return value;
  }

  static normalizeArray(values: string[] | undefined | null): string[] {
    if (!values || values.length === 0) return [];
    const normalized = values
      .map(v => BodyCleaner.slugify(v))
      .filter(Boolean);
    return normalized.length ? normalized : [];
  }

  static slugify(str: string): string {
    return str
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9\s]/g, '');
  }
}