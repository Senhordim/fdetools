#!/usr/bin/env node
import { ErroDeUso, VERSAO } from '../instalador/comum.js';
import { IDIOMAS, reconhecer, t, usarIdioma } from '../instalador/idioma.js';
import { init } from '../instalador/init.js';
import { remover } from '../instalador/remover.js';
import { update } from '../instalador/update.js';

const ajuda = () => t(`fdetools {versao}

  npx fdetools init            instala no projeto atual, invisível para o git
  npx fdetools init --shared   instala para versionar com a equipe
  npx fdetools update          atualiza e preserva o que você mudou
  npx fdetools remove          desinstala; mantém registros, execuções e suas squads

  --lang en|pt-BR              idioma do fdetools no projeto, em init e update
`, { versao: VERSAO });

const COMANDOS = {
  init: { opcoes: ['--shared', '--lang'], rodar: (o) => init(process.cwd(), { compartilhar: '--shared' in o, idioma: o['--lang'] }) },
  update: { opcoes: ['--lang'], rodar: (o) => update(process.cwd(), { idioma: o['--lang'] }) },
  remove: { opcoes: [], rodar: () => remover(process.cwd()) },
};
// Nomes até a versão 0.2.0. Continuam valendo, sem aparecer na ajuda.
const ANTIGOS = { remover: 'remove', '--compartilhar': '--shared' };

function lerOpcoes(args, aceitas) {
  const opcoes = {};
  for (let i = 0; i < args.length; i += 1) {
    const [escrito, ...resto] = args[i].split('=');
    const nome = ANTIGOS[escrito] ?? escrito;
    if (!aceitas.includes(nome) || (nome !== '--lang' && resto.length)) throw new ErroDeUso(t('Opção desconhecida: {opcao}', { opcao: args[i] }) + `\n\n${ajuda()}`);
    if (nome !== '--lang') { opcoes[nome] = true; continue; }
    const valor = resto.length ? resto.join('=') : args[i += 1];
    opcoes[nome] = reconhecer(valor);
    if (!opcoes[nome]) throw new ErroDeUso(t('Informe o idioma com --lang: {idiomas}.', { idiomas: IDIOMAS.join(', ') }));
    usarIdioma(opcoes[nome]);
  }
  return opcoes;
}

async function principal([escrito, ...args]) {
  const nome = Object.hasOwn(ANTIGOS, escrito ?? '') ? ANTIGOS[escrito] : escrito;
  if (!nome || nome === '--help' || nome === '-h') return console.log(ajuda());
  if (nome === '--version' || nome === '-v') return console.log(VERSAO);
  const comando = Object.hasOwn(COMANDOS, nome) && COMANDOS[nome];
  if (!comando) throw new ErroDeUso(t('Comando desconhecido: {nome}', { nome }) + `\n\n${ajuda()}`);
  await comando.rodar(lerOpcoes(args, comando.opcoes));
}

principal(process.argv.slice(2)).catch((e) => {
  if (!(e instanceof ErroDeUso)) throw e;
  console.error(e.message);
  process.exitCode = 1;
});
