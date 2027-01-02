import fs from 'node:fs';
import path from 'node:path';
import { VERSAO, excluirDoGit, recusarSeEmExecucao } from './comum.js';
import { ANTIGOS, desmesclar, gravarConfig, lerConfig, mesclar } from './configuracao.js';
import { t, usarIdioma } from './idioma.js';
import { conferirAmbiente, criarRegistros } from './init.js';
import { arquivosDoPacote, exigirManifesto, gravarArquivo, gravarIgnorados, gravarManifesto, hash, hashDoArquivo, podar } from './manifesto.js';

/** A pasta da squad a que o arquivo pertence, ou null. */
const squadDe = (rel) => rel.match(/^\.fdetools\/squads\/[^/]+\//)?.[0] ?? null;

export async function update(destino, { idioma } = {}) {
  destino = fs.realpathSync(destino);
  const manifesto = exigirManifesto(destino);
  idioma ??= manifesto.idioma;
  usarIdioma(idioma);
  conferirAmbiente();
  recusarSeEmExecucao(destino);
  const config = lerConfig(destino, manifesto.modo) ?? {};
  const pacote = arquivosDoPacote(idioma);
  // Uma squad que a pessoa alterou fica inteira: sem alguns passos, ela não rodaria.
  const alteradas = new Set(Object.entries(manifesto.arquivos)
    .filter(([rel, instalado]) => ![null, instalado].includes(hashDoArquivo(path.join(destino, rel)))).map(([rel]) => squadDe(rel)).filter(Boolean));
  // Se os passos mudaram de nome (outro idioma ou versão), pôr os novos ao lado trocaria o fluxo dela sem aviso.
  const doPacoteTem = new Set([...pacote.keys()].map(squadDe));
  const intactas = new Set([...alteradas].filter((s) => doPacoteTem.has(s)
    && Object.keys(manifesto.arquivos).some((rel) => squadDe(rel) === s && !pacote.has(rel))));
  const arquivos = Object.fromEntries(Object.entries(manifesto.arquivos).filter(([rel]) => intactas.has(squadDe(rel))));
  const novos = [];
  const mantidos = new Set();

  for (const [rel, conteudo] of pacote) {
    if (intactas.has(squadDe(rel))) continue;
    arquivos[rel] = hash(conteudo);
    const instalado = manifesto.arquivos[rel];
    const atual = hashDoArquivo(path.join(destino, rel));
    const doPacote = hash(conteudo);
    if (!atual || atual === instalado || atual === doPacote) {
      if (atual !== doPacote) gravarArquivo(destino, rel, conteudo);
    } else if (instalado !== doPacote) {
      gravarArquivo(destino, `${rel}.novo`, conteudo);
      novos.push(`${rel}.novo`);
    }
  }
  for (const [rel, instalado] of Object.entries(manifesto.arquivos)) {
    if (pacote.has(rel) || intactas.has(squadDe(rel))) continue;
    const p = path.join(destino, rel);
    if (alteradas.has(squadDe(rel))) mantidos.add(squadDe(rel));
    else if (hashDoArquivo(p) === instalado) {
      fs.rmSync(p); fs.rmSync(`${p}.novo`, { force: true });
      podar(destino, rel);
    }
    else if (fs.existsSync(p)) mantidos.add(rel);
  }

  criarRegistros(destino);
  gravarIgnorados(destino, manifesto.modo);
  if (manifesto.modo === 'privado') excluirDoGit(destino, true);
  const mescla = mesclar(desmesclar(desmesclar(config, manifesto.config), ANTIGOS));
  gravarConfig(destino, manifesto.modo, mescla.config);
  gravarManifesto(destino, {
    versao: VERSAO, modo: manifesto.modo, idioma, config: mescla.postos, arquivos,
  });

  console.log(t('fdetools atualizado: {antes} → {depois}', { antes: manifesto.versao, depois: VERSAO }));
  if (novos.length) {
    console.log(`\n${t('Você alterou estes arquivos, então a versão nova ficou ao lado. Compare e junte o que quiser:')}\n${novos.map((r) => `  ${r}`).join('\n')}`);
  }
  if (intactas.size) {
    console.log(`\n${t('Você alterou estas squads, então elas ficaram como estavam, sem a versão nova:')}\n${[...intactas].map((r) => `  ${r}`).join('\n')}`);
  }
  if (mantidos.size) {
    console.log(`\n${t('Saíram do fdetools, mas você os alterou; ficaram onde estão:')}\n${[...mantidos].map((r) => `  ${r}`).join('\n')}`);
  }
}
