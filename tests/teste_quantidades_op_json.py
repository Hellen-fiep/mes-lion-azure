#!/usr/bin/env python3
"""
Teste no navegador da versão JSON 1.7.3 — quantidades de material definidas na OP (server/adaptador_quantidades_op.js):
  - regra: material da formulação = material de operação que gera slurry de cátodo/ânodo e consta no grupo CATODO/ANODO
    de uma formulação não INATIVA (no roteiro de teste: 4 materiais da operação 10 e 4 da operação 20);
  - Roteiro: esses materiais mostram "Na OP, pela formulação" sem campo; os demais mantêm o campo QtdBase com o valor
    gravado e o mesmo onchange; a nota acima da tabela explica onde a quantidade é definida;
  - ver o roteiro, o "PDF Roteiro", OP - Etapas, OP - Materiais e o relatório de insumos não muda nada nos dados
    (o valor antigo da QtdBase continua gravado);
  - "PDF Roteiro": "Na OP (formulação)" no lugar da QtdBase e custo base só dos materiais sem formulação;
  - OP - Etapas e OP - Materiais sem "Recarregar ... do roteiro"; chamar as funções antigas só mostra o aviso;
  - relatório "Roteiros — matérias-primas e PIs por operação": quantidade em branco nos materiais da formulação;
  - gerar a família de OPs continua igual à 1.7.2: slurrys pela formulação (FORMULA_OP) e demais materiais em
    "Quantidades de materiais pendentes" (DEFINIR_NA_OP), sem a QtdBase do roteiro;
  - Help Desk com o passo das quantidades pendentes; versão 1.7.3 no menu; nenhum erro de JavaScript.

Uso: python teste_quantidades_op_json.py <url_base>
"""
import sys, os, json, asyncio
import requests
from playwright.async_api import async_playwright

BASE = sys.argv[1].rstrip('/')
CHROME = os.environ.get('MES_CHROME') or ('/opt/pw-browsers/chromium-1194/chrome-linux/chrome' if os.path.exists('/opt/pw-browsers/chromium-1194/chrome-linux/chrome') else None)
falhas, total = [], 0
ROT = 'RT-20260810103335'
FORMULA = {('10', 'MP0001'), ('10', 'MP0003'), ('10', 'MP0007'), ('10', 'MP0009'), ('20', 'MP0002'), ('20', 'MP0005'), ('20', 'MP0008'), ('20', 'MP0011')}
QTD = {'PI0001': '2', 'PI0002': '3', 'PI0003': '9', 'PI0004': '19', 'PI0005': '70', 'PI0006': '74', 'PI0007': '2', 'PA0001': '2'}


def ok(c, nome, det=''):
    global total
    total += 1
    print(('  [OK]   ' if c else '  [FALHA] ') + nome + ('' if c else f' -> {str(det)[:900]}'), flush=True)
    if not c: falhas.append(f'{nome}: {str(det)[:900]}')


def num(v):
    try: return float(str(v).replace(',', '.'))
    except Exception: return 0.0


def rot_mats(d):
    return sorted([(str(m.get('OrdemEtapa') or m.get('Ordem')), m['CodigoMaterial'], m.get('QtdBase'), m.get('QtdPlanejada'))
                   for m in d['roteiro_materiais'] if m.get('CodRoteiro') == ROT])


