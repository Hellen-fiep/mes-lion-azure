/* =====================================================================
   MES LION — ADAPTADOR 1.7.3: QUANTIDADES DE MATERIAL DEFINIDAS NA OP (03/12/2026)

   Regra (o cálculo da OP já seguia esta regra na 1.7.2; aqui o roteiro e os documentos passam a mostrá-la):
   - material da formulação = material de uma operação que gera slurry de cátodo ou de ânodo e que consta no
     grupo CATODO ou ANODO de uma formulação não INATIVA. Não tem quantidade no roteiro: a massa é calculada
     na OP pela formulação congelada e pela massa da OP;
   - demais materiais: a QtdBase do roteiro é só referência; a quantidade é informada na OP, em
     Ordens de Produção › "Quantidades de materiais pendentes".

   O que muda (só exibição e dois botões legados; este adaptador não grava, não recalcula e não apaga dados):
   1) Roteiro: a coluna QtdBase mostra "Na OP, pela formulação" (sem campo) nos materiais da formulação, e a
      nota acima da tabela explica onde a quantidade é definida. O valor antigo, se houver, fica guardado
      e não é usado.
   2) "PDF Roteiro": materiais da formulação com "Na OP (formulação)" no lugar da QtdBase; o indicador de
      custo base soma só os materiais sem formulação.
   3) OP - Etapas e OP - Materiais: saem "Recarregar etapas do roteiro" e "Recarregar materiais do roteiro",
      que trocavam as etapas ou os materiais da OP por todos os do roteiro (e apagavam as linhas da formulação).
   4) Relatório "Roteiros — matérias-primas e PIs por operação": quantidade em branco nos materiais da
      formulação (o adaptador dos relatórios consulta window.mesQtdRoteiroDaFormulacao).
   5) Versão mostrada no menu, no cabeçalho dos relatórios e no rodapé da OP impressa
      (window.MES_VERSAO_ADAPTADORES).
   ===================================================================== */
