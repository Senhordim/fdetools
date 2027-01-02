import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { ErroDeUso, VERSAO, excluirDoGit, saida } from './comum.js';
import { arquivoDe, gravarConfig, lerConfig, mesclar } from './configuracao.js';
import { idiomaAtual, t, usarIdioma } from './idioma.js';
import { arquivosDoPacote, gravarArquivo, gravarIgnorados, gravarManifesto, hash, hashDoArquivo, lerManifesto } from './manifesto.js';

export function conferirAmbiente() {
  if (process.platform === 'win32') throw new ErroDeUso(t('No Windows, use o fdetools dentro do WSL.'));
  const versao = saida('python3', ['-c', 'import sys; print(*sys.version_info[:2])']);
  const [maior, menor] = (versao ?? '0 0').split(' ').map(Number);
  if (maior < 3 || (maior === 3 && menor < 9)) {
    throw new ErroDeUso(`${t('O fdetools precisa de Python 3.9 ou mais novo (comando python3).')} ${versao ? t('Encontrei {versao}.', { versao: `${maior}.${menor}` }) : t('Não encontrei nenhum.')}`);
  }
}

function conferirDestino(destino, modo) {
  const home = os.homedir();
  if (fs.existsSync(home) && destino === fs.realpathSync(home)) {
    throw new ErroDeUso(t('Esta é a sua pasta home. Entre na pasta do projeto e rode de novo.'));
  }
  if (lerManifesto(destino)) {
    throw new ErroDeUso(t('O fdetools já está instalado aqui. Para atualizar: npx fdetools update'));
  }
  const raiz = saida('git', ['rev-parse', '--show-toplevel'], destino);
  if (raiz && fs.realpathSync(raiz) !== destino) {
    throw new ErroDeUso(t('Esta pasta fica dentro de um repositório git. Instale na raiz dele:\n  cd "{raiz}"', { raiz }));
  }
  const rel = arquivoDe(modo);
  if (modo === 'privado' && raiz && saida('git', ['ls-files', '--error-unmatch', rel], destino) !== null) {
    throw new ErroDeUso(t('Este projeto versiona {rel}, que a instalação privada alteraria.\nTire o arquivo do git ou use: npx fdetools init --shared', { rel }));
  }
}

export async function init(destino, { compartilhar = false, idioma = idiomaAtual() } = {}) {
  usarIdioma(idioma);
  destino = fs.realpathSync(destino);
  const modo = compartilhar ? 'compartilhado' : 'privado';

  // Primeiro todas as conferências; só depois a primeira escrita.
  conferirAmbiente();
  conferirDestino(destino, modo);
  const config = lerConfig(destino, modo);
  const arquivos = arquivosDoPacote(idioma);
  const conflitos = [...arquivos].filter(([rel, conteudo]) => {
    const atual = hashDoArquivo(path.join(destino, rel));
    return atual && atual !== hash(conteudo);
  });
  if (conflitos.length) {
    throw new ErroDeUso(`${t('Já existem arquivos com estes nomes; nada foi alterado:')}\n${conflitos.map(([r]) => `  ${r}`).join('\n')}`);
  }

  gravarIgnorados(destino, modo);
  if (modo === 'privado') excluirDoGit(destino, true);
  for (const [rel, conteudo] of arquivos) gravarArquivo(destino, rel, conteudo);
  criarRegistros(destino);
  if (config) gravarArquivo(destino, `.fdetools/copia-${path.basename(arquivoDe(modo))}`, JSON.stringify(config, null, 2) + '\n');
  const mescla = mesclar(config ?? {});
  gravarConfig(destino, modo, mescla.config);
  gravarManifesto(destino, {
    versao: VERSAO, modo, idioma, config: mescla.postos,
    arquivos: Object.fromEntries([...arquivos].map(([rel, c]) => [rel, hash(c)])),
  });

  console.log(t('fdetools {versao} instalado em {destino}', { versao: VERSAO, destino }));
  console.log(modo === 'privado'
    ? t('Nada aparece no git: registros, skills e configuração ficam só nesta máquina.')
    : t('Skills, squads e motor podem ser versionados. Registros e execuções ficam só nesta máquina.'));
  if (saida('claude', ['--version']) === null) {
    console.log(t('\nAtenção: Claude Code não encontrado. Instale antes de usar: https://claude.com/claude-code'));
  }
  console.log(t('\nPróximo passo: abra o Claude Code nesta pasta (comando claude), aceite a confiança e digite /fde-start'));
}

export function criarRegistros(destino) {
  const base = path.join(destino, '.fdetools');
  fs.cpSync(path.join(base, 'modelos/registros'), path.join(base, 'registros'), { recursive: true, force: false });
  for (const d of ['registros/reunioes', 'registros/documentos', 'execucoes']) {
    fs.mkdirSync(path.join(base, d), { recursive: true });
  }
}
