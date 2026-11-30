import {
  idTorneioRanking,
  paginaDeRanking,
  paginaDois,
  paginaUm,
  respostaIniciarPartida,
  torneioRanking,
} from '../support/mocks';

const cartaoRanking = '.ranking-card';
const caminhoDetalhes = `/torneios/${idTorneioRanking}`;

describe('Torneios e ranking', () => {
  beforeEach(() => {
    cy.intercept(
      { method: 'GET', pathname: `/torneios/${idTorneioRanking}/videos`, resourceType: /xhr|fetch/ },
      [],
    ).as('catalogoTorneio');
  });

  it('lista torneios e abre os detalhes do selecionado', () => {
    cy.intercept(
      { method: 'GET', pathname: '/torneios', resourceType: /xhr|fetch/ },
      [torneioRanking],
    ).as('listarTorneios');

    cy.intercept(
      { method: 'GET', pathname: caminhoDetalhes, resourceType: /xhr|fetch/ },
      paginaDeRanking(paginaUm, 1),
    ).as('detalhesTorneio');

    cy.visit('/torneios');
    cy.wait('@listarTorneios');

    cy.contains('Torneio de teste').click();
    cy.location('pathname').should('eq', caminhoDetalhes);
    cy.wait('@detalhesTorneio');

    cy.contains('Faixa 1').should('be.visible');
    cy.contains('Página 1 de 2').should('be.visible');
    cy.contains('Status:').should('not.exist');
    cy.get('select[aria-label="Tamanho do torneio"]')
      .find('option')
      .contains('All')
      .should('exist');
    cy.get('select[aria-label="Tamanho do torneio"]').select('max')
      .should('have.value', 'max');
    cy.get(cartaoRanking).should('have.length', 20);
  });

  it('mantém o layout de torneio legível em celular', () => {
    cy.viewport(375, 812);
    cy.intercept(
      {
        method: 'GET',
        pathname: caminhoDetalhes,
        query: { page: '1', page_size: '20' },
        resourceType: /xhr|fetch/,
      },
      paginaDeRanking(paginaUm, 1),
    ).as('detalhesMobile');

    cy.visit(caminhoDetalhes);
    cy.wait('@detalhesMobile');
    cy.get('.tournament-details-page').should('be.visible');
    cy.get(cartaoRanking).first().invoke('outerWidth').should('be.lte', 375);
    cy.get('select[aria-label="Tamanho do torneio"]').should('be.visible');
    cy.contains('Jogar torneio').should('be.visible');
  });

  it('busca a próxima página com 20 itens', () => {
    cy.intercept(
      { method: 'GET', pathname: caminhoDetalhes, query: { page: '1', page_size: '20' } },
      paginaDeRanking(paginaUm, 1),
    ).as('paginaUm');

    cy.intercept(
      { method: 'GET', pathname: caminhoDetalhes, query: { page: '2', page_size: '20' } },
      paginaDeRanking(paginaDois, 2),
    ).as('paginaDois');

    cy.visit(caminhoDetalhes);
    cy.wait('@paginaUm');
    cy.get(cartaoRanking).should('have.length', 20);

    cy.contains('Próxima').click();
    cy.wait('@paginaDois');

    cy.get(cartaoRanking)
      .should('have.length', 1)
      .and('contain.text', 'Faixa 21')
      .and('contain.text', '#21');
    cy.contains('Página 2 de 2').should('be.visible');
  });

  it('mostra a porcentagem de vitória de cada item', () => {
    cy.intercept(
      {
        method: 'GET',
        pathname: caminhoDetalhes,
        query: { page: '1', page_size: '20' },
        resourceType: /xhr|fetch/,
      },
      paginaDeRanking(paginaUm, 1),
    ).as('paginaInicial');

    cy.visit(caminhoDetalhes);
    cy.wait('@paginaInicial');
    cy.get(cartaoRanking).first().should('contain.text', '0%');
  });

  it('passes the selected bracket size to the Arena', () => {
    cy.intercept(
      { method: 'GET', pathname: caminhoDetalhes, resourceType: /xhr|fetch/ },
      paginaDeRanking(paginaUm, 1),
    ).as('detalhesTorneio');
    cy.intercept(
      { method: 'GET', pathname: `/torneios/${idTorneioRanking}/jogar`, resourceType: /xhr|fetch/ },
      respostaIniciarPartida,
    ).as('iniciarArena');

    cy.visit(caminhoDetalhes);
    cy.wait('@detalhesTorneio');
    cy.get('select[aria-label="Tamanho do torneio"]').select('16');
    cy.contains('Jogar torneio').click();
    cy.location('search').should('contain', 'tamanho=16');
    cy.wait('@iniciarArena');
  });

  it('não mostra ações globais de música na home', () => {
    cy.intercept(
      { method: 'GET', pathname: '/torneios', resourceType: /xhr|fetch/ },
      [],
    ).as('listarTorneios');

    cy.visit('/torneios');
    cy.wait('@listarTorneios');
    cy.contains('button', 'Adicionar música').should('not.exist');
    cy.contains('button', 'Catálogo').should('not.exist');
  });

  it('mantém a tela principal alinhada e sem overflow em celular', () => {
    cy.viewport(375, 812);
    cy.intercept(
      { method: 'GET', pathname: '/torneios', resourceType: /xhr|fetch/ },
      [torneioRanking],
    ).as('listarTorneiosMobile');

    cy.visit('/torneios');
    cy.wait('@listarTorneiosMobile');

    cy.get('.tournaments-header').should('contain.text', 'Torneios')
      .and('not.contain.text', 'Meus torneios');
    cy.get('.tournament-card').first().invoke('outerWidth').should('be.lte', 375);
    cy.get('.tournament-card').should('have.css', 'border-radius', '0px');
    cy.get('.tournament-card').should('not.contain.text', '21 músicas');
    cy.get('.tournament-card__eyebrow').should('not.exist');
    cy.get('.tournament-card__title').should('have.css', 'font-size', '26px');
    cy.get('.tournament-card__open').should('have.css', 'border-radius', '0px');
    cy.get('.tournaments-header-actions button').each(($button) => {
      cy.wrap($button).should('have.css', 'border-radius', '0px');
    });
    cy.window().its('document.documentElement.scrollWidth').should('be.lte', 375);
  });

  it('não exibe o catálogo separado na página do torneio', () => {
    cy.intercept(
      { method: 'GET', pathname: caminhoDetalhes, resourceType: /xhr|fetch/ },
      paginaDeRanking(paginaUm, 1),
    ).as('detalhesTorneio');

    cy.visit(caminhoDetalhes);
    cy.wait('@detalhesTorneio');
    cy.get('@catalogoTorneio.all').should('have.length', 0);
    cy.contains('Catálogo deste torneio').should('not.exist');
    cy.contains('Nenhuma música cadastrada neste torneio.').should('not.exist');
    cy.contains('h2', 'Ranking').should('be.visible');
  });

  it('trata erro 500 da API sem quebrar a página', () => {
    cy.intercept(
      { method: 'GET', pathname: '/torneios', resourceType: /xhr|fetch/ },
      { statusCode: 500, body: { detail: 'Erro interno' } },
    ).as('listarComErro');

    cy.visit('/torneios');
    cy.wait('@listarComErro');

    cy.get('body').should('be.visible');
    cy.get(cartaoRanking).should('not.exist');
  });
});