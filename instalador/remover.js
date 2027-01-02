import fs from 'node:fs';
import path from 'node:path';
import { ErroDeUso, excluirDoGit, recusarSeEmExecucao } from './comum.js';
import { arquivoDe, desmesclar, gravarConfig, lerConfig } from './configuracao.js';
import { t, usarIdioma } from './idioma.js';
import { exigirManifesto, hashDoArquivo, podar } from './manifesto.js';

export async function remover(destino) {
  destino = fs.realpathSync(destino);
  const manifesto = exigirManifesto(destino);
  usarIdioma(manifesto.idioma);
  recusarSeEmExecucao(destino);
  const arvores = path.join(destino, '.fdetools/arvores');
  const abertas = fs.existsSync(arvores) ? fs.readdirSync(arvores).filter((n) => !n.endsWith('-tmp')) : [];
  if (abertas.length) {
    throw new ErroDeUso(`${t('Há construção em aberto. Conclua ou cancele antes de remover:')}\n${abertas.map((n) => `  .fdetools/fde squad cancel ${n}`).join('\n')}`);
  }
  const rel = arquivoDe(manifesto.modo);
  const config = lerConfig(destino, manifesto.modo);

  // Os hooks saem primeiro: sem o motor, eles bloqueariam o Claude Code.
  if (config) gravarConfig(destino, manifesto.modo, desmesclar(config, manifesto.config));

  const mantidos = [];
  for (const [arquivo, instalado] of Object.entries(manifesto.arquivos)) {
    const p = path.join(destino, arquivo);
    fs.rmSync(`${p}.novo`, { force: true });
    if (hashDoArquivo(p) === instalado) fs.rmSync(p);
    else if (fs.existsSync(p)) mantidos.push(arquivo);
  }
  fs.rmSync(path.join(destino, '.fdetools/motor/__pycache__'), { recursive: true, force: true });
  fs.rmSync(path.join(destino, `.fdetools/copia-${path.basename(rel)}`), { force: true });
  fs.rmSync(path.join(destino, '.fdetools/manifesto.json'));
  for (const arquivo of [...Object.keys(manifesto.arquivos), rel]) podar(destino, arquivo);
  if (manifesto.modo === 'privado') excluirDoGit(destino, false);

  console.log(t('fdetools removido. Ficaram com você, fora do git:'));
  console.log('  .fdetools/registros/\n  .fdetools/execucoes/');
  if (fs.existsSync(path.join(destino, '.fdetools/squads'))) console.log('  .fdetools/squads/');
  if (mantidos.length) {
    console.log(`\n${t('Você alterou estes arquivos, então não os apaguei:')}\n${mantidos.map((r) => `  ${r}`).join('\n')}`);
  }
  console.log(t('\nSe não precisar mais dos registros, apague a pasta .fdetools.'));
}