async def main():
    s = requests.Session()
    r = s.post(BASE + '/api/auth/login', json={'username': 'admin', 'password': 'meslion2026'})
    ok(r.status_code == 200, 'login pela API', r.status_code)
    d0 = s.get(BASE + '/api/bootstrap', timeout=180).json()['data']
    mats0 = rot_mats(d0)
    ok(any(m[1] == 'MP0001' and num(m[2] or m[3]) == 0.5909 for m in mats0), 'roteiro de teste com QtdBase antiga gravada nos materiais da formulação (NMP 0,5909)', mats0[:4])

    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=CHROME) if CHROME else await pw.chromium.launch()
        ctx = await b.new_context(viewport={'width': 1440, 'height': 900}, locale='pt-BR', timezone_id='America/Sao_Paulo')
        page = await ctx.new_page()
        erros, avisos = [], []
        page.on('pageerror', lambda e: erros.append(str(e)))
        def dialogo(dd):
            avisos.append(dd.message); asyncio.ensure_future(dd.accept())
        page.on('dialog', dialogo)
        ev = page.evaluate

        async def dados_servidor():
            ck = {c['name']: c['value'] for c in await ctx.cookies()}
            return requests.get(BASE + '/api/bootstrap', cookies=ck, timeout=180).json()['data']

        async def clicar_botao(texto, espera=1500):
            await page.get_by_role('button', name=texto, exact=True).first.click(); await page.wait_for_timeout(espera)

        await page.goto(BASE + '/', wait_until='load')
        await page.fill('#user', 'admin'); await page.fill('#pass', 'meslion2026'); await page.click('.login-card button')
        await page.wait_for_selector('#app:not(.hidden)', timeout=180000)
        await page.wait_for_timeout(3500)

        v = await ev("({ a: window.MES_ADAPTADOR_QUANTIDADES_OP, p: window.MES_VERSAO_ADAPTADORES, menu: (document.getElementById('mes172-versao') || {}).textContent || '' })")
        ok(v['a'] == '1.7.3' and v['p'] == '1.7.3', 'adaptador 1.7.3 (quantidades na OP) carregado e versão do pacote 1.7.3', v)
        ok('Servidor JSON 1.7.3' in v['menu'] and 'adaptadores 1.7.3' in v['menu'], 'versão 1.7.3 no fim do menu', v['menu'])

        # ---------------------------------------------------------------- regra
        regra = await ev("""(rot) => data.roteiro_materiais.filter(m => m.CodRoteiro === rot).map(m => [String(m.OrdemEtapa || m.Ordem), m.CodigoMaterial, !!mesQtdRoteiroDaFormulacao(m)])""", ROT)
        sim = {(o, c) for o, c, f in regra if f}
        ok(sim == FORMULA, 'regra: só os materiais das operações de slurry que constam na formulação (4 do cátodo e 4 do ânodo); eletrólito, folhas, separador e case ficam fora', sorted(sim))

        # ---------------------------------------------------------------- Roteiro
        await ev("render('roteiro')"); await page.wait_for_timeout(2500)
        tela = await ev("""() => { const c = document.getElementById('content');
            const linhas = [...c.querySelectorAll('.mat-table-v382 tbody tr')].map(tr => ({ cod: (tr.innerText.match(/MP\\d{4}/) || [''])[0],
              rot: (tr.querySelector('.mes173-qtd-formula') || {}).textContent || '', inp: tr.querySelector('input[type=number]') ? tr.querySelector('input[type=number]').value : null,
              oc: tr.querySelector('input[type=number]') ? tr.querySelector('input[type=number]').getAttribute('onchange') : '' }));
            return { linhas, antiga: c.innerText.includes('O roteiro define apenas o material e a quantidade-base'), nova: c.innerText.includes('A quantidade é definida na OP') }; }""")
        form = [l for l in tela['linhas'] if l['rot']]
        outros = [l for l in tela['linhas'] if not l['rot']]
        ok(len(form) == 8 and all(l['rot'] == 'Na OP, pela formulação' and l['inp'] is None for l in form),
           'Roteiro: os 8 materiais da formulação mostram "Na OP, pela formulação", sem campo de quantidade', form)
        ok(outros and all(l['inp'] is not None and 'QtdBase=this.value' in l['oc'] and 'invalidarRoteiroV29' in l['oc'] for l in outros)
           and any(l['cod'] == 'MP0013' and num(l['inp']) == 3.42 for l in outros),
           'Roteiro: os demais materiais mantêm o campo QtdBase (valor gravado e mesmo onchange)', outros[:3])
        ok(not tela['antiga'] and tela['nova'], 'Roteiro: nota explica que a quantidade é definida na OP', tela)

        # ---------------------------------------------------------------- PDF Roteiro
        pdf = await ev("""() => { const html = []; const w0 = window.open;
            window.open = function () { return { document: { write: function (x) { html.push(x); }, close: function () { } }, focus: function () { }, print: function () { } }; };
            try { reportRoteiro(); } finally { window.open = w0; } return html.join(''); }""")
        ok(pdf.count('Na OP (formulação)') == 8 and 'Custo base (materiais sem formulação)' in pdf and 'Relatório de Roteiro ' + ROT in pdf
           and '0.5909' not in pdf and '0,5909' not in pdf and ('3,42' in pdf or '3.42' in pdf) and 'MES LION JSON 1.7.3' in pdf,
           '"PDF Roteiro": materiais da formulação sem quantidade, custo base só dos demais e versão 1.7.3 no cabeçalho', pdf[:300])

        # ---------------------------------------------------------------- OP - Etapas e OP - Materiais
        for tela_id, botao in (('op_etapas', 'Recarregar etapas do roteiro'), ('op_materiais', 'Recarregar materiais do roteiro')):
            await ev(f"render('{tela_id}')"); await page.wait_for_timeout(1800)
            t = await ev("() => ({ txt: document.getElementById('content').innerText, nota: !!document.getElementById('mes173-nota-op') })")
            ok(botao not in t['txt'] and t['nota'], f'{tela_id}: sem "{botao}" e com a nota de onde mudar etapas, materiais e quantidades', t['txt'][:200])
        antes = await ev("() => JSON.stringify([data.op_etapas, data.op_materiais])")
        avisos.clear()
        await ev("recarregarEtapasOPDoRoteiroV25(); recarregarMateriaisOPDoRoteiroV25();"); await page.wait_for_timeout(600)
        depois = await ev("() => JSON.stringify([data.op_etapas, data.op_materiais])")
        ok(antes == depois and len(avisos) == 2 and all('Quantidades de materiais pendentes' in a for a in avisos),
           'as funções antigas de recarregar só mostram o aviso e não mudam etapas nem materiais das OPs', avisos)

        # ---------------------------------------------------------------- relatório de insumos do roteiro
        rel = await ev("async () => (await mesRelatoriosAPI.executar('cad_roteiro_insumos')).linhas")
        rl = [x for x in rel if x.get('Roteiro') == ROT and x.get('Tipo') == 'Matéria-prima']
        f_rel = [x for x in rl if (str(x.get('Ordem')), x.get('Item')) in FORMULA]
        o_rel = [x for x in rl if (str(x.get('Ordem')), x.get('Item')) not in FORMULA]
        ok(len(f_rel) == 8 and all(x.get('QtdBase') in ('', None) and x.get('QtdPlan') in ('', None) for x in f_rel)
           and any(x.get('Item') == 'MP0013' and num(x.get('QtdBase')) == 3.42 for x in o_rel),
           'relatório "Roteiros — matérias-primas e PIs por operação": quantidade em branco nos materiais da formulação', f_rel[:2])

        # ---------------------------------------------------------------- nada gravado por ver
        dm = await dados_servidor()
        mem = await ev("(rot) => data.roteiro_materiais.filter(m => m.CodRoteiro === rot).map(m => [String(m.OrdemEtapa || m.Ordem), m.CodigoMaterial, m.QtdBase, m.QtdPlanejada]).sort()", ROT)
        ok(rot_mats(dm) == mats0 and sorted(tuple(x) for x in mem) == mats0,
           'ver roteiro, PDF, OP - Etapas, OP - Materiais e relatório não muda nada (QtdBase antiga continua gravada)', rot_mats(dm)[:3])

        # ---------------------------------------------------------------- gerar a família de OPs (igual à 1.7.2)
        await ev("render('op')"); await page.wait_for_timeout(2000)
        ops_antes = set(await ev("() => data.op.map(o => o.CodOP)"))
        await clicar_botao('+ Nova OP por roteiro salvo')
        await ev("""(rot) => { const ss = [...document.querySelectorAll('select')].filter(s => s.getBoundingClientRect().width > 0);
            const r = ss.find(s => [...s.options].some(o => o.value === rot)); if (r) { r.value = rot; r.dispatchEvent(new Event('change', { bubbles: true })); }
            const f = ss.find(s => [...s.options].some(o => /FM0003/.test(o.text + o.value))); if (f) { f.value = [...f.options].find(o => /FM0003/.test(o.text + o.value)).value; f.dispatchEvent(new Event('change', { bubbles: true })); } }""", ROT)
        await clicar_botao('Estruturar OP', 1000)
        n = await ev("""(q) => { let n = 0; document.querySelectorAll('.v1011-plan-row').forEach(tr => { const i = tr.querySelector('input[type=number]');
            if (i && q[tr.dataset.code]) { i.value = q[tr.dataset.code]; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); n++; } }); return n; }""", QTD)
        await clicar_botao('Gerar estrutura de OPs', 3000)
        novas = [c for c in await ev("() => data.op.map(o => o.CodOP)") if c not in ops_antes]
        ok(n == 8 and len(novas) == 8, 'família de OPs gerada pelo roteiro (8 OPs: PA e 7 PIs)', (n, novas))
        fam = await ev("""(novas) => novas.map(c => ({ op: c, prod: data.op.find(o => o.CodOP === c).CodigoProduto,
            mats: data.op_materiais.filter(m => m.CodOP === c && !/pi intermedi/i.test(String(m.TipoConsumo || ''))).map(m => ({ cod: m.CodigoMaterial, q: m.QtdPlanejada, r: m.RegraQuantidade || '', o: m.OrigemQuantidade || '' })) }))""", novas)
        por = {x['prod']: x for x in fam}
        s1 = por.get('PI0001', {}).get('mats', []); s2 = por.get('PI0002', {}).get('mats', [])
        nmp = [m for m in s1 if m['cod'] == 'MP0001']
        ok(s1 and all(m['o'] == 'FORMULA_OP' for m in s1) and abs(sum(num(m['q']) for m in s1) - 2) < 1e-6 and nmp and abs(num(nmp[0]['q']) - 2 / 3) < 1e-6,
           'slurry de cátodo (2 kg): materiais pela formulação, somam 2 kg e NMP = 1/3 da massa (a QtdBase do roteiro não entra)', s1)
        ok(s2 and all(m['o'] == 'FORMULA_OP' for m in s2) and abs(sum(num(m['q']) for m in s2) - 3) < 1e-6 and any(m['cod'] == 'MP0010' for m in s2),
           'slurry de ânodo (3 kg): materiais pela formulação, somam 3 kg, inclusive o MP0010 que não está no roteiro', s2)
        pend = [m for x in fam if x['prod'] not in ('PI0001', 'PI0002') for m in x['mats']]
        ok(len(pend) == 10 and all(m['q'] in ('', None) and m['r'] == 'DEFINIR_NA_OP' for m in pend),
           'demais materiais (10) chegam sem quantidade, para o PCP informar na OP', pend[:3])
        await ev("""(c) => { const s = document.getElementById('selOp'); s.value = c; s.dispatchEvent(new Event('change', { bubbles: true })); }""", [c for c in novas if c.endswith('-PA')][0])
        await page.wait_for_timeout(2500)
        sec = await ev("() => [...document.querySelectorAll('details > summary')].map(x => x.innerText).find(t => /Quantidades de materiais pendentes/.test(t)) || ''")
        ok('10 item' in sec, 'Ordens de Produção: "Quantidades de materiais pendentes — 10 item(ns)" para a família nova', sec)

        # ---------------------------------------------------------------- Help Desk
        hd = await ev("""() => { const f = mesHelpDeskAPI.fluxo('abrir_op'), r = mesHelpDeskAPI.fluxo('roteiro');
            return { conf: f.nos.p_conf.preencher, op: f.nos.p_op.destino, fim: f.nos.fim.checklist, oper: r.nos.p_oper.preencher.concat(r.nos.p_oper.erros || []), val: mesHelpDeskAPI.validar() }; }""")
        ok(any('Quantidades de materiais pendentes' in p for p in hd['conf']) and 'Quantidades de materiais pendentes' in hd['op'] and 'Quantidades pendentes informadas' in hd['fim']
           and not any('unidade-base' in p for p in hd['oper']),
           'Help Desk: passo das quantidades pendentes ao abrir a OP e roteiro sem "QtdBase por unidade-base"', hd)
        ok(not hd['val'] or (isinstance(hd['val'], dict) and not hd['val'].get('erros')) or hd['val'] == [], 'fluxos do Help Desk continuam válidos', hd['val'])

        ok(not erros, 'nenhum erro de JavaScript', erros[:3])
        await b.close()

    print(f'\n== {total - len(falhas)}/{total} verificações OK')
    if falhas:
        print('FALHAS:', falhas)
        sys.exit(1)


asyncio.run(main())
