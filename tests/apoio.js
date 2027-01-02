import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const REPO = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const BIN = path.join(REPO, 'bin/fdetools.js');

export function pasta(t) {
  const d = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'proj eto ç ')));
  t.after(() => fs.rmSync(d, { recursive: true, force: true }));
  return d;
}

export function git(d, ...args) {
  return execFileSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', ...args],
    { cwd: d, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
}

export function escrever(d, rel, texto) {
  const p = path.join(d, rel);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, typeof texto === 'string' ? texto : JSON.stringify(texto, null, 2));
  return p;
}

export const ler = (d, rel) => fs.readFileSync(path.join(d, rel), 'utf8');
export const lerJson = (d, rel) => JSON.parse(ler(d, rel));
export const existe = (d, rel) => fs.existsSync(path.join(d, rel));

/** Projeto git com um commit; `arquivos` extras entram no commit. */
export function projeto(t, arquivos = {}) {
  const d = pasta(t);
  git(d, 'init', '-q');
  for (const [rel, texto] of Object.entries({ 'src/app.py': 'print(1)\n', ...arquivos })) escrever(d, rel, texto);
  git(d, 'add', '-Af'); // -f: o gitignore global da máquina não deve interferir
  git(d, 'commit', '-qm', 'inicio');
  return d;
}

export function rodar(d, args, opcoes = {}) {
  const env = { ...(opcoes.env ?? process.env), LC_ALL: opcoes.idioma ?? 'pt_BR.UTF-8' };
  const r = spawnSync(process.execPath, [BIN, ...args], { cwd: d, encoding: 'utf8', ...opcoes, env });
  return { codigo: r.status, texto: r.stdout + r.stderr };
}

/** Hash de tudo o que existe na pasta, para provar que nada mudou. */
export function retrato(d) {
  const linhas = fs.readdirSync(d, { recursive: true }).sort()
    .filter((r) => !r.startsWith('.git' + path.sep) || r.includes(path.join('info', 'exclude')))
    .map((r) => {
      const p = path.join(d, r);
      return fs.statSync(p).isDirectory() ? r : r + createHash('sha256').update(fs.readFileSync(p)).digest('hex');
    });
  return linhas.join('\n');
}

/** PATH só com os programas indicados, mais os extras escritos à mão. */
export function caminhoCom(t, programas, extras = {}) {
  const d = pasta(t);
  for (const p of programas) {
    if (p === 'python3') { // o atalho do pyenv não funciona fora do PATH original
      const real = execFileSync('python3', ['-c', 'import sys; print(sys.executable)'], { encoding: 'utf8' }).trim();
      fs.writeFileSync(path.join(d, p), `#!/bin/sh\nexec "${real}" "$@"\n`, { mode: 0o755 });
      continue;
    }
    fs.symlinkSync(execFileSync('/usr/bin/which', [p], { encoding: 'utf8' }).trim(), path.join(d, p));
  }
  for (const [nome, corpo] of Object.entries(extras)) {
    fs.writeFileSync(path.join(d, nome), corpo, { mode: 0o755 });
  }
  return d;
}
