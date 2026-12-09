// @ts-check
// Site of the Security Context Graph: product page, project docs and the COGL language docs.
// Published on GitHub Pages under /security_correlation. The pages under src/content/docs/cogl and
// src/content/docs/projeto are copied from cogl/docs and docs by scripts/sync-docs.mjs.
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import mermaid from 'astro-mermaid';

const GITHUB = 'https://github.com/alanyoshida/security_correlation';

export default defineConfig({
	site: 'https://alanyoshida.github.io',
	base: '/security_correlation',
	trailingSlash: 'always',
	integrations: [
		// Before Starlight: it turns ```mermaid blocks into diagrams drawn in the browser, in the site theme.
		mermaid({ autoTheme: true }),
		starlight({
			title: 'Grafo de Contexto',
			description:
				'Grafo de contexto de segurança: do alerta ao plano de resposta, com a ontologia COGL ligando recursos, identidades, achados e logs.',
			logo: { src: './src/assets/logo.svg', alt: 'Grafo de Contexto' },
			favicon: '/favicon.svg',
			defaultLocale: 'root',
			locales: { root: { label: 'Português', lang: 'pt-BR' } },
			social: [{ icon: 'github', label: 'GitHub', href: GITHUB }],
			editLink: { baseUrl: `${GITHUB}/edit/master/website/` },
			lastUpdated: false,
			customCss: ['./src/styles/custom.css'],
			expressiveCode: {
				themes: ['github-dark-default', 'github-light-default'],
				styleOverrides: { borderRadius: '0.6rem' },
			},
			head: [
				{ tag: 'meta', attrs: { name: 'theme-color', content: '#0b1020' } },
			],
			sidebar: [
				{
					label: 'Começar',
					items: [
						{ label: 'Visão geral', slug: 'comecar/visao-geral' },
						{ label: 'Arquitetura', slug: 'comecar/arquitetura' },
						{ label: 'Primeiros passos', slug: 'comecar/primeiros-passos' },
					],
				},
				{
					label: 'Usar',
					items: [
						{ label: 'Tour pelo portal', slug: 'comecar/tour' },
						{ label: 'Roteiro de investigação', slug: 'projeto/roteiro-investigacao' },
						{ label: 'Portal da ontologia', slug: 'projeto/portal' },
						{ label: 'Servidor MCP', slug: 'projeto/mcp' },
						{ label: 'Descoberta da ontologia', slug: 'projeto/descoberta' },
					],
				},
				{
					label: 'Projeto',
					items: [
						{ label: 'Cobertura do ATT&CK', slug: 'projeto/cobertura-attack' },
						{ label: 'Roadmap', slug: 'projeto/roadmap' },
					],
				},
				{
					label: 'Linguagem COGL',
					items: [
						{ label: 'Introdução', slug: 'cogl' },
						{ label: 'Quick start', slug: 'cogl/quickstart' },
						{ label: 'Conceitos', slug: 'cogl/concepts' },
						{
							label: 'Guias',
							items: [
								{ label: 'Estender a ontologia', slug: 'cogl/guides/extend-ontology' },
								{ label: 'Escrever um adaptador', slug: 'cogl/guides/adapter' },
								{ label: 'Escrever um padrão', slug: 'cogl/guides/pattern' },
								{ label: 'Conferir e comparar um grafo', slug: 'cogl/guides/verify-graph' },
							],
						},
						{
							label: 'Referência',
							collapsed: true,
							items: [
								{ label: 'Visão da referência', slug: 'cogl/reference' },
								{ label: 'Ontologia', slug: 'cogl/reference/ontology' },
								{ label: 'Adaptador', slug: 'cogl/reference/adapter' },
								{ label: 'Padrão', slug: 'cogl/reference/pattern' },
							],
						},
						{ label: 'Editor', slug: 'cogl/editor' },
						{ label: 'Versões', slug: 'cogl/versions' },
						{ label: 'Diferenças do LinkML e do STIX', slug: 'cogl/differences' },
					],
				},
			],
		}),
	],
});
