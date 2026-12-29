import fs from 'node:fs';
import path from 'node:path';
import { VERSAO, excluirDoGit, recusarSeEmExecucao } from './comum.js';
import { desmesclar, gravarConfig, lerConfig, mesclar } from './configuracao.js';
import { conferirAmbiente, criarRegistros } from './init.js';
import { arquivosDoPacote, exigirManifesto, gravarArquivo, gravarIgnorados, gravarManifesto, hash, hashDoArquivo } from './manifesto.js';

export async function update(destino) {
  destino = fs.realpathSync(destino);
  const manifesto = exigirManifesto(destino);
  conferirAmbiente();
  recusarSeEmExecucao(destino);
  const config = lerConfig(destino, manifesto.modo) ?? {};
  const pacote = arquivosDoPacote();
  const novos = [];
  const mantidos = [];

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
    if (hashDoArquivo(p) === instalado) fs.rmSync(p);
    else if (fs.existsSync(p)) mantidos.push(rel);
  }

  criarRegistros(destino);
  gravarIgnorados(destino, manifesto.modo);
  if (manifesto.modo === 'privado') excluirDoGit(destino, true);
  const mescla = mesclar(desmesclar(config, manifesto.config));
  gravarConfig(destino, manifesto.modo, mescla.config);
  gravarManifesto(destino, {
    versao: VERSAO, modo: manifesto.modo, config: mescla.postos,
    arquivos: Object.fromEntries([...pacote].map(([rel, c]) => [rel, hash(c)])),
  });

  console.log(`fdetools atualizado: ${manifesto.versao} → ${VERSAO}`);
  if (novos.length) {
    console.log(`\nVocê alterou estes arquivos, então a versão nova ficou ao lado. Compare e junte o que quiser:\n${novos.map((r) => `  ${r}`).join('\n')}`);
  }
  if (mantidos.length) {
    console.log(`\nSaíram do fdetools, mas você os alterou; ficaram onde estão:\n${mantidos.map((r) => `  ${r}`).join('\n')}`);
  }
}
