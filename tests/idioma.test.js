import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { hash } from '../instalador/manifesto.js';
import { REPO, caminhoCom, escrever, existe, ler, lerJson, pasta, retrato, rodar } from './apoio.js';

const MANIFESTO = '.fdetools/manifesto.json';
const REGRAS = '.fdetools/regras.md';
const idioma = (d) => lerJson(d, MANIFESTO).idioma;
const emIngles = (d) => /Nothing leaves without approval/.test(ler(d, REGRAS));

test('o idioma segue o sistema, e inglês é o padrão', (t) => {
  for (const [sistema, esperado] of [['pt_BR.UTF-8', 'pt-BR'], ['pt_PT.UTF-8', 'pt-BR'], ['en_US.UTF-8', 'en'], ['es_ES.UTF-8', 'en'], ['C', 'en']]) {
    const d = pasta(t);
    const r = rodar(d, ['init'], { idioma: sistema });
    assert.equal(r.codigo, 0, r.texto);
    assert.equal(idioma(d), esperado, sistema);
    assert.equal(emIngles(d), esperado === 'en');
    assert.match(r.texto, esperado === 'en' ? /Next step/ : /Próximo passo/);
  }
});

test('--lang escolhe, e update mantém', (t) => {
  const d = pasta(t);
  assert.match(rodar(d, ['init', '--lang', 'en']).texto, /Next step/);
  assert.match(rodar(d, ['update']).texto, /fdetools updated/);
  assert.equal(idioma(d), 'en');
  const e = pasta(t);
  rodar(e, ['init', '--lang=pt-br'], { idioma: 'en_US.UTF-8' });
  assert.equal(idioma(e), 'pt-BR');
});

test('--lang inválido ou sem valor não escreve nada', (t) => {
  const d = pasta(t); const antes = retrato(d);
  for (const args of [['--lang', 'fr'], ['--lang'], ['--lang=']]) {
    const r = rodar(d, ['init', ...args]);
    assert.equal(r.codigo, 1, r.texto);
    assert.match(r.texto, /en.*pt-BR/);
    assert.equal(retrato(d), antes);
  }
});

test('update --lang troca os textos e preserva os registros', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  escrever(d, '.fdetools/registros/projeto.md', 'meu');
  escrever(d, '.claude/skills/fde-day/SKILL.md', 'do meu jeito');
  const r = rodar(d, ['update', '--lang', 'en']);
  assert.equal(r.codigo, 0, r.texto);
  assert.equal(idioma(d), 'en'); assert.ok(emIngles(d));
  assert.equal(ler(d, '.fdetools/registros/projeto.md'), 'meu');
  assert.equal(ler(d, '.claude/skills/fde-day/SKILL.md'), 'do meu jeito');
  assert.ok(existe(d, '.claude/skills/fde-day/SKILL.md.novo'));
  assert.ok(!existe(d, '.fdetools/squads/discovery/passos/lacunas.md') && !existe(d, '.fdetools/squads/discovery/passos/escopo.md'));
  assert.ok(existe(d, '.fdetools/squads/discovery/passos/scope.md'));
});

test('nomes antigos do instalador continuam valendo', (t) => {
  const d = pasta(t);
  assert.equal(rodar(d, ['init', '--compartilhar']).codigo, 0);
  assert.equal(lerJson(d, MANIFESTO).modo, 'compartilhado');
  assert.equal(rodar(d, ['remover']).codigo, 0);
  assert.doesNotMatch(rodar(d, ['--help']).texto, /remover|--compartilhar/);
});

/** Faz a instalação parecer a 0.2.0: sem idioma, com skill e squad de nome antigo. */
function antiga(d) {
  rodar(d, ['init']);
  const m = lerJson(d, MANIFESTO);
  m.versao = '0.2.0'; delete m.idioma;
  for (const [novo, velho] of [['.claude/skills/fde-day', '.claude/skills/fde-dia'], ['.fdetools/squads/incident', '.fdetools/squads/incidente'],
    ['.fdetools/squads/delivery', '.fdetools/squads/entrega']]) {
    fs.renameSync(path.join(d, novo), path.join(d, velho));
    for (const rel of Object.keys(m.arquivos).filter((r) => r.startsWith(novo + '/'))) {
      m.arquivos[rel.replace(novo, velho)] = m.arquivos[rel]; delete m.arquivos[rel];
    }
  }
  const local = '.claude/settings.local.json';
  const c = lerJson(d, local);
  for (const alvo of [c, m.config]) {
    alvo.hooks.SessionStart[0].hooks[0].command = alvo.hooks.SessionStart[0].hooks[0].command.replace(' session ', ' sessao ');
    alvo.permissions.allow = ['Bash(.fdetools/fde resumo:*)'];
  }
  escrever(d, local, c); escrever(d, MANIFESTO, m);
}

test('update da 0.2.0: fica em português, com os nomes novos', (t) => {
  const d = pasta(t); antiga(d);
  const r = rodar(d, ['update'], { idioma: 'en_US.UTF-8' });
  assert.equal(r.codigo, 0, r.texto);
  assert.equal(idioma(d), 'pt-BR');
  assert.match(r.texto, /fdetools atualizado: 0\.2\.0/);
  for (const velho of ['.claude/skills/fde-dia', '.fdetools/squads/incidente', '.fdetools/squads/entrega']) assert.ok(!existe(d, velho), velho);
  for (const novo of ['.claude/skills/fde-day/SKILL.md', '.fdetools/squads/incident/squad.json']) assert.ok(existe(d, novo), novo);
  const c = lerJson(d, '.claude/settings.local.json');
  assert.equal(c.hooks.SessionStart.length, 1);
  assert.match(c.hooks.SessionStart[0].hooks[0].command, / session /);
  assert.ok(!c.permissions.allow.includes('Bash(.fdetools/fde resumo:*)'));
});

