// Copies the project's Markdown docs into the Starlight content collection, so each page keeps a single
// source: cogl/docs/ (the COGL language) and a few pages of docs/ (the project). Runs before `astro dev` and
// `astro build`; the copies are kept out of git.
//
// What it changes on the way:
// - the first "# Title" becomes the frontmatter title, and the first paragraph the description;
// - MkDocs admonitions ("!!! warning \"Title\"" + indented block) become Starlight asides (":::caution[Title]");
// - heading ids written as "{ #id }" become an anchor before the heading;
// - links to another synced page point to its URL on the site; links to any other file of the repository
//   point to it on GitHub.
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, posix, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const WEBSITE = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const ROOT = resolve(WEBSITE, '..');
const CONTENT = join(WEBSITE, 'src', 'content', 'docs');
export const BASE = '/security_correlation';
const GITHUB = 'https://github.com/alanyoshida/security_correlation';
const BRANCH = 'master';

// repository path (posix) -> site slug
const pages = new Map();
function addTree(dir, prefix) {
	for (const name of readdirSync(join(ROOT, dir))) {
		const path = posix.join(dir, name);
		if (statSync(join(ROOT, path)).isDirectory()) addTree(path, posix.join(prefix, name));
		else if (name.endsWith('.md')) {
			const stem = name.replace(/\.md$/, '');
			pages.set(path, stem === 'index' ? prefix : posix.join(prefix, stem));
		}
	}
}
addTree('cogl/docs', 'cogl');
const PROJECT = {
	'docs/roteiro-investigacao.md': 'projeto/roteiro-investigacao',
	'docs/portal.md': 'projeto/portal',
	'docs/incident-mcp.md': 'projeto/mcp',
	'docs/descoberta.md': 'projeto/descoberta',
	'docs/cobertura-attack.md': 'projeto/cobertura-attack',
	'docs/roadmap.md': 'projeto/roadmap',
};
for (const [path, slug] of Object.entries(PROJECT)) pages.set(path, slug);
// Pages that are not copied but have an equivalent on the site.
const ALIASES = { 'docs/ontology-language.md': 'cogl' };

const ASIDE = { note: 'note', info: 'note', abstract: 'note', tip: 'tip', success: 'tip', warning: 'caution', danger: 'danger', bug: 'danger', example: 'note', question: 'note' };

function slugify(text) {
	return text.toLowerCase().replace(/`/g, '').trim().replace(/[^\p{L}\p{N}\s-]/gu, '').replace(/\s+/g, '-');
}

function siteUrl(slug, anchor) {
	return `${BASE}/${slug ? slug + '/' : ''}${anchor}`;
}

function rewriteLink(target, from) {
	if (/^([a-z]+:|#|\/)/i.test(target) || target === '') return target;
	const [path, hash = ''] = target.split('#');
	const anchor = hash ? `#${hash}` : '';
	const repoPath = posix.normalize(posix.join(posix.dirname(from), path));
	if (pages.has(repoPath)) return siteUrl(pages.get(repoPath), anchor);
	if (ALIASES[repoPath] !== undefined) return siteUrl(ALIASES[repoPath], anchor);
	if (!repoPath.startsWith('..') && existsSync(join(ROOT, repoPath))) {
		const kind = statSync(join(ROOT, repoPath)).isDirectory() ? 'tree' : 'blob';
		return `${GITHUB}/${kind}/${BRANCH}/${repoPath}${anchor}`;
	}
	return target;
}

function plain(markdown) {
	return markdown
		.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/[`*_]/g, '')
		.replace(/\s+/g, ' ')
		.trim();
}

function convert(text, from) {
	const lines = text.replace(/\r\n/g, '\n').split('\n');
	let title = posix.basename(from, '.md');
	const titleAt = lines.findIndex((l) => /^# /.test(l));
	if (titleAt >= 0) {
		title = lines[titleAt].slice(2).trim();
		lines.splice(titleAt, 1);
	}
	const out = [];
	let inFence = false;
	for (let i = 0; i < lines.length; i++) {
		let line = lines[i];
		if (/^\s*(```|~~~)/.test(line)) inFence = !inFence;
		if (inFence || /^\s*(```|~~~)/.test(line)) {
			out.push(line);
			continue;
		}
		const admonition = line.match(/^(!!!|\?\?\?\+?) ?(\w+)(?: "([^"]*)")?\s*$/);
		if (admonition) {
			const kind = ASIDE[admonition[2]] ?? 'note';
			out.push(admonition[3] ? `:::${kind}[${admonition[3]}]` : `:::${kind}`);
			while (i + 1 < lines.length && (/^( {4}|\t)/.test(lines[i + 1]) || lines[i + 1].trim() === '')) {
				const next = lines[i + 1];
				if (next.trim() === '' && !(i + 2 < lines.length && /^( {4}|\t)/.test(lines[i + 2]))) break;
				out.push(next.replace(/^( {4}|\t)/, ''));
				i++;
			}
			out.push(':::');
			continue;
		}
		const heading = line.match(/^(#{2,6} .*?)\s*\{ ?#([\w-]+) ?\}\s*$/);
		if (heading) {
			const text = heading[1].replace(/^#+ /, '');
			if (slugify(text) !== heading[2]) out.push(`<a id="${heading[2]}"></a>`, '');
			line = heading[1];
		}
		line = line.replace(/(\]\()([^)\s]+)(\))/g, (_, open, target, close) => open + rewriteLink(target, from) + close);
		out.push(line);
	}
	let body = out.join('\n').replace(/^\n+/, '');
	const firstParagraph = body.split(/\n\s*\n/).find((p) => p.trim() && !/^(#|```|\||:::|<|- |\d+\. )/.test(p.trim()));
	const description = firstParagraph ? plain(firstParagraph) : '';
	const short = description.length > 200 ? description.slice(0, 197).replace(/\s+\S*$/, '') + '…' : description;
	const front = ['---', `title: ${JSON.stringify(title)}`];
	if (short) front.push(`description: ${JSON.stringify(short)}`);
	front.push(`editUrl: ${JSON.stringify(`${GITHUB}/edit/${BRANCH}/${from}`)}`, '---', '');
	return front.join('\n') + body;
}

// Writes only what changed and removes only what is left over, so a running `astro dev` never sees the
// pages disappear (rewriting the folders from scratch made the sidebar slugs vanish mid-reload).
const written = new Set();
for (const [from, slug] of pages) {
	const target = join(CONTENT, from.endsWith('/index.md') ? `${slug}/index.md` : `${slug}.md`);
	const text = convert(readFileSync(join(ROOT, from), 'utf8'), from);
	written.add(target);
	if (existsSync(target) && readFileSync(target, 'utf8') === text) continue;
	mkdirSync(dirname(target), { recursive: true });
	writeFileSync(target, text);
}
function prune(dir) {
	if (!existsSync(dir)) return;
	for (const name of readdirSync(dir)) {
		const path = join(dir, name);
		if (statSync(path).isDirectory()) {
			prune(path);
			if (readdirSync(path).length === 0) rmSync(path, { recursive: true });
		} else if (!written.has(path)) rmSync(path);
	}
}
for (const dir of ['cogl', 'projeto']) prune(join(CONTENT, dir));
console.log(`sync-docs: ${pages.size} pages into ${relative(ROOT, CONTENT)}`);