(function () {
  'use strict';
  var VERSAO = '1.7.3';
  if (window.MES_ADAPTADOR_QUANTIDADES_OP) return;
  window.MES_ADAPTADOR_QUANTIDADES_OP = VERSAO;
  window.MES_VERSAO_ADAPTADORES = VERSAO;

  function A(v) { return Array.isArray(v) ? v : []; }
  function D() { return (typeof data === 'object' && data) ? data : null; }
  function txt(v) { return String(v == null ? '' : v).trim(); }
  function N(v) {
    if (typeof num === 'function') { try { var x = num(v); if (isFinite(x)) return x; } catch (e) { } }
    var n = Number(String(v == null ? '' : v).replace(',', '.')); return isFinite(n) ? n : 0;
  }
  function esc(v) { return String(v == null ? '' : v).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function norm(v) { return txt(v).normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase(); }

  /* ---------------------------------------------------------------------
     REGRA: material do roteiro cuja quantidade vem da formulação na OP
     --------------------------------------------------------------------- */
  function ehLinhaPI(m) { return /PI INTERMEDI/.test(norm(m.TipoConsumo)) || /^PI\d/i.test(txt(m.CodigoMaterial)); }
  function produtoDaOperacao(m) {
    var rot = txt(m.CodRoteiro), ord = txt(m.OrdemEtapa || m.Ordem);
    var e = A((D() || {}).roteiro_etapas).find(function (x) { return x && txt(x.CodRoteiro) === rot && txt(x.Ordem) === ord; });
    return txt(e && (e.CodigoPI || e.ProdutoGerado || e.CodigoProduto || e.Produto)) || txt(m.CodigoPI || m.CodigoProduto);
  }
  function grupoDaOperacao(m) {
    var prod = produtoDaOperacao(m), papel = '';
    if (!prod) return '';
    try { if (typeof v1011Role === 'function') papel = v1011Role(prod); } catch (e) { papel = ''; }
    return papel === 'SLURRY_CAT' ? 'CATODO' : (papel === 'SLURRY_AN' ? 'ANODO' : '');
  }
  function formulacaoValida(cod) {
    var f = A((D() || {}).formulacoes).find(function (x) { return x && txt(x.CodFormula) === txt(cod); });
    return !f || !/INATIV/.test(norm(f.Status));
  }
  function daFormulacao(m) {
    if (!m || typeof m !== 'object' || ehLinhaPI(m)) return false;
    var cod = txt(m.CodigoMaterial), g = cod ? grupoDaOperacao(m) : '';
    if (!g) return false;
    return A((D() || {}).formulacao_itens).some(function (i) {
      return i && txt(i.CodigoMaterial) === cod && norm(i.Grupo) === g && formulacaoValida(i.CodFormula);
    });
  }
  window.mesQtdRoteiroDaFormulacao = daFormulacao;

  /* ---------------------------------------------------------------------
     1) ROTEIRO: tabela de materiais de cada máquina (mesma tabela da V2.3.15)
     --------------------------------------------------------------------- */
  var ROTULO_FORMULA = 'Na OP, pela formulação';
  if (typeof window.tabelaMateriaisOperacaoV382 === 'function') {
    window.tabelaMateriaisOperacaoV382 = function (rows, ordem) {
      var mats = A((D() || {}).roteiro_materiais);
      return '<table class="compact-table"><thead><tr><th>Material</th><th>QtdBase p/ unidade-base</th><th>UM</th><th>Ação</th></tr></thead><tbody>' +
        A(rows).map(function (m) {
          var idx = mats.indexOf(m);
          var qtd = daFormulacao(m)
            ? '<span class="mes173-qtd-formula" title="A massa deste material é calculada na OP pela formulação e pela massa da OP.">' + ROTULO_FORMULA + '</span>'
            : '<input type="number" min="0" step="0.000001" value="' + esc(m.QtdBase || m.QtdPlanejada || '') + '" onchange="data.roteiro_materiais[' + idx +
              '].QtdBase=this.value; invalidarRoteiroV29(\'' + esc(m.CodRoteiro) + '\',\'Quantidade técnica alterada\'); saveLocal()">';
          return '<tr><td><b>' + esc(m.CodigoMaterial) + '</b><br>' + esc(m.DescricaoMaterial) + '</td><td>' + qtd + '</td><td>' + esc(m.UMConsumo || m.UM || '') +
            '</td><td><button class="danger mini" onclick="excluirMaterialV382(' + idx + ')">Excluir</button></td></tr>';
        }).join('') + '</tbody></table>';
    };
  }
  var NOTA_ANTIGA = 'O roteiro define apenas o material e a quantidade-base';
  var NOTA_NOVA = 'O roteiro define o material de cada máquina. A quantidade é definida na OP: pela formulação nos slurrys e pelo PCP nos demais materiais (a QtdBase é só referência). Entrada e lote são escolhidos no apontamento da OP.';
  function trocarNotas() {
    var c = document.getElementById('content'); if (!c) return;
    var ps = c.querySelectorAll('.materiais-v382 p.muted');
    for (var i = 0; i < ps.length; i++) if (ps[i].textContent.indexOf(NOTA_ANTIGA) === 0) ps[i].textContent = NOTA_NOVA;
  }

  /* ---------------------------------------------------------------------
     2) PDF ROTEIRO (mesmo layout do relatório original)
     --------------------------------------------------------------------- */
  if (typeof window.reportRoteiro === 'function') {
    window.reportRoteiro = function () {
      var d = D() || {}, sel = document.getElementById('selRot');
      var cod = (sel && sel.value) || txt((A(d.roteiro)[0] || {}).CodRoteiro);
      var r = A(d.roteiro).find(function (x) { return x && x.CodRoteiro == cod; }) || {};
      var et = A(d.roteiro_etapas).filter(function (x) { return x && x.CodRoteiro == cod; });
      var custo = 0;
      var mt = A(d.roteiro_materiais).filter(function (x) { return x && x.CodRoteiro == cod; }).map(function (m) {
        if (!daFormulacao(m)) {
          var ent = A(d.entradas).find(function (e) { return e && e['CódigoMaterial'] == m.CodigoMaterial; });
          custo += N(m.QtdBase) * N(ent && ent['ValorUnitario (R$/UM)']);
          return m;
        }
        var c = {}; for (var k in m) if (Object.prototype.hasOwnProperty.call(m, k)) c[k] = m[k];
        c.QtdBase = 'Na OP (formulação)';
        if ('QtdPlanejada' in c) c.QtdPlanejada = '';
        if ('CustoTotal' in c) c.CustoTotal = '';
        return c;
      });
      var h = typeof htmlEscape === 'function' ? htmlEscape : esc;
      var body = '<div class="kpis"><div class="kpi"><b>Etapas</b><span>' + et.length + '</span></div><div class="kpi"><b>Materiais</b><span>' + mt.length +
        '</span></div><div class="kpi"><b>Custo base (materiais sem formulação)</b><span>' + (typeof money === 'function' ? money(custo) : custo.toFixed(2)) +
        '</span></div><div class="kpi"><b>Versão</b><span>' + h(r.Versao || '') + '</span></div></div><h2>Cabeçalho</h2>' + kvHTML(r) + '<h2>Etapas</h2>' + tableHTML(et) +
        '<h2>Materiais e Consumo</h2>' + tableHTML(mt) +
        '<p class="small">Materiais da formulação: a massa é calculada na OP pela formulação e pela massa da OP. Demais materiais: a QtdBase é referência; a quantidade é informada na OP.</p>';
      reportShell('Relatório de Roteiro ' + cod, body);
    };
  }

  /* ---------------------------------------------------------------------
     3) OP - ETAPAS E OP - MATERIAIS: sem os botões "Recarregar ... do roteiro"
     --------------------------------------------------------------------- */
  var MSG_RECARREGAR = 'Etapas e materiais vêm do roteiro quando a família de OPs é gerada. Para mudar, corrija o roteiro e gere a família de novo, antes de qualquer apontamento. ' +
    'As quantidades de material são definidas na OP: pela formulação nos slurrys e em Ordens de Produção › "Quantidades de materiais pendentes" nos demais materiais.';
  function tirarRecarregar() {
    var c = document.getElementById('content'); if (!c) return;
    var bs = c.querySelectorAll('button'), achou = null;
    for (var i = 0; i < bs.length; i++) {
      var oc = bs[i].getAttribute('onclick') || '';
      if (/recarregar(Etapas|Materiais)OPDoRoteiroV25/.test(oc)) { achou = achou || bs[i].parentNode; bs[i].parentNode.removeChild(bs[i]); }
    }
    if (achou && !document.getElementById('mes173-nota-op')) {
      var p = document.createElement('p'); p.id = 'mes173-nota-op'; p.className = 'muted'; p.style.cssText = 'margin:6px 0 0'; p.textContent = MSG_RECARREGAR;
      if (achou.parentNode) achou.parentNode.insertBefore(p, achou.nextSibling); else c.insertBefore(p, c.firstChild);
    }
  }
  ['opEtapasConferenciaV25', 'opMateriaisConferenciaV25'].forEach(function (nome) {
    var orig = window[nome];
    if (typeof orig !== 'function') return;
    window[nome] = function () { var r = orig.apply(this, arguments); try { tirarRecarregar(); } catch (e) { } return r; };
  });
  window.recarregarEtapasOPDoRoteiroV25 = function () { alert(MSG_RECARREGAR); };
  window.recarregarMateriaisOPDoRoteiroV25 = function () { alert(MSG_RECARREGAR); };

  /* ---------------------------------------------------------------------
     Telas redesenhadas por outras rotinas: ajusta a nota do roteiro e tira os botões legados
     --------------------------------------------------------------------- */
  var pendente = false;
  function ajustarTela() { pendente = false; try { trocarNotas(); } catch (e) { } try { tirarRecarregar(); } catch (e) { } }
  function observar() {
    if (typeof MutationObserver !== 'function' || !document.body) return;
    new MutationObserver(function () { if (!pendente) { pendente = true; setTimeout(ajustarTela, 0); } })
      .observe(document.body, { childList: true, subtree: true });
  }
  var estilo = document.createElement('style');
  estilo.textContent = '.mes173-qtd-formula{display:inline-block;padding:4px 8px;border-radius:6px;background:#eef4fb;color:#2F5C8F;font-size:12px;white-space:nowrap}';
  (document.head || document.documentElement).appendChild(estilo);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { observar(); ajustarTela(); });
  else { observar(); ajustarTela(); }

  window.mesQuantidadesOPAPI = { versao: VERSAO, daFormulacao: daFormulacao, rotulo: ROTULO_FORMULA, nota: NOTA_NOVA, mensagemRecarregar: MSG_RECARREGAR };
})();
