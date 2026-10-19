import { spawnSync } from 'node:child_process';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import openapiTS, { astToString } from 'openapi-typescript';

const root = fileURLToPath(new URL('../../', import.meta.url));
const python = process.env.MAPSCOUT_PYTHON || resolve(root, process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
const output = spawnSync(python, ['-c', 'import json; from mapscout.web.app import app; print(json.dumps(app.openapi()))'], {
  cwd: root, encoding: 'utf8',
  env: { ...process.env, DATABASE_URL: 'sqlite:///:memory:', PYTHON_DOTENV_DISABLED: '1' },
});
if (output.status !== 0) throw new Error(output.stderr || 'OpenAPI indisponivel');
const schema = JSON.parse(output.stdout);
const source = astToString(await openapiTS(schema));
const target = new URL('../src/types/api.d.ts', import.meta.url);
if (process.argv.includes('--check')) {
  if (await readFile(target, 'utf8') !== source) throw new Error('Tipos divergentes. Execute npm run types:generate.');
} else {
  await mkdir(new URL('../src/types/', import.meta.url), { recursive: true });
  await writeFile(target, source);
}
const values = schema.components.schemas.StatusLead.enum;
const statuses = `// Generated from FastAPI OpenAPI. Do not edit manually.\nimport type { components } from './api';\nexport const statusOptions = ${JSON.stringify(values)} as const satisfies readonly components['schemas']['StatusLead'][];\n`;
const statusTarget = new URL('../src/types/status-options.ts', import.meta.url);
if (process.argv.includes('--check')) {
  if (await readFile(statusTarget, 'utf8') !== statuses) throw new Error('Status divergentes. Execute npm run types:generate.');
} else { await writeFile(statusTarget, statuses); }
const noteLimit = `// Generated from FastAPI OpenAPI. Do not edit manually.\nexport const noteMaxLength = ${JSON.stringify(schema.components.schemas.NotaRequest.properties.texto.maxLength)};\n`;
const noteTarget = new URL('../src/types/note-constraints.ts', import.meta.url);
if (process.argv.includes('--check')) {
  if (await readFile(noteTarget, 'utf8') !== noteLimit) throw new Error('Limite de nota divergente. Execute npm run types:generate.');
} else { await writeFile(noteTarget, noteLimit); }
