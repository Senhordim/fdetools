// O texto original é o português; en.json traz a versão em inglês, com o português como chave.
import fs from 'node:fs';

export const IDIOMAS = ['en', 'pt-BR'];
const EM_INGLES = JSON.parse(fs.readFileSync(new URL('./en.json', import.meta.url), 'utf8'));

/** O idioma do sistema: português se ele estiver em português; senão, inglês. */
function doSistema() {
  const { LC_ALL, LC_MESSAGES, LANG } = process.env;
  const nome = LC_ALL || LC_MESSAGES || LANG || Intl.DateTimeFormat().resolvedOptions().locale;
  return /^pt\b|^pt_/i.test(nome) ? 'pt-BR' : 'en';
}

let atual = doSistema();

export const idiomaAtual = () => atual;
export const usarIdioma = (idioma) => { atual = idioma; };

/** O idioma com a grafia certa, ou undefined se não existe. */
export const reconhecer = (nome) => IDIOMAS.find((i) => i.toLowerCase() === String(nome).toLowerCase());

export function t(texto, campos = {}) {
  const base = atual === 'en' ? EM_INGLES[texto] ?? texto : texto;
  return base.replace(/\{(\w+)\}/g, (tudo, nome) => (nome in campos ? String(campos[nome]) : tudo));
}
