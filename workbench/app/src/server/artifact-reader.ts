import { readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';

export type JsonRow = Record<string, unknown>;
export function row(value: unknown): JsonRow | null {
  return value && typeof value === 'object' && !Array.isArray(value) ? value as JsonRow : null;
}
export const numberOf = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? value : null;
export const stringOf = (value: unknown) => typeof value === 'string' && value.trim() ? value : null;
export const stringsOf = (value: unknown) => Array.isArray(value) ? value.filter((s): s is string => typeof s === 'string') : [];

export function splitCsv(line: string) {
  const values: string[] = [];
  let value = '', quoted = false;
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index];
    if (char === '"' && quoted && line[index + 1] === '"') {
      value += '"';
      index += 1;
    } else if (char === '"') quoted = !quoted;
    else if (char === ',' && !quoted) {
      values.push(value.trim());
      value = '';
    } else value += char;
  }
  values.push(value.trim());
  return values;
}

export function isoDay(value: unknown) {
  const date = stringOf(value)?.replace(/^(\d{4})(\d\d)(\d\d)$/, '$1-$2-$3');
  if (!date || !/^\d{4}-\d\d-\d\d$/.test(date) || !Number.isFinite(Date.parse(date))) return null;
  return new Date(date).toISOString().slice(0, 10) === date ? date : null;
}

export async function artifact(root: string, path: string) {
  try {
    return row(JSON.parse((await readFile(join(root, path), 'utf8')).replace(/^\uFEFF/, '')));
  } catch { return null; }
}

export async function names(root: string, path: string, directory = false) {
  try {
    return (await readdir(join(root, path), { withFileTypes: true }))
      .filter(entry => directory ? entry.isDirectory() : entry.isFile()).map(entry => entry.name).sort().reverse();
  } catch { return []; }
}