test('squad antiga que a pessoa alterou fica inteira', (t) => {
  const d = pasta(t); antiga(d);
  const alterado = '.fdetools/squads/incidente/passos/relatorio.md';
  escrever(d, alterado, 'do meu jeito');
  const r = rodar(d, ['update']);
  assert.equal(ler(d, alterado), 'do meu jeito');
  for (const f of ['squad.json', 'passos/critica.md', 'passos/codigo.md']) assert.ok(existe(d, `.fdetools/squads/incidente/${f}`), f);
  assert.ok(!existe(d, '.fdetools/squads/entrega'));
  assert.match(r.texto, /squads\/incidente\//);
  rodar(d, ['update']); // daqui em diante ela é da pessoa
  assert.ok(existe(d, '.fdetools/squads/incidente/squad.json'));
});

test('trocar de idioma não troca uma squad que a pessoa alterou', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  const s = '.fdetools/squads/discovery/';
  const antes = ler(d, `${s}squad.json`);
  escrever(d, `${s}passos/escopo.md`, 'do meu jeito');
  for (let i = 0; i < 2; i++) { // a segunda vez não pode desfazer a proteção
    const r = rodar(d, ['update', '--lang', 'en']);
    assert.match(r.texto, /squads\/discovery\//);
    assert.equal(ler(d, `${s}squad.json`), antes);
    assert.equal(ler(d, `${s}passos/escopo.md`), 'do meu jeito');
    assert.ok(!existe(d, `${s}passos/scope.md`)); assert.ok(!existe(d, `${s}squad.json.novo`));
  }
  assert.ok(existe(d, '.fdetools/squads/incident/passos/records.md')); // as outras trocaram
  rodar(d, ['remove']);
  assert.deepEqual(fs.readdirSync(path.join(d, s, 'passos')), ['escopo.md']);
});

test('squad que a pessoa apagou não é dada como alterada', (t) => {
  const d = pasta(t); antiga(d);
  fs.rmSync(path.join(d, '.fdetools/squads/entrega'), { recursive: true });
  fs.rmSync(path.join(d, '.fdetools/squads/incidente/passos/critica.md'));
  const r = rodar(d, ['update']);
  assert.doesNotMatch(r.texto, /entrega|incidente/);
  assert.ok(!existe(d, '.fdetools/squads/incidente'));
});

test('update limpa o .novo do que saiu e o hook antigo que ficou fora do manifesto', (t) => {
  const d = pasta(t); antiga(d);
  escrever(d, '.claude/skills/fde-dia/SKILL.md.novo', 'x');
  const m = lerJson(d, MANIFESTO); m.config = {}; escrever(d, MANIFESTO, m);
  rodar(d, ['update']);
  assert.ok(!existe(d, '.claude/skills/fde-dia'));
  assert.equal(lerJson(d, '.claude/settings.local.json').hooks.SessionStart.length, 1);
});

test('idioma ilegível no manifesto vale português', (t) => {
  const d = pasta(t); rodar(d, ['init']);
  const m = lerJson(d, MANIFESTO); m.idioma = 3; escrever(d, MANIFESTO, m);
  assert.equal(rodar(d, ['update']).codigo, 0);
  assert.equal(idioma(d), 'pt-BR');
});

test('squad da pessoa com um nome que agora é nosso não é tocada', (t) => {
  const d = pasta(t); antiga(d);
  escrever(d, '.fdetools/squads/delivery/squad.json', 'minha');
  const r = rodar(d, ['update']);
  assert.equal(ler(d, '.fdetools/squads/delivery/squad.json'), 'minha');
  assert.match(r.texto, /delivery\/squad\.json\.novo/);
});

test('todo texto do instalador tem versão em inglês, e nada sobra no catálogo', () => {
  const catalogo = JSON.parse(fs.readFileSync(path.join(REPO, 'instalador/en.json'), 'utf8'));
  const usados = new Set();
  for (const rel of ['bin/fdetools.js', ...fs.readdirSync(path.join(REPO, 'instalador')).filter((f) => f.endsWith('.js')).map((f) => `instalador/${f}`)]) {
    const fonte = fs.readFileSync(path.join(REPO, rel), 'utf8');
    for (const m of fonte.matchAll(/\bt\(('(?:[^'\\]|\\.)*'|`[^`$]*`)/g)) usados.add(new Function(`return ${m[1]}`)());
    assert.doesNotMatch(fonte, /\bt\(`[^`]*\$\{/, `${rel}: use {campo}, e não \${}`);
  }
  assert.deepEqual([...usados].sort(), Object.keys(catalogo).sort());
  const campos = (s) => (s.match(/\{\w+\}/g) ?? []).sort();
  for (const [pt, en] of Object.entries(catalogo)) assert.deepEqual(campos(en), campos(pt), pt);
});

test('recusas em inglês', (t) => {
  const d = pasta(t);
  assert.match(rodar(d, ['update'], { idioma: 'en_US.UTF-8' }).texto, /is not installed here/);
  assert.match(rodar(d, ['nada'], { idioma: 'en_US.UTF-8' }).texto, /Unknown command: nada/);
  assert.match(rodar(d, ['init', '--lang', 'en'], { env: { HOME: '/x', PATH: caminhoCom(t, ['git']) } }).texto, /needs Python 3\.9/);
});
