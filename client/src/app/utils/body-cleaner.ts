export class BodyCleaner {
  static nullIfEmpty(value: any): any {
    if (value === undefined || value === null) return null;
    if (typeof value === 'string' && value.trim() === '') return null;
    return value;
  }

  static normalizeArray(values: string[] | undefined | null): string[] | null {
    if (!values || values.length === 0) return null;
    const normalized = values
      .map(v => BodyCleaner.slugify(v))
      .filter(Boolean);
    return normalized.length ? normalized : null;
  }

  static slugify(str: string): string {
    return str
      .toLowerCase()
      .trim()
      .replace(/\s+/g, '-')
      .replace(/[^a-z0-9\-]/g, '');
  }
}
