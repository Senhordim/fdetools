import fs from 'node:fs';
import path from 'node:path';
import { VERSAO, excluirDoGit, recusarSeEmExecucao } from './comum.js';
import { desmesclar, gravarConfig, lerConfig, mesclar } from './configuracao.js';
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
    .filter(([rel, instalado]) => hashDoArquivo(path.join(destino, rel)) !== instalado).map(([rel]) => squadDe(rel)).filter(Boolean));
  const novos = [];
  const mantidos = new Set();

  for (const [rel, conteudo] of pacote) {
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
    if (pacote.has(rel)) continue;
    const p = path.join(destino, rel);
    if (alteradas.has(squadDe(rel))) mantidos.add(squadDe(rel));
    else if (hashDoArquivo(p) === instalado) { fs.rmSync(p); podar(destino, rel); }
    else if (fs.existsSync(p)) mantidos.add(rel);
  }

  criarRegistros(destino);
  gravarIgnorados(destino, manifesto.modo);
  if (manifesto.modo === 'privado') excluirDoGit(destino, true);
  const mescla = mesclar(desmesclar(config, manifesto.config));
  gravarConfig(destino, manifesto.modo, mescla.config);
  gravarManifesto(destino, {
    versao: VERSAO, modo: manifesto.modo, idioma, config: mescla.postos,
    arquivos: Object.fromEntries([...pacote].map(([rel, c]) => [rel, hash(c)])),
  });

  console.log(t('fdetools atualizado: {antes} → {depois}', { antes: manifesto.versao, depois: VERSAO }));
  if (novos.length) {
    console.log(`\n${t('Você alterou estes arquivos, então a versão nova ficou ao lado. Compare e junte o que quiser:')}\n${novos.map((r) => `  ${r}`).join('\n')}`);
  }
  if (mantidos.size) {
    console.log(`\n${t('Saíram do fdetools, mas você os alterou; ficaram onde estão:')}\n${[...mantidos].map((r) => `  ${r}`).join('\n')}`);
  }
}
