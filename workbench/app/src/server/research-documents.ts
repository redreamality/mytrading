import { open } from 'node:fs/promises';
import { join } from 'node:path';
import type { ResearchDocument } from '../contracts/evidence';
import { isoDay, names } from './artifact-reader.ts';

async function preview(root: string, path: string) {
  const file = await open(join(root, path), 'r');
  try {
    const { buffer, bytesRead } = await file.read(Buffer.alloc(2048));
    return buffer.toString('utf8', 0, bytesRead).trim().split(/\r?\n/);
  } finally { await file.close(); }
}

export async function researchIndex(root: string, date: string | null): Promise<ResearchDocument[]> {
  const documents: ResearchDocument[] = [];
  const directories = ['docs/research', 'research', 'research/rq1', 'research/rq2', 'research/rq3', 'artifacts/research'];
  const output = 'research/rq2/output';
  for (const name of await names(root, output, true)) {
    if (isoDay(name)) directories.push(`${output}/${name}`);
  }
  if (date) directories.push(`artifacts/automation/sync/${date.replaceAll('-', '')}`);
  for (const dir of directories) {
    const files = (await names(root, dir)).filter(file => file.endsWith('.md'));
    for (let i = 0; i < files.length; i += 16) {
      await Promise.all(files.slice(i, i + 16).map(async file => {
        const path = `${dir}/${file}`;
        const lines = await preview(root, path).catch(() => []);
        if (!lines.length) return;
        const title = lines.find(line => line.startsWith('# '))?.slice(2) || file;
        const date = isoDay(path.match(/(?:^|\D)(\d{4}-?\d\d-?\d\d)(?!\d)/)?.[1]);
        const excerpt = lines.filter(line => !line.startsWith('#')).join(' ').trim().slice(0, 240);
        documents.push({ path, title, date, excerpt });
      }));
    }
  }
  return documents.sort((a, b) => (b.date ?? '').localeCompare(a.date ?? '') || a.path.localeCompare(b.path));
}
