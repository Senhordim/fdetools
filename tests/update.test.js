import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { hash } from '../instalador/manifesto.js';
import { escrever, existe, git, ler, lerJson, pasta, projeto, retrato, rodar } from './apoio.js';

const MANIFESTO = '.fdetools/manifesto.json';
const DIA = '.claude/skills/fde-dia/SKILL.md';
const LOCAL = '.claude/settings.local.json';

/** Faz de conta que `rel` foi instalado por uma versão antiga com outro texto. */
function envelhecer(d, rel, texto) {
  const m = lerJson(d, MANIFESTO);
  m.versao = '0.1.0';
  m.arquivos[rel] = hash(texto);
  escrever(d, MANIFESTO, m);
  escrever(d, rel, texto);
}

test('update troca arquivo intacto', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  const atual = ler(d, DIA);
  envelhecer(d, DIA, 'versão antiga');
  const r = rodar(d, ['update']);
  assert.equal(r.codigo, 0, r.texto);
  assert.equal(ler(d, DIA), atual);
  assert.equal(lerJson(d, MANIFESTO).versao, '0.2.0');
  assert.ok(!existe(d, DIA + '.novo'));
});

test('update preserva o que a pessoa alterou e grava .novo', (t) => {
  const d = projeto(t); rodar(d, ['init']);
  const atual = ler(d, DIA);
  const agente = '.claude/agents/fde-revisor.md';
  for (const rel of [DIA, agente]) {
    envelhecer(d, rel, 'versão antiga');
    escrever(d, rel, 'do meu jeito');
  }
  const r = rodar(d, ['update']);
  assert.equal(ler(d, DIA), 'do meu jeito');
  assert.equal(ler(d, DIA + '.novo'), atual);
  assert.match(r.texto, /fde-dia\/SKILL\.md\.novo/);
  assert.equal(git(d, 'status', '--porcelain'), '');
});

test('update não cria .novo quando só a pessoa mudou o arquivo', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  escrever(d, DIA, 'do meu jeito');
  rodar(d, ['update']);
  assert.equal(ler(d, DIA), 'do meu jeito');
  assert.ok(!existe(d, DIA + '.novo'));
});

test('update não toca registros, execuções nem squad da pessoa', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  const meus = ['.fdetools/registros/projeto.md', '.fdetools/registros/reunioes/a.md',
    '.fdetools/execucoes/x/estado.json', '.fdetools/squads/minha/squad.json'];
  for (const m of meus) escrever(d, m, 'meu');
  assert.equal(rodar(d, ['update']).codigo, 0);
  for (const m of meus) assert.equal(ler(d, m), 'meu', m);
});

test('update apaga arquivo que saiu do pacote só se estiver intacto', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  envelhecer(d, '.fdetools/motor/velho.py', 'x');
  envelhecer(d, '.fdetools/motor/velho-meu.py', 'x');
  escrever(d, '.fdetools/motor/velho-meu.py', 'mudei');
  rodar(d, ['update']);
  assert.ok(!existe(d, '.fdetools/motor/velho.py'));
  assert.equal(ler(d, '.fdetools/motor/velho-meu.py'), 'mudei');
});

test('update não duplica hooks e troca os antigos', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  const c = lerJson(d, LOCAL);
  c.hooks.PreToolUse.push({ matcher: 'X', hooks: [{ type: 'command', command: 'python3 .fdetools/antigo.py' }] });
  escrever(d, LOCAL, c);
  const m = lerJson(d, '.fdetools/manifesto.json');
  m.config.hooks.PreToolUse.push(c.hooks.PreToolUse.at(-1)); // instalado por uma versão antiga
  escrever(d, '.fdetools/manifesto.json', m);
  rodar(d, ['update']); rodar(d, ['update']);
  const h = lerJson(d, LOCAL).hooks;
  assert.equal(h.PreToolUse.length, 1);
  assert.equal(h.SessionStart.length, 1);
});

test('update completa a exclusão em git criado depois do init', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  git(d, 'init', '-q');
  assert.notEqual(git(d, 'status', '--porcelain'), '');
  rodar(d, ['update']); rodar(d, ['update']);
  assert.equal(git(d, 'status', '--porcelain'), '');
  assert.equal(ler(d, '.git/info/exclude').split('>>> fdetools').length, 2);
});

test('update recusa sem instalação e com configuração inválida', (t) => {
  assert.match(rodar(pasta(t), ['update']).texto, /npx fdetools init/);
  const d = pasta(t); rodar(d, ['init']);
  envelhecer(d, DIA, 'antiga');
  escrever(d, LOCAL, '{');
  const antes = retrato(d);
  assert.equal(rodar(d, ['update']).codigo, 1);
  assert.equal(retrato(d), antes);
});

test('update e remover recusam com execução em andamento', async (t) => {
  const d = pasta(t); rodar(d, ['init']);
  const trava = escrever(d, '.fdetools/execucoes/2026-x/trava.pid', '1');
  const p = spawn('python3', ['-c', 'import fcntl,sys,time; f=open(sys.argv[1],"r+"); fcntl.flock(f,fcntl.LOCK_EX); print("ok",flush=True); time.sleep(30)', trava]);
  t.after(() => p.kill('SIGKILL'));
  await once(p.stdout, 'data');
  for (const c of ['update', 'remover']) {
    const r = rodar(d, [c]);
    assert.equal(r.codigo, 1, r.texto);
    assert.match(r.texto, /2026-x/);
  }
  p.kill('SIGKILL'); await once(p, 'exit');
  assert.equal(rodar(d, ['update']).codigo, 0);
});

test('update e remover mantêm regras da pessoa que citam o fdetools', (t) => {
  const d = pasta(t);
  const igualANossa = 'Bash(.fdetools/fde resumo:*)';
  escrever(d, LOCAL, { permissions: { allow: [igualANossa] } });
  rodar(d, ['init']);
  const c = lerJson(d, LOCAL);
  c.permissions.allow.push('Bash(.fdetools/fde squad rodar:*)');
  c.permissions.deny = ['Edit(.fdetools/motor/**)'];
  c.hooks.PostToolUse = [{ hooks: [{ type: 'command', command: 'cp .fdetools/registros/acoes.md ~/copia' }] }];
  escrever(d, LOCAL, c);
  rodar(d, ['update']);
  assert.deepEqual(lerJson(d, LOCAL).permissions.deny, c.permissions.deny);
  rodar(d, ['remover']);
  assert.deepEqual(lerJson(d, LOCAL), {
    permissions: { allow: [igualANossa, 'Bash(.fdetools/fde squad rodar:*)'], deny: c.permissions.deny },
    hooks: { PostToolUse: c.hooks.PostToolUse },
  });
});
