#!/usr/bin/env node
import { ErroDeUso, VERSAO } from '../instalador/comum.js';
import { init } from '../instalador/init.js';
import { remover } from '../instalador/remover.js';
import { update } from '../instalador/update.js';

const AJUDA = `fdetools ${VERSAO}

  npx fdetools init                  instala no projeto atual, invisível para o git
  npx fdetools init --compartilhar   instala para versionar com a equipe
  npx fdetools update                atualiza e preserva o que você mudou
  npx fdetools remover               desinstala; mantém registros, execuções e suas squads
`;

const COMANDOS = {
  init: { opcoes: ['--compartilhar'], rodar: (o) => init(process.cwd(), { compartilhar: o.includes('--compartilhar') }) },
  update: { opcoes: [], rodar: () => update(process.cwd()) },
  remover: { opcoes: [], rodar: () => remover(process.cwd()) },
};

async function principal([nome, ...opcoes]) {
  if (!nome || nome === '--help' || nome === '-h') return console.log(AJUDA);
  if (nome === '--version' || nome === '-v') return console.log(VERSAO);
  const comando = Object.hasOwn(COMANDOS, nome) && COMANDOS[nome];
  if (!comando) throw new ErroDeUso(`Comando desconhecido: ${nome}\n\n${AJUDA}`);
  const estranha = opcoes.find((o) => !comando.opcoes.includes(o));
  if (estranha) throw new ErroDeUso(`Opção desconhecida: ${estranha}\n\n${AJUDA}`);
  await comando.rodar(opcoes);
}

principal(process.argv.slice(2)).catch((e) => {
  if (!(e instanceof ErroDeUso)) throw e;
  console.error(e.message);
  process.exitCode = 1;
});
